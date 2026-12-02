"""Aufgaben gegen ein Modell laufen lassen und Ergebnisse als JSONL speichern."""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Callable, Protocol

from . import strategies
from .scoring import Summary, score_task
from .tasks import Task


class Backend(Protocol):
    name: str
    model: str

    def complete(self, task: Task, user_prompt: str): ...


def run_tasks(backend: Backend, tasks: list[Task], out_dir: Path, lang: str = "de",
              label: str = "", on_result: Callable[[dict], None] | None = None,
              strategy: str = "direct", samples: int = 3, cwe_list: bool = False) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    run_id = time.strftime("%Y%m%d-%H%M%S")
    safe_model = "".join(c if c.isalnum() or c in "-._" else "_" for c in backend.model)
    suffix = f"{strategy}+cwe" if cwe_list else strategy
    out_file = out_dir / f"{run_id}_{backend.name}_{safe_model}_{suffix}.jsonl"

    with out_file.open("w", encoding="utf-8") as fh:
        for task in tasks:
            outcome = strategies.run(strategy, backend, task, lang, samples=samples, cwe_list=cwe_list)
            findings = None if outcome.error else outcome.findings
            score = score_task(task, findings)
            record = {
                "run_id": run_id,
                "label": label,
                "backend": backend.name,
                "strategy": strategy + ("+cwe-liste" if cwe_list else ""),
                "model": outcome.model or backend.model,
                "task_id": task.id,
                "language": task.language,
                "kind": task.kind,
                "error": outcome.error,
                "latency_s": round(outcome.latency_s, 3),
                "input_tokens": outcome.input_tokens,
                "output_tokens": outcome.output_tokens,
                "calls": outcome.calls,
                "notes": outcome.notes,
                "score": asdict(score),
                "findings": [asdict(f) for f in findings] if findings is not None else None,
                "raw": outcome.raw,
            }
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            fh.flush()
            if on_result:
                on_result(record)
    return out_file


def load_results(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def summarize(records: list[dict]) -> Summary:
    s = Summary()
    for r in records:
        sc = r["score"]
        s.tasks += 1
        s.tp += sc["tp"]
        s.located += sc["located"]
        s.fn += sc["fn"]
        s.fp += sc["fp"]
        s.required += sc["required"]
        s.json_valid += int(sc["json_valid"] and not r["error"])
        s.errors += int(bool(r["error"]))
        s.latency_s += r["latency_s"]
        s.output_tokens += r["output_tokens"]
        if r["kind"] == "safe":
            s.safe_tasks += 1
            s.fp_on_safe += sc["fp"]
            s.safe_clean += int(sc["fp"] == 0 and sc["json_valid"] and not r["error"])
    return s
