import json

from secbench.backends import Reply
from secbench.scoring import Finding
from secbench.strategies import _cluster, run_verify, run_vote
from secbench.tasks import load_tasks


def task(task_id):
    return next(t for t in load_tasks() if t.id == task_id)


class Scripted:
    """Gibt vorbereitete Antworten der Reihe nach zurück."""
    name = model = "scripted"

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def chat(self, system, user, temperature=None):
        self.calls.append((system, user, temperature))
        return Reply(self.answers.pop(0), latency_s=1.0, output_tokens=10)

    def complete(self, task, user, temperature=None, system=None):
        return self.chat(system or "default", user, temperature)


def ans(*findings):
    return json.dumps({"findings": [{"cwe": c, "line": line} for c, line in findings]})


def test_cluster_merges_nearby_lines_and_counts_runs():
    runs = [[Finding("CWE-89", 7), Finding("CWE-79", 1)], [Finding("CWE-89", 8)], [Finding("CWE-89", 7)]]
    counts = {(f.cwe, c) for f, c in _cluster(runs)}
    assert ("CWE-89", 3) in counts and ("CWE-79", 1) in counts


def test_vote_keeps_majority_and_drops_one_off_false_positive():
    backend = Scripted([ans(("CWE-89", 7), ("CWE-200", 2)), ans(("CWE-89", 8)), "kein json"])
    out = run_vote(backend, task("py-sqli-fstring"), "de", samples=3)
    assert [(f.cwe, f.line) for f in out.findings] == [("CWE-89", 7)]
    assert out.calls == 3 and out.latency_s == 3.0
    assert all(t == 0.7 for _, _, t in backend.calls)


def test_vote_with_only_invalid_answers_is_invalid():
    out = run_vote(Scripted(["x", "y", "z"]), task("py-sqli-fstring"), "de", samples=3)
    assert out.findings is None


def test_verify_drops_false_positive_and_corrects_cwe():
    backend = Scripted([
        ans(("CWE-79", 7), ("CWE-200", 1)),
        json.dumps({"verdict": "real", "cwe": "CWE-89", "line": 7}),
        json.dumps({"verdict": "false_positive"}),
    ])
    out = run_verify(backend, task("py-sqli-fstring"), "de")
    assert [(f.cwe, f.line) for f in out.findings] == [("CWE-89", 7)]
    assert "1 Befunde" in out.notes[0]


def test_verify_keeps_finding_when_check_is_unclear():
    backend = Scripted([ans(("CWE-89", 7)), "weiß nicht"])
    out = run_verify(backend, task("py-sqli-fstring"), "de")
    assert len(out.findings) == 1


def test_cwe_list_is_added_to_prompt_only_when_requested():
    from secbench.prompts import build_user_prompt
    t = task("py-ssrf")
    assert "CWE-918 Server-Side Request Forgery" in build_user_prompt(t, cwe_list=True)
    assert "Common CWE ids" not in build_user_prompt(t)
    backend = Scripted([ans(("CWE-918", 10))])
    from secbench.strategies import run
    out = run("direct", backend, t, cwe_list=True)
    assert "Common CWE ids" in backend.calls[0][1] and out.findings[0].cwe == "CWE-918"


def test_cwe_fix_corrects_number_that_contradicts_own_description():
    from secbench.postprocess import classify, fix_cwe
    fixed = fix_cwe([Finding("CWE-78", 7, title="SQL-Injection über f-String"),
                     Finding("CWE-787", 10, title="XXE", explanation="external entities are resolved"),
                     Finding("CWE-77", 10, title="Command injection via shell=True"),
                     Finding("CWE-1234", 3, title="Etwas Unbekanntes")])
    assert [f.cwe for f in fixed] == ["CWE-89", "CWE-611", "CWE-77", "CWE-1234"]
    assert classify("NoSQL injection in findOne") == "CWE-943"
    assert fix_cwe(None) is None


def test_prompt_v2_is_sent_as_system_prompt():
    from secbench.prompts import SYSTEM_PROMPT_V2
    from secbench.strategies import run
    backend = Scripted([json.dumps({"findings": [{"vulnerability": "SQL injection", "cwe": "CWE-78",
                                                  "line": 7, "title": "x"}]})])
    out = run("direct", backend, task("py-sqli-fstring"), prompt="v2", cwe_fix=True)
    assert backend.calls[0][0] == SYSTEM_PROMPT_V2
    assert out.findings[0].cwe == "CWE-89" and out.findings[0].vulnerability == "SQL injection"


def test_rescore_applies_cwe_fix_to_saved_results(tmp_path, capsys):
    from secbench.cli import main
    from secbench.runner import load_results, run_tasks, summarize
    backend = Scripted([json.dumps({"findings": [{"cwe": "CWE-78", "line": 7, "title": "SQL injection"}]})])
    out = run_tasks(backend, [task("py-sqli-fstring")], tmp_path)
    assert summarize(load_results(out)).tp == 0
    assert main(["rescore", str(out)]) == 0
    fixed = tmp_path / (out.stem + "_cwe-fix.jsonl")
    recs = load_results(fixed)
    assert summarize(recs).tp == 1 and recs[0]["strategy"] == "direct+cwe-fix"


def test_prompt_v4_adds_abap_checklist_only_for_abap():
    from secbench.strategies import run
    b = Scripted([ans(("CWE-862", 6)), ans(("CWE-89", 7))])
    run("direct", b, task("abap-missing-authority-check"), prompt="v4")
    run("direct", b, task("py-sqli-fstring"), prompt="v4")
    assert "ABAP-specific checks" in b.calls[0][1]
    assert "ABAP-specific checks" not in b.calls[1][1]
    b2 = Scripted([ans(("CWE-862", 6))])
    run("direct", b2, task("abap-missing-authority-check"), prompt="v3")
    assert "ABAP-specific checks" not in b2.calls[0][1]
