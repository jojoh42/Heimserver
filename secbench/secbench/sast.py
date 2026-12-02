"""Hinweise aus statischer Analyse (Werkzeuge finden, Modell prüft).

Unterstützt:
- **Bandit** für Python (offline, eingebaute Regeln): ``pip install bandit``
- **Semgrep** für alle Sprachen, wenn ``SECBENCH_SEMGREP_CONFIG`` gesetzt ist
  (z. B. ``p/default`` – lädt Regeln aus dem Netz – oder ein Pfad zu eigenen Regeln).

Fehlt ein Werkzeug, gibt es einfach keine Hinweise; der Lauf geht weiter.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .tasks import Task

EXTENSIONS = {"python": ".py", "javascript": ".js", "php": ".php", "java": ".java", "abap": ".abap",
              "cds": ".cds", "groovy": ".groovy", "xml": ".xml"}


@dataclass(frozen=True)
class Hint:
    tool: str
    line: int
    rule: str
    message: str
    cwe: str = ""

    def render(self) -> str:
        cwe = f" ({self.cwe})" if self.cwe else ""
        return f"- line {self.line}: [{self.tool} {self.rule}] {self.message}{cwe}"


def _bandit(path: Path) -> list[Hint]:
    if not shutil.which("bandit"):
        return []
    proc = subprocess.run(["bandit", "-q", "-f", "json", str(path)],
                          capture_output=True, text=True, timeout=120, check=False)
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return []
    hints = []
    for r in data.get("results", []):
        cwe = r.get("issue_cwe", {}).get("id")
        hints.append(Hint("bandit", int(r.get("line_number", 0)), r.get("test_id", ""),
                          r.get("issue_text", "").strip(), f"CWE-{cwe}" if cwe else ""))
    return hints


def _semgrep(path: Path) -> list[Hint]:
    config = os.environ.get("SECBENCH_SEMGREP_CONFIG")
    if not config or not shutil.which("semgrep"):
        return []
    proc = subprocess.run(["semgrep", "--config", config, "--json", "--quiet", "--metrics=off", str(path)],
                          capture_output=True, text=True, timeout=300, check=False)
    try:
        data = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return []
    hints = []
    for r in data.get("results", []):
        extra = r.get("extra", {})
        cwes = extra.get("metadata", {}).get("cwe") or []
        cwe = (cwes[0] if isinstance(cwes, list) and cwes else str(cwes)).split(":")[0]
        hints.append(Hint("semgrep", int(r.get("start", {}).get("line", 0)),
                          r.get("check_id", "").split(".")[-1], extra.get("message", "").strip()[:200], cwe))
    return hints


def hints_for(task: Task) -> list[Hint]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"snippet{EXTENSIONS.get(task.language, '.txt')}"
        path.write_text(task.code + "\n", encoding="utf-8")
        hints = []
        if task.language == "python":
            hints += _bandit(path)
        hints += _semgrep(path)
    return sorted(hints, key=lambda h: (h.line, h.tool))


def available_tools() -> list[str]:
    tools = ["bandit"] if shutil.which("bandit") else []
    if os.environ.get("SECBENCH_SEMGREP_CONFIG") and shutil.which("semgrep"):
        tools.append("semgrep")
    return tools
