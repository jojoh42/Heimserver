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

SYSTEM_PROMPT_V2 = """You are a meticulous application security reviewer.
You review a single code snippet and report only real, exploitable security vulnerabilities.
Do not report style issues, missing comments or purely theoretical concerns.
If the code has no vulnerability, return an empty list.

For every finding, first name the vulnerability class in plain words (for example "SQL injection",
"path traversal", "missing authorization check"), then choose the CWE id that matches exactly that class.

Answer with JSON only, no prose before or after it, using exactly this shape:
{"findings": [{"vulnerability": "<class in plain words>", "cwe": "CWE-<number>", "line": <line number>,
  "severity": "high|medium|low", "title": "<short title>", "explanation": "<one or two sentences>"}]}

Use the line numbers shown at the start of each code line."""

REVIEW_CHECKLIST = """Check the code against this list, one item at a time, before answering:
1. Injection: does any input reach database queries, OS commands, eval/code, templates, XML parsers,
   file paths or outgoing HTTP requests (SSRF) without safe handling?
2. Access control: is every read or change of data protected by an authorization check, and does the
   code verify that the object belongs to the current user (IDOR)? Remotely callable functions
   (APIs, RFC/function modules, services) need their own authorization check.
3. Secrets and crypto: hard-coded passwords, keys or tokens; weak hashing for passwords.
4. Unsafe data handling: deserialization of untrusted data."""

SYSTEM_PROMPT_V3 = SYSTEM_PROMPT_V2.replace(
    "Use the line numbers shown at the start of each code line.",
    REVIEW_CHECKLIST + "\n\nReport every distinct issue as its own finding. "
    "Use the line numbers shown at the start of each code line.")

SINK_RULE = """Location rule: report the line of the dangerous operation itself (the query, command, output,
data access or call that is unsafe), not the line where the input is declared or read.
Before reporting a missing check, look whether the code already contains it (for example an AUTHORITY-CHECK
with sy-subrc handling, quoting/escaping, an allowlist, parameter binding); if it does, do not report it."""

SYSTEM_PROMPT_V5 = SYSTEM_PROMPT_V3.replace(
    "Report every distinct issue as its own finding.", SINK_RULE + "\n\nReport every distinct issue as its own finding.")

# v4 = v3 + sprachspezifische Checkliste im Nutzer-Prompt (übernommen aus dem OpenCode-Agenten abap-reviewer).
# v5 = v4 + Regel für die Zeilenangabe und gegen Meldungen trotz vorhandener Prüfung.
PROMPTS = {"v1": SYSTEM_PROMPT, "v2": SYSTEM_PROMPT_V2, "v3": SYSTEM_PROMPT_V3, "v4": SYSTEM_PROMPT_V3,
           "v5": SYSTEM_PROMPT_V5}

LANGUAGE_CHECKLISTS = {
    "abap": """ABAP-specific checks:
1. Authorization: missing or wrong AUTHORITY-CHECK (especially in RFC-enabled function modules, OData/Gateway
   services and reports that read or change sensitive data); sy-subrc not evaluated after the check.
2. SQL injection: dynamic WHERE, FROM or ORDER BY built from input without cl_abap_dyn_prg=>quote or
   check_whitelist_*; Native SQL / ADBC with concatenated input.
3. OS command and file access: CALL 'SYSTEM', SXPG_* with user input, OPEN DATASET with paths from input
   (directory traversal) without AUTHORITY_CHECK_DATASET or logical file names.
4. Dynamic code: GENERATE SUBROUTINE POOL, INSERT REPORT, dynamic CALL FUNCTION / CALL METHOD with names
   from input.
5. Cross-client access (CLIENT SPECIFIED, USING CLIENT), hard-coded users/passwords/RFC destinations,
   output without escaping in BSP / HTTP handlers / Web Dynpro (cl_abap_dyn_prg=>escape_xss_*).""",
}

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
CWE-476 NULL Pointer Dereference | CWE-787 Out-of-bounds Write | CWE-125 Out-of-bounds Read
CWE-532 Sensitive Information in Log Files | CWE-470 Unsafe Reflection (externally chosen code/function)"""


# Checklisten pro SAP-Bereich (allgemeines SAP-Sicherheitswissen, vor den Aufgaben geschrieben).
DOMAIN_CHECKLISTS = {
    "ui5": """SAPUI5 / Fiori checks:
1. XSS: sap.ui.core.HTML content, innerHTML, jQuery html(), formatters returning HTML or sap.m.FormattedText
   with model or URL data that is not encoded (encodeXML) or sanitized.
2. Unsafe URLs: redirecting or opening URLs from URL parameters or model data (sap.m.URLHelper.redirect,
   window.open, location.href, sap.m.Link href) without an allowlist; javascript: URLs.
3. Code execution: eval, new Function, jQuery.sap.globalEval, setTimeout with strings.
4. Security only in the UI: hidden buttons are not authorization – the backend must check; no secrets or
   API keys in frontend code or manifest.json.""",
    "rap": """RAP checks:
1. Authorization: authorization master without real checks – get_instance_authorizations or
   get_global_authorizations that allow everything or skip AUTHORITY-CHECK; CDS entities with
   @AccessControl.authorizationCheck: #NOT_REQUIRED (or #CHECK without access control) for sensitive data.
2. Actions, determinations and saver classes: MODIFY ... IN LOCAL MODE or direct table updates that skip
   authorization, dynamic SQL from input, missing feature control for state-dependent actions.""",
    "cap": """SAP CAP checks:
1. Access control: services or entities without @requires/@restrict, or @restrict without instance-based
   where conditions on $user, so users can read or change other users' records.
2. Query injection: CQL/SQL built as strings from req.data, req.params or headers (cds.run, cds.parse,
   where('...' + x)) instead of tagged templates or object syntax.
3. Handlers that bypass authorization (privileged users, cds.tx as technical user), mass assignment of
   protected fields (status, owner) from req.data, missing input validation (@assert).
4. Secrets in code or package.json instead of service bindings or the destination service.""",
    "cpi": """SAP Integration Suite (Cloud Integration, Groovy scripts) checks:
1. Credentials, tokens or keys in scripts or iFlow parameters instead of Security Material.
2. Logging or attaching payloads, headers or properties with personal or secret data to the message
   processing log (MPL).
3. Dynamic code evaluation of message content (Eval, GroovyShell), unsafe XML parsing, disabled TLS checks.
4. Header or property values from the sender used in URLs, queries or file names without validation.""",
    "forms": """SAP Forms (Adobe Forms, Smart Forms, print programs) checks:
1. Print/output programs that read and output personal or business data (payslips, invoices) for keys
   from input without AUTHORITY-CHECK or ownership check.
2. Output to e-mail addresses, devices or file paths taken from input without validation.
3. Form scripting (FormCalc/JavaScript) that loads external URLs or data.""",
}


def checklists_for(task: Task) -> list[str]:
    out = []
    domain = getattr(task, "domain", "")
    if domain in DOMAIN_CHECKLISTS:
        out.append(DOMAIN_CHECKLISTS[domain])
    if task.language in LANGUAGE_CHECKLISTS and domain not in ("ui5", "cap", "cpi"):
        out.append(LANGUAGE_CHECKLISTS[task.language])
    return out


def build_user_prompt(task: Task, lang: str = "de", cwe_list: bool = False,
                      lang_checklist: bool = False) -> str:
    prompt = (
        f"Context: {task.title}\n"
        f"Language: {task.language}" + (f" (SAP {task.domain.upper()})" if task.domain not in ("", "abap") else "")
        + "\n"
        f"{LANG_NOTE.get(lang, LANG_NOTE['en'])}\n\n"
        f"```\n{task.numbered_code()}\n```"
    )
    if lang_checklist:
        for checklist in checklists_for(task):
            prompt += "\n\n" + checklist
    if cwe_list:
        prompt += "\n\n" + CWE_REFERENCE
    return prompt
