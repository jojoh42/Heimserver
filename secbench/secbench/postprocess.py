"""Nachbearbeitung von Befunden ohne weiteren Modellaufruf.

``fix_cwe``: Kleine Modelle beschreiben eine Lücke oft richtig ("SQL-Injection"), nennen aber eine
falsche CWE-Nummer. Passt die Nummer nicht zur eigenen Beschreibung, wird sie anhand der
Klassen aus der CWE-Referenzliste (prompts.CWE_REFERENCE) korrigiert. Die Schlüsselwörter decken nur
Einträge dieser allgemeinen Liste ab – keine aufgabenspezifischen Regeln.
"""

from __future__ import annotations

import re
from dataclasses import replace

from .scoring import Finding

# (CWE, Schlüsselwörter) – spezifischere Klassen zuerst (z. B. NoSQL vor SQL, Template vor XSS).
CLASSES: list[tuple[str, tuple[str, ...]]] = [
    ("CWE-943", ("nosql",)),
    ("CWE-89", ("sql injection", "sql-injection", "sqli", "sql-einschleusung", "sql injektion",
                "sql-injektion", "sql-inject")),
    ("CWE-1336", ("template injection", "template-injection", "ssti", "template-einschleusung",
                  "template-injektion", "template injektion")),
    ("CWE-611", ("xxe", "xml external entit", "external entit", "externe entit")),
    ("CWE-776", ("entity expansion", "billion laughs")),
    ("CWE-918", ("ssrf", "server-side request forgery", "server side request forgery")),
    ("CWE-502", ("deserializ", "deserialis", "pickle")),
    ("CWE-78", ("os command", "command injection", "command-injection", "shell injection",
                "befehlsinjektion", "kommandoinjektion", "befehlseinschleusung", "betriebssystembefehl",
                "command-injektion", "befehls-injektion", "kommando-injektion", "call 'system'",
                "sxpg")),
    ("CWE-95", ("eval injection", "eval(", "eval-injection")),
    # ABAP-Begriffe aus der ABAP-Checkliste (prompts.LANGUAGE_CHECKLISTS)
    ("CWE-94", ("generate subroutine pool", "insert report", "dynamischer code", "dynamic code",
                "code generation", "code-generierung")),
    ("CWE-284", ("cross-client", "mandantenübergreifend", "client specified", "using client",
                 "fremden mandanten", "anderen mandanten")),
    ("CWE-94", ("code injection", "code-injection", "codeinjektion", "code-einschleusung", "code-injektion")),
    ("CWE-22", ("path traversal", "directory traversal", "path-traversal", "verzeichnisdurchlauf",
                "pfadmanipulation", "verzeichnis-traversal")),
    ("CWE-79", ("cross-site scripting", "cross site scripting", "xss")),
    ("CWE-601", ("open redirect", "offene weiterleitung")),
    ("CWE-352", ("csrf", "cross-site request forgery")),
    ("CWE-639", ("idor", "insecure direct object", "direct object reference")),
    ("CWE-862", ("missing authorization", "fehlende berechtigung", "fehlende autorisierung",
                 "authority-check", "authority check", "berechtigungsprüfung")),
    ("CWE-306", ("missing authentication", "fehlende authentifizierung")),
    ("CWE-798", ("hard-coded", "hardcoded", "hard coded", "hartkodiert", "fest codiert", "fest kodiert",
                 "fest einprogrammiert")),
    ("CWE-916", ("password hash", "passwort-hash", "passworthash", "weak password hashing")),
    ("CWE-328", ("weak hash", "schwacher hash", "md5", "sha1", "sha-1")),
    ("CWE-327", ("broken crypto", "risky crypto", "schwache verschlüsselung", "unsicherer algorithmus")),
    ("CWE-434", ("file upload", "datei-upload", "dateiupload")),
    ("CWE-208", ("timing", "konstanter zeit", "constant time", "constant-time")),
    ("CWE-532", ("sensitive information in log", "sensible daten im log", "message processing log",
                 "logging of sensitive", "protokollierung sensibler", "log file", "logdatei")),
]

# Welche CWE-Nummern gelten für eine Klasse als „passend“ (dann wird nichts geändert).
COMPATIBLE: dict[str, set[str]] = {
    "CWE-89": {"CWE-89", "CWE-943", "CWE-564"},
    "CWE-943": {"CWE-943", "CWE-89"},
    "CWE-78": {"CWE-78", "CWE-77"},
    "CWE-95": {"CWE-95", "CWE-94"},
    "CWE-94": {"CWE-94", "CWE-95"},
    "CWE-1336": {"CWE-1336", "CWE-94", "CWE-95", "CWE-74"},
    "CWE-22": {"CWE-22", "CWE-23", "CWE-36", "CWE-73"},
    "CWE-639": {"CWE-639", "CWE-284", "CWE-285", "CWE-862", "CWE-863"},
    "CWE-862": {"CWE-862", "CWE-284", "CWE-285", "CWE-863"},
    "CWE-284": {"CWE-284", "CWE-285", "CWE-639", "CWE-862", "CWE-863", "CWE-200", "CWE-668"},
    "CWE-916": {"CWE-916", "CWE-327", "CWE-328", "CWE-759", "CWE-760"},
    "CWE-328": {"CWE-328", "CWE-327", "CWE-916"},
    "CWE-798": {"CWE-798", "CWE-259", "CWE-321"},
    "CWE-611": {"CWE-611", "CWE-776", "CWE-827"},
}


def classify(text: str) -> str | None:
    t = text.lower()
    for cwe, words in CLASSES:
        if any(re.search(r"(?<![a-z])" + re.escape(w), t) for w in words):
            return cwe
    return None


def fix_cwe(findings: list[Finding] | None) -> list[Finding] | None:
    if findings is None:
        return None
    out = []
    for f in findings:
        described = classify(f"{f.vulnerability} {f.title} {f.explanation}")
        if described and f.cwe not in COMPATIBLE.get(described, {described}):
            f = replace(f, cwe=described)
        out.append(f)
    return out
