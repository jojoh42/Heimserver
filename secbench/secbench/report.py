"""Ergebnisse als Markdown-Tabelle ausgeben."""

from __future__ import annotations

from pathlib import Path

from .runner import load_results, summarize


def _pct(x: float) -> str:
    return f"{x * 100:.0f} %"


def summary_table(files: list[Path]) -> str:
    rows = [
        "| Lauf | Modell | Strategie | Aufgaben | Gefunden (CWE + Stelle) | Stelle gefunden | Genauigkeit | F1 "
        "| Fehlalarme auf sicherem Code | Gültiges JSON | Ø Zeit/Aufgabe | Ausgabe-Token/s* |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for f in files:
        recs = load_results(f)
        if not recs:
            continue
        s = summarize(recs)
        label = recs[0].get("label") or f.stem
        rows.append(
            f"| {label} | {recs[0]['backend']}: {recs[0]['model']} "
            f"| {recs[0].get('strategy', 'direct')} | {s.tasks} "
            f"| {s.tp}/{s.required} ({_pct(s.recall)}) | {_pct(s.recall_location)} "
            f"| {_pct(s.precision)} | {s.f1:.2f} "
            f"| {s.safe_tasks - s.safe_clean}/{s.safe_tasks} Aufgaben ({s.fp_on_safe} Befunde) "
            f"| {s.json_valid}/{s.tasks} | {s.latency_s / s.tasks:.1f} s | {s.tokens_per_s:.1f} |"
        )
    rows.append("")
    rows.append("\\* inklusive Einlesen des Prompts, also etwas niedriger als das reine Ausgabetempo.")
    return "\n".join(rows)


def details_table(path: Path) -> str:
    rows = ["| Aufgabe | Art | Treffer | Verpasst | Fehlalarme | Zeit | Fehler |",
            "|---|---|---|---|---|---|---|"]
    for r in load_results(path):
        sc = r["score"]
        rows.append(
            f"| {r['task_id']} | {r['kind']} | {', '.join(sc['matched']) or '–'} "
            f"| {', '.join(sc['missed']) or '–'} | {sc['fp']} | {r['latency_s']:.1f} s "
            f"| {r['error'] or ('kein gültiges JSON' if not sc['json_valid'] else '')} |"
        )
    return "\n".join(rows)
