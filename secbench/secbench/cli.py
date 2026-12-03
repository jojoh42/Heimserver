"""Kommandozeile: secbench list | run | report."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .backends import CLAUDE_MODEL, FileBackend, AnthropicBackend, OpenAICompatBackend, SelfTestBackend
from .report import details_table, summary_table
from .runner import describe, load_results, run_tasks
from .sast import available_tools
from .strategies import STRATEGIES
from .prompts import PROMPTS
from .tasks import load_tasks

DEFAULT_BASE_URL = "http://localhost:11434/v1"  # Ollama


def _select(tasks, ids: list[str] | None, language: str | None, split: str = "all", domain: str | None = None):
    if domain == "sap":
        tasks = [t for t in tasks if t.domain]
    elif domain:
        tasks = [t for t in tasks if t.domain == domain]
    if split != "all":
        tasks = [t for t in tasks if t.split == split]
    if ids:
        wanted = set(ids)
        tasks = [t for t in tasks if t.id in wanted]
        missing = wanted - {t.id for t in tasks}
        if missing:
            raise SystemExit(f"Unbekannte Aufgaben: {', '.join(sorted(missing))}")
    if language:
        tasks = [t for t in tasks if t.language == language]
    return tasks


def _make_backend(args):
    if args.backend == "selftest":
        return SelfTestBackend()
    if args.backend == "file":
        if not args.answers:
            raise SystemExit("--answers DIR fehlt")
        return FileBackend(args.answers, model=args.model or "agent")
    if args.backend == "openai":
        if not args.model:
            raise SystemExit("--model fehlt (z. B. qwen3:14b)")
        return OpenAICompatBackend(
            base_url=args.base_url or os.environ.get("SECBENCH_BASE_URL", DEFAULT_BASE_URL),
            model=args.model,
            api_key=args.api_key or os.environ.get("SECBENCH_API_KEY"),
            temperature=args.temperature,
            json_mode=args.json_mode,
            max_tokens=args.max_tokens,
        )
    if args.backend == "anthropic":
        if args.base_url is None and not args.yes_cloud:
            print("Hinweis: Die Aufgaben werden an die Claude-API (Anthropic) geschickt. "
                  "Die mitgelieferten Aufgaben sind erfunden – keine Kundendaten verwenden.\n"
                  "Mit --yes-cloud bestätigen.", file=sys.stderr)
            raise SystemExit(2)
        return AnthropicBackend(model=args.model or CLAUDE_MODEL, base_url=args.base_url,
                                effort=args.effort)
    raise SystemExit(f"Unbekanntes Backend: {args.backend}")


def cmd_list(args) -> int:
    for t in _select(load_tasks(args.tasks), None, args.language, args.split, args.domain):
        cwes = ", ".join(e.cwe for e in t.expected if not e.optional) or "keine (sicherer Code)"
        print(f"{t.id:32} {t.language:11} {t.domain:6} {t.kind:5} {t.split:5} {cwes}")
    return 0


def cmd_run(args) -> int:
    tasks = _select(load_tasks(args.tasks), args.task, args.language, args.split, args.domain)
    if not tasks:
        raise SystemExit("Keine Aufgaben ausgewählt.")
    backend = _make_backend(args)
    print(f"{len(tasks)} Aufgaben gegen {backend.name}: {backend.model} (Strategie: {args.strategy})",
          file=sys.stderr)
    if args.strategy == "sast":
        tools = available_tools()
        print(f"Werkzeuge für Hinweise: {', '.join(tools) or 'keine gefunden (pip install bandit)'}",
              file=sys.stderr)

    def progress(rec: dict) -> None:
        sc = rec["score"]
        status = rec["error"] or ("ok" if sc["json_valid"] else "kein gültiges JSON")
        print(f"  {rec['task_id']:32} {sc['tp']}/{sc['required']} gefunden, {sc['fp']} Fehlalarme, "
              f"{rec['latency_s']:.1f} s  [{status}]", file=sys.stderr)

    label = args.label or f"{backend.model} [{describe(args.strategy, args.cwe_list, args.prompt, args.cwe_fix)}]"
    out = run_tasks(backend, tasks, Path(args.out), lang=args.lang, label=label,
                    on_result=progress, strategy=args.strategy, samples=args.samples,
                    cwe_list=args.cwe_list, prompt=args.prompt, cwe_fix=args.cwe_fix)
    print(f"\nErgebnisse: {out}\n", file=sys.stderr)
    print(summary_table([out]))
    return 0


def cmd_rescore(args) -> int:
    """Wendet die CWE-Korrektur auf gespeicherte Antworten an – ohne neue Modellaufrufe."""
    from dataclasses import asdict
    import json

    from .postprocess import fix_cwe
    from .scoring import Finding, score_task

    tasks = {t.id: t for t in load_tasks(args.tasks)}
    for f in map(Path, args.files):
        recs = load_results(f)
        out = f.with_name(f.stem + "_cwe-fix.jsonl")
        with out.open("w", encoding="utf-8") as fh:
            for r in recs:
                findings = None
                if r["findings"] is not None:
                    findings = fix_cwe([Finding(**{k: v for k, v in x.items() if k in Finding.__dataclass_fields__})
                                        for x in r["findings"]])
                r["score"] = asdict(score_task(tasks[r["task_id"]], None if r["error"] else findings))
                r["findings"] = [asdict(x) for x in findings] if findings is not None else None
                if "cwe-fix" not in r["strategy"]:
                    r["strategy"] += "+cwe-fix"
                    r["label"] = (r.get("label") or f.stem) + " +cwe-fix"
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(out)
    return 0


def cmd_report(args) -> int:
    files = [Path(f) for f in args.files]
    print(summary_table(files, language=args.language, split=args.split, common=args.common,
                        domain=args.domain))
    if args.details:
        for f in files:
            print(f"\n### {f.name}\n\n{details_table(f)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="secbench", description="Security-Testsammlung für Sprachmodelle")
    sub = p.add_subparsers(dest="cmd", required=True)

    pl = sub.add_parser("list", help="Aufgaben anzeigen")
    pl.add_argument("--tasks", help="Ordner mit eigenen Aufgaben (Standard: mitgelieferte)")
    pl.add_argument("--language")
    pl.add_argument("--split", choices=["all", "train", "test"], default="all")
    pl.add_argument("--domain", help="SAP-Bereich oder sap für alle")
    pl.set_defaults(func=cmd_list)

    pr = sub.add_parser("run", help="Aufgaben gegen ein Modell laufen lassen")
    pr.add_argument("--backend", choices=["openai", "anthropic", "selftest", "file"], default="openai")
    pr.add_argument("--model", help="Modellname, z. B. qwen3:14b oder claude-opus-5-5")
    pr.add_argument("--max-tokens", type=int, default=4096,
                    help="Antwortlimit (Denk-Modelle brauchen mehr, z. B. 16000)")
    pr.add_argument("--answers", help="Ordner für --backend file (prompts/ und answers/)")
    pr.add_argument("--base-url", help=f"Schnittstelle (openai-Standard: {DEFAULT_BASE_URL})")
    pr.add_argument("--api-key", help="API-Schlüssel für LiteLLM o. ä. (oder SECBENCH_API_KEY)")
    pr.add_argument("--temperature", type=float, default=0.2)
    pr.add_argument("--json-mode", action="store_true",
                    help="JSON-Modus anfordern (nur wenn der Server response_format kann)")
    pr.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"],
                    help="Denktiefe bei Claude")
    pr.add_argument("--yes-cloud", action="store_true",
                    help="bestätigt, dass die Aufgaben an die Claude-API gehen dürfen")
    pr.add_argument("--tasks", help="Ordner mit eigenen Aufgaben")
    pr.add_argument("--task", action="append", help="nur diese Aufgabe(n), mehrfach möglich")
    pr.add_argument("--language")
    pr.add_argument("--domain", help="SAP-Bereich: abap, rap, cap, ui5, cpi, forms – oder sap für alle")
    pr.add_argument("--lang", default="de", choices=["de", "en"], help="Sprache der Erklärungen")
    pr.add_argument("--strategy", choices=STRATEGIES, default="direct",
                    help="direct | sast (Werkzeug-Hinweise) | vote (Mehrheit aus --samples Antworten) "
                         "| verify (Gegenprüfung jedes Befunds)")
    pr.add_argument("--samples", type=int, default=3, help="Anzahl Antworten bei --strategy vote")
    pr.add_argument("--prompt", choices=sorted(PROMPTS), default="v1",
                    help="v2: Modell benennt erst die Lücken-Art in Worten, dann die CWE")
    pr.add_argument("--cwe-fix", action="store_true",
                    help="CWE-Nummer korrigieren, wenn sie nicht zur eigenen Beschreibung passt")
    pr.add_argument("--split", choices=["all", "train", "test"], default="all",
                    help="train = Aufgaben zum Verbessern, test = zurückgehaltene Kontrollaufgaben")
    pr.add_argument("--cwe-list", action="store_true",
                    help="Nachschlage-Liste häufiger CWE-Nummern mitschicken (hilft kleinen Modellen)")
    pr.add_argument("--label", help="Name des Laufs in Berichten")
    pr.add_argument("--out", default="results", help="Ordner für Ergebnisse")
    pr.set_defaults(func=cmd_run)

    ps = sub.add_parser("rescore", help="CWE-Korrektur nachträglich auf Ergebnisse anwenden")
    ps.add_argument("files", nargs="+")
    ps.add_argument("--tasks", help="Ordner mit eigenen Aufgaben")
    ps.set_defaults(func=cmd_rescore)

    pp = sub.add_parser("report", help="Ergebnisse vergleichen")
    pp.add_argument("files", nargs="+")
    pp.add_argument("--details", action="store_true", help="Ergebnis pro Aufgabe zeigen")
    pp.add_argument("--language", help="nur Aufgaben dieser Sprache, z. B. abap")
    pp.add_argument("--split", choices=["train", "test"], help="nur Trainings- oder Testaufgaben")
    pp.add_argument("--common", action="store_true", help="nur Aufgaben, die in allen Läufen vorkommen")
    pp.add_argument("--domain", help="SAP-Bereich: abap, rap, cap, ui5, cpi, forms – oder sap für alle")
    pp.set_defaults(func=cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
