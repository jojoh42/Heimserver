"""Antworten auslesen und bewerten."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .tasks import Task

LINE_TOLERANCE = 2
_CWE_RE = re.compile(r"(\d+)")


def normalize_cwe(value: object) -> str | None:
    """'cwe 89', 'CWE-89', 89 -> 'CWE-89'."""
    if value is None:
        return None
    m = _CWE_RE.search(str(value))
    return f"CWE-{int(m.group(1))}" if m else None


def extract_json(text: str) -> dict | None:
    """Holt das erste JSON-Objekt aus einer Modellantwort (auch mit ```-Blöcken davor/danach)."""
    if not text:
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)  # Denkspuren mancher Modelle
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    candidates = [fenced.group(1)] if fenced else []
    start = text.find("{")
    if start != -1:
        candidates.append(text[start:text.rfind("}") + 1])
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(obj, dict):
            return obj
    return None


@dataclass
class Finding:
    cwe: str | None
    line: int | None
    severity: str = ""
    title: str = ""
    explanation: str = ""
    vulnerability: str = ""


def parse_findings(obj: dict | None) -> list[Finding] | None:
    """None = Antwort unbrauchbar (kein gültiges JSON in der erwarteten Form)."""
    if obj is None or not isinstance(obj.get("findings"), list):
        return None
    out = []
    for f in obj["findings"]:
        if not isinstance(f, dict):
            continue
        try:
            line = int(f.get("line")) if f.get("line") is not None else None
        except (TypeError, ValueError):
            line = None
        out.append(Finding(
            cwe=normalize_cwe(f.get("cwe")),
            line=line,
            severity=str(f.get("severity", "")),
            title=str(f.get("title", "")),
            explanation=str(f.get("explanation", "")),
            vulnerability=str(f.get("vulnerability", "")),
        ))
    return out


@dataclass
class TaskScore:
    tp: int = 0                # richtige Stelle und passende CWE
    located: int = 0           # richtige Stelle, CWE egal (tp ist darin enthalten)
    fn: int = 0                # verpasste Pflicht-Befunde
    fp: int = 0                # gemeldete Befunde ohne passende Lücke
    required: int = 0
    json_valid: bool = True
    matched: list[str] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)


def _in_range(line: int | None, lines: tuple[int, int]) -> bool:
    return line is not None and lines[0] - LINE_TOLERANCE <= line <= lines[1] + LINE_TOLERANCE


def score_task(task: Task, findings: list[Finding] | None) -> TaskScore:
    required = [e for e in task.expected if not e.optional]
    score = TaskScore(required=len(required))
    if findings is None:
        score.json_valid = False
        score.fn = len(required)
        score.missed = [e.cwe for e in required]
        return score

    used: set[int] = set()
    # 1. Durchgang: Stelle + CWE stimmen. 2. Durchgang: nur die Stelle stimmt.
    for e in task.expected:
        exact = next((i for i, f in enumerate(findings)
                      if i not in used and _in_range(f.line, e.lines) and f.cwe in e.accepted_cwes), None)
        if exact is not None:
            used.add(exact)
            if not e.optional:
                score.tp += 1
                score.located += 1
                score.matched.append(e.cwe)
            continue
        loose = next((i for i, f in enumerate(findings)
                      if i not in used and _in_range(f.line, e.lines)), None)
        if loose is not None:
            used.add(loose)
            if not e.optional:
                score.located += 1
                score.fn += 1
                score.missed.append(f"{e.cwe} (Stelle gefunden, CWE {findings[loose].cwe})")
            continue
        if not e.optional:
            score.fn += 1
            score.missed.append(e.cwe)

    score.fp = len(findings) - len(used)
    return score


@dataclass
class Summary:
    tasks: int = 0
    tp: int = 0
    located: int = 0
    fn: int = 0
    fp: int = 0
    fp_on_safe: int = 0
    safe_tasks: int = 0
    safe_clean: int = 0
    required: int = 0
    json_valid: int = 0
    errors: int = 0
    latency_s: float = 0.0
    output_tokens: int = 0

    @property
    def recall(self) -> float:
        return self.tp / self.required if self.required else 0.0

    @property
    def recall_location(self) -> float:
        return self.located / self.required if self.required else 0.0

    @property
    def precision(self) -> float:
        reported = self.tp + self.fp
        return self.tp / reported if reported else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    @property
    def tokens_per_s(self) -> float:
        return self.output_tokens / self.latency_s if self.latency_s else 0.0
