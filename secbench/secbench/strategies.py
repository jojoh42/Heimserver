"""Strategien, die ein (kleineres) Modell näher an ein großes heranbringen sollen.

- ``direct``: eine Anfrage, Antwort wird direkt bewertet (Vergleichsbasis).
- ``sast``:   Ergebnisse von Bandit/Semgrep werden mitgeschickt; das Modell prüft und ergänzt.
- ``vote``:   mehrere Antworten, behalten wird nur, was die Mehrheit meldet (weniger Fehlalarme).
- ``verify``: zweiter Durchgang prüft jeden Befund einzeln und verwirft Fehlalarme.

Alle Strategien geben ein ``Outcome`` zurück, das wie eine einzelne Antwort bewertet wird.
"""

from __future__ import annotations

import contextvars
import json
import math
from dataclasses import dataclass, field

from .postprocess import fix_cwe
from .prompts import CWE_REFERENCE, PROMPTS, build_user_prompt
from .sast import hints_for
from .scoring import Finding, extract_json, normalize_cwe, parse_findings
from .tasks import Task

STRATEGIES = ("direct", "sast", "vote", "verify")
_LANG_CHECKLIST: contextvars.ContextVar[bool] = contextvars.ContextVar("lang_checklist", default=False)
LINE_BUCKET = 2

VERIFY_SYSTEM = """You are a senior application security reviewer double-checking a colleague's finding.
Decide whether the reported issue is a real, exploitable vulnerability in the given code.
Answer with JSON only: {"verdict": "real" | "false_positive", "cwe": "CWE-<number>", "line": <line>,
"reason": "<one sentence>"}. If it is real but the CWE or line is wrong, return the corrected values."""


@dataclass
class Outcome:
    findings: list[Finding] | None
    raw: str = ""
    error: str = ""
    latency_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""
    calls: int = 0
    notes: list[str] = field(default_factory=list)

    def add(self, reply) -> None:
        self.latency_s += reply.latency_s
        self.input_tokens += reply.input_tokens
        self.output_tokens += reply.output_tokens
        self.model = reply.model or self.model
        self.calls += 1


def _single(backend, task: Task, prompt: str, out: Outcome, temperature: float | None = None,
            system: str | None = None):
    reply = backend.complete(task, prompt, temperature, system)
    out.add(reply)
    if reply.error:
        return None, reply
    return parse_findings(extract_json(reply.text)), reply


def run_direct(backend, task: Task, lang: str, cwe_list: bool = False, system: str | None = None) -> Outcome:
    out = Outcome(None)
    findings, reply = _single(backend, task, build_user_prompt(task, lang, cwe_list, _LANG_CHECKLIST.get()), out, system=system)
    out.findings, out.raw, out.error = findings, reply.text, reply.error
    return out


def run_sast(backend, task: Task, lang: str, cwe_list: bool = False, system: str | None = None) -> Outcome:
    hints = hints_for(task)
    prompt = build_user_prompt(task, lang, cwe_list, _LANG_CHECKLIST.get())
    if hints:
        prompt += ("\n\nStatic analysis results for this snippet (tools can produce false positives and "
                   "miss issues - confirm each one against the code, drop false positives, add what they "
                   "missed):\n" + "\n".join(h.render() for h in hints))
    out = Outcome(None, notes=[f"{len(hints)} Werkzeug-Hinweise"])
    findings, reply = _single(backend, task, prompt, out, system=system)
    out.findings, out.raw, out.error = findings, reply.text, reply.error
    return out


def _cluster(runs: list[list[Finding]]) -> list[tuple[Finding, int]]:
    """Fasst gleiche Befunde (gleiche CWE, Zeile ± LINE_BUCKET) über mehrere Antworten zusammen."""
    clusters: list[dict] = []
    for run_no, findings in enumerate(runs):
        for f in findings:
            match = next((c for c in clusters if c["cwe"] == f.cwe and f.line is not None
                          and c["line"] is not None and abs(c["line"] - f.line) <= LINE_BUCKET), None)
            if match is None:
                match = {"cwe": f.cwe, "line": f.line, "rep": f, "runs": set()}
                clusters.append(match)
            match["runs"].add(run_no)
    return [(c["rep"], len(c["runs"])) for c in clusters]


def run_vote(backend, task: Task, lang: str, samples: int = 3, temperature: float = 0.7,
             cwe_list: bool = False, system: str | None = None) -> Outcome:
    out = Outcome(None)
    prompt = build_user_prompt(task, lang, cwe_list, _LANG_CHECKLIST.get())
    runs: list[list[Finding]] = []
    raws = []
    for _ in range(samples):
        findings, reply = _single(backend, task, prompt, out, temperature, system)
        raws.append(reply.text)
        if reply.error:
            out.error = reply.error
            break
        if findings is not None:
            runs.append(findings)
    out.raw = "\n---\n".join(raws)
    if not runs:
        return out
    need = math.ceil(samples / 2)
    out.findings = [f for f, count in _cluster(runs) if count >= need]
    out.notes.append(f"{len(runs)}/{samples} gültige Antworten, Mehrheit ab {need}")
    out.error = ""
    return out


def run_verify(backend, task: Task, lang: str, cwe_list: bool = False, system: str | None = None) -> Outcome:
    out = run_direct(backend, task, lang, cwe_list, system)
    if out.findings is None or out.error:
        return out
    kept, dropped = [], 0
    for f in out.findings:
        claim = json.dumps({"cwe": f.cwe, "line": f.line, "title": f.title, "explanation": f.explanation},
                           ensure_ascii=False)
        prompt = (f"Language: {task.language}\n```\n{task.numbered_code()}\n```\n\n"
                  f"Reported finding:\n{claim}")
        if cwe_list:
            prompt += "\n\n" + CWE_REFERENCE
        reply = backend.chat(VERIFY_SYSTEM, prompt, 0.0)
        out.add(reply)
        verdict = extract_json(reply.text) if not reply.error else None
        if verdict and str(verdict.get("verdict", "")).lower().startswith("false"):
            dropped += 1
            continue
        if verdict and verdict.get("cwe"):
            f.cwe = normalize_cwe(verdict["cwe"]) or f.cwe
        if verdict and isinstance(verdict.get("line"), int):
            f.line = verdict["line"]
        kept.append(f)  # unklare Antwort -> Befund vorsichtshalber behalten
    out.findings = kept
    out.notes.append(f"{dropped} Befunde bei der Gegenprüfung verworfen")
    return out


def run(strategy: str, backend, task: Task, lang: str = "de", samples: int = 3,
        cwe_list: bool = False, prompt: str = "v1", cwe_fix: bool = False) -> Outcome:
    system = PROMPTS[prompt]
    _LANG_CHECKLIST.set(prompt in ("v4", "v5"))
    if strategy == "direct":
        out = run_direct(backend, task, lang, cwe_list, system)
    elif strategy == "sast":
        out = run_sast(backend, task, lang, cwe_list, system)
    elif strategy == "vote":
        out = run_vote(backend, task, lang, samples=samples, cwe_list=cwe_list, system=system)
    elif strategy == "verify":
        out = run_verify(backend, task, lang, cwe_list, system)
    else:
        raise ValueError(f"unbekannte Strategie {strategy!r} (möglich: {', '.join(STRATEGIES)})")
    if cwe_fix and out.findings is not None:
        out.findings = fix_cwe(out.findings)
    return out
