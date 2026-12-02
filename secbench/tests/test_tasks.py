import pytest

from secbench.tasks import Expected, Task, load_tasks, validate


def test_bundled_tasks_load_and_are_consistent():
    tasks = load_tasks()
    assert len(tasks) >= 15
    assert len({t.id for t in tasks}) == len(tasks)
    assert {t.kind for t in tasks} == {"vuln", "safe"}
    assert {"python", "javascript", "php", "java", "abap"} <= {t.language for t in tasks}
    test_tasks = [t for t in tasks if t.split == "test"]
    assert len(test_tasks) >= 10 and {t.kind for t in test_tasks} == {"vuln", "safe"}


def test_numbered_code_starts_at_one():
    task = next(t for t in load_tasks() if t.id == "py-sqli-fstring")
    lines = task.numbered_code().splitlines()
    assert lines[0].startswith("1 | import sqlite3")
    assert "SELECT" in lines[6]  # Zeile 7


def test_validate_rejects_wrong_line_numbers():
    task = Task(id="x", title="x", language="python", kind="vuln", code="a = 1\nb = 2",
                expected=(Expected(cwe="CWE-89", lines=(1, 1), hint="b ="),))
    with pytest.raises(ValueError, match="Hinweis"):
        validate(task)


def test_validate_rejects_safe_task_with_required_finding():
    task = Task(id="x", title="x", language="python", kind="safe", code="a = 1",
                expected=(Expected(cwe="CWE-89", lines=(1, 1), hint="a"),))
    with pytest.raises(ValueError, match="sichere"):
        validate(task)


def test_load_custom_folder(tmp_path):
    (tmp_path / "own.toml").write_text(
        'id = "own"\ntitle = "t"\nlanguage = "python"\nkind = "safe"\ncode = """\nprint(1)\n"""\n',
        encoding="utf-8")
    tasks = load_tasks(tmp_path)
    assert [t.id for t in tasks] == ["own"]
