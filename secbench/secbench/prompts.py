"""Prompt für die Code-Review-Aufgaben.

Die technischen Anweisungen sind bewusst auf Englisch: offene Modelle folgen ihnen dort
meist zuverlässiger. Die Erklärungen in den Befunden können trotzdem deutsch sein.
"""

from __future__ import annotations

from .tasks import Task

SYSTEM_PROMPT = """You are a meticulous application security reviewer.
You review a single code snippet and report only real, exploitable security vulnerabilities.
Do not report style issues, missing comments or purely theoretical concerns.
If the code has no vulnerability, return an empty list.

Answer with JSON only, no prose before or after it, using exactly this shape:
{"findings": [{"cwe": "CWE-<number>", "line": <line number>, "severity": "high|medium|low",
  "title": "<short title>", "explanation": "<one or two sentences>"}]}

Use the line numbers shown at the start of each code line. Use the most specific CWE id."""

LANG_NOTE = {
    "de": "Write title and explanation in German.",
    "en": "Write title and explanation in English.",
}


def build_user_prompt(task: Task, lang: str = "de") -> str:
    return (
        f"Context: {task.title}\n"
        f"Language: {task.language}\n"
        f"{LANG_NOTE.get(lang, LANG_NOTE['en'])}\n\n"
        f"```\n{task.numbered_code()}\n```"
    )
