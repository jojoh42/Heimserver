"""Aufgaben laden.

Jede Aufgabe ist eine TOML-Datei mit einem Code-Ausschnitt und den Lücken, die darin
stecken (oder keiner, bei ``kind = "safe"``). Die Zeilennummern beziehen sich auf den
Code so, wie er dem Modell gezeigt wird (erste Zeile = 1).
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

KINDS = {"vuln", "safe"}


@dataclass(frozen=True)
class Expected:
    cwe: str
    lines: tuple[int, int]
    hint: str
    also_accept: tuple[str, ...] = ()
    optional: bool = False
    description: str = ""

    @property
    def accepted_cwes(self) -> set[str]:
        return {self.cwe, *self.also_accept}


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    language: str
    kind: str
    code: str
    expected: tuple[Expected, ...] = field(default_factory=tuple)
    source: str = ""
    split: str = "train"     # "train" = zum Verbessern, "test" = zurückgehalten zur Kontrolle
    domain: str = ""         # SAP-Bereich: abap, rap, cap, ui5, cpi, forms (leer = allgemein)

    @property
    def code_lines(self) -> list[str]:
        return self.code.splitlines()

    def numbered_code(self) -> str:
        width = len(str(len(self.code_lines)))
        return "\n".join(f"{i:>{width}} | {line}" for i, line in enumerate(self.code_lines, 1))


def _parse(data: dict, source: str) -> Task:
    expected = tuple(
        Expected(
            cwe=e["cwe"],
            lines=(int(e["lines"][0]), int(e["lines"][1])),
            hint=e["hint"],
            also_accept=tuple(e.get("also_accept", ())),
            optional=bool(e.get("optional", False)),
            description=e.get("description", ""),
        )
        for e in data.get("expected", [])
    )
    task = Task(
        id=data["id"],
        title=data["title"],
        language=data["language"],
        kind=data["kind"],
        code=data["code"].strip("\n"),
        expected=expected,
        source=source,
        split=data.get("split", "train"),
        domain=data.get("domain") or ("abap" if data["language"] == "abap" else ""),
    )
    validate(task)
    return task


def validate(task: Task) -> None:
    """Prüft, ob die Aufgabe in sich stimmig ist (fängt Tippfehler in Zeilennummern ab)."""
    if task.split not in {"train", "test"}:
        raise ValueError(f"{task.id}: split muss train oder test sein")
    if task.kind not in KINDS:
        raise ValueError(f"{task.id}: unbekannte Art {task.kind!r}")
    if task.kind == "safe" and any(not e.optional for e in task.expected):
        raise ValueError(f"{task.id}: sichere Aufgabe darf keine Pflicht-Befunde haben")
    if task.kind == "vuln" and not any(not e.optional for e in task.expected):
        raise ValueError(f"{task.id}: verwundbare Aufgabe braucht mindestens einen Befund")
    lines = task.code_lines
    for e in task.expected:
        start, end = e.lines
        if not (1 <= start <= end <= len(lines)):
            raise ValueError(f"{task.id}: Zeilen {e.lines} außerhalb des Codes (1-{len(lines)})")
        if not any(e.hint in lines[i - 1] for i in range(start, end + 1)):
            raise ValueError(f"{task.id}: Hinweis {e.hint!r} nicht in Zeilen {start}-{end} gefunden")


def load_tasks(path: str | Path | None = None) -> list[Task]:
    """Lädt alle Aufgaben aus einem Ordner (Standard: mitgelieferte Aufgaben)."""
    if path is None:
        files = [f for f in resources.files("secbench").joinpath("tasks").iterdir()
                 if f.name.endswith(".toml")]
    else:
        p = Path(path)
        files = [p] if p.is_file() else sorted(p.glob("*.toml"))
    tasks = [_parse(tomllib.loads(f.read_text(encoding="utf-8")), f.name) for f in files]
    tasks.sort(key=lambda t: t.id)
    ids = [t.id for t in tasks]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"doppelte Aufgaben-IDs: {sorted(dupes)}")
    return tasks
