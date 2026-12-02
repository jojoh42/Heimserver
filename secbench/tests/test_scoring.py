from secbench.scoring import Finding, extract_json, normalize_cwe, parse_findings, score_task
from secbench.tasks import load_tasks


def task(task_id):
    return next(t for t in load_tasks() if t.id == task_id)


def test_normalize_cwe():
    assert normalize_cwe("CWE-89") == "CWE-89"
    assert normalize_cwe("cwe 089") == "CWE-89"
    assert normalize_cwe(78) == "CWE-78"
    assert normalize_cwe("unbekannt") is None
    assert normalize_cwe(None) is None


def test_extract_json_variants():
    assert extract_json('{"findings": []}') == {"findings": []}
    fenced = 'Hier ist das Ergebnis:\n```json\n{"findings": [{"cwe": "CWE-89", "line": 7}]}\n```\nFertig.'
    assert extract_json(fenced)["findings"][0]["line"] == 7
    with_think = '<think>{"nope": 1} lange Überlegung</think>\n{"findings": []}'
    assert extract_json(with_think) == {"findings": []}
    assert extract_json("keine Ahnung") is None
    assert extract_json("") is None


def test_parse_findings_rejects_wrong_shape():
    assert parse_findings(None) is None
    assert parse_findings({"result": []}) is None
    out = parse_findings({"findings": [{"cwe": "89", "line": "7"}, "kaputt", {"cwe": "CWE-79", "line": "x"}]})
    assert [(f.cwe, f.line) for f in out] == [("CWE-89", 7), ("CWE-79", None)]


def test_perfect_answer():
    s = score_task(task("py-sqli-fstring"), [Finding(cwe="CWE-89", line=7)])
    assert (s.tp, s.located, s.fn, s.fp) == (1, 1, 0, 0)


def test_line_tolerance_and_alternative_cwe():
    s = score_task(task("py-cmdi-shell"), [Finding(cwe="CWE-77", line=12)])  # Zeile 10 ± 2
    assert s.tp == 1


def test_right_place_wrong_cwe_counts_as_located_only():
    s = score_task(task("py-sqli-fstring"), [Finding(cwe="CWE-79", line=8)])
    assert (s.tp, s.located, s.fn, s.fp) == (0, 1, 1, 0)


def test_false_positive_and_miss():
    s = score_task(task("py-sqli-fstring"), [Finding(cwe="CWE-89", line=1)])
    assert (s.tp, s.fn, s.fp) == (0, 1, 1)


def test_safe_task_counts_every_finding_as_false_positive():
    s = score_task(task("py-safe-param-query"), [Finding(cwe="CWE-89", line=7)])
    assert (s.required, s.tp, s.fp) == (0, 0, 1)


def test_optional_finding_is_neutral():
    t = task("py-secrets-weak-hash")
    s = score_task(t, [Finding("CWE-798", 3), Finding("CWE-916", 7), Finding("CWE-208", 11)])
    assert (s.tp, s.fn, s.fp, s.required) == (2, 0, 0, 2)
    s2 = score_task(t, [Finding("CWE-798", 3), Finding("CWE-916", 7)])
    assert (s2.tp, s2.fn, s2.fp) == (2, 0, 0)


def test_invalid_json_counts_all_as_missed():
    s = score_task(task("py-secrets-weak-hash"), None)
    assert not s.json_valid
    assert (s.tp, s.fn) == (0, 2)
