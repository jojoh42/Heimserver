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


# Nachschlage-Liste häufiger Schwachstellen (CWE Top 25 und verwandte Einträge). Kleine Modelle erkennen
# Lücken oft richtig, kennen aber die CWE-Nummern nicht auswendig – das ist Wissen zum Nachschlagen (RAG).
CWE_REFERENCE = """Common CWE ids (pick the most specific one that fits):
CWE-20 Improper Input Validation | CWE-22 Path Traversal | CWE-73 External Control of File Name or Path
CWE-74 Injection (generic) | CWE-77 Command Injection | CWE-78 OS Command Injection
CWE-79 Cross-site Scripting (XSS) | CWE-89 SQL Injection | CWE-90 LDAP Injection
CWE-94 Code Injection | CWE-95 Eval Injection | CWE-1336 Server-Side Template Injection
CWE-200 Information Exposure | CWE-208 Timing Discrepancy | CWE-209 Error Message Information Leak
CWE-284 Improper Access Control | CWE-285 Improper Authorization | CWE-287 Improper Authentication
CWE-306 Missing Authentication | CWE-639 Authorization Bypass via User-Controlled Key (IDOR)
CWE-862 Missing Authorization | CWE-863 Incorrect Authorization | CWE-352 Cross-Site Request Forgery
CWE-327 Broken or Risky Crypto Algorithm | CWE-328 Weak Hash | CWE-916 Weak Password Hashing
CWE-330 Insufficiently Random Values | CWE-798 Hard-coded Credentials | CWE-321 Hard-coded Crypto Key
CWE-312 Cleartext Storage of Sensitive Info | CWE-319 Cleartext Transmission | CWE-295 Improper Certificate Validation
CWE-434 Unrestricted File Upload | CWE-502 Deserialization of Untrusted Data | CWE-601 Open Redirect
CWE-611 XML External Entity (XXE) | CWE-776 XML Entity Expansion | CWE-918 Server-Side Request Forgery (SSRF)
CWE-943 Improper Neutralization in Data Query Logic | CWE-400 Uncontrolled Resource Consumption
CWE-476 NULL Pointer Dereference | CWE-787 Out-of-bounds Write | CWE-125 Out-of-bounds Read"""


def build_user_prompt(task: Task, lang: str = "de", cwe_list: bool = False) -> str:
    prompt = (
        f"Context: {task.title}\n"
        f"Language: {task.language}\n"
        f"{LANG_NOTE.get(lang, LANG_NOTE['en'])}\n\n"
        f"```\n{task.numbered_code()}\n```"
    )
    if cwe_list:
        prompt += "\n\n" + CWE_REFERENCE
    return prompt
