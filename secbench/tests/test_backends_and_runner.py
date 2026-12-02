import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from secbench.backends import FALLBACK_BETA, AnthropicBackend, OpenAICompatBackend, SelfTestBackend
from secbench.cli import main
from secbench.runner import load_results, run_tasks, summarize
from secbench.tasks import load_tasks


class FakeOpenAI(BaseHTTPRequestHandler):
    requests: list[dict] = []
    answer = '{"findings": [{"cwe": "CWE-89", "line": 7, "severity": "high", "title": "SQLi"}]}'

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOpenAI.requests.append({"path": self.path, "body": body,
                                    "auth": self.headers.get("Authorization")})
        data = {"model": body["model"],
                "choices": [{"message": {"role": "assistant", "content": FakeOpenAI.answer}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 30}}
        raw = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@pytest.fixture
def fake_server():
    FakeOpenAI.requests = []
    server = HTTPServer(("127.0.0.1", 0), FakeOpenAI)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/v1"
    server.shutdown()


def test_openai_backend_request_and_scoring(fake_server, tmp_path):
    tasks = [t for t in load_tasks() if t.id == "py-sqli-fstring"]
    backend = OpenAICompatBackend(fake_server, "qwen3:14b", api_key="geheim", json_mode=True)
    out = run_tasks(backend, tasks, tmp_path)

    req = FakeOpenAI.requests[0]
    assert req["path"] == "/v1/chat/completions"
    assert req["auth"] == "Bearer geheim"
    assert req["body"]["model"] == "qwen3:14b"
    assert req["body"]["response_format"] == {"type": "json_object"}
    assert "7 |" in req["body"]["messages"][1]["content"]

    rec = load_results(out)[0]
    assert rec["error"] == ""
    assert rec["score"]["tp"] == 1
    assert rec["output_tokens"] == 30


def test_openai_backend_connection_error(tmp_path):
    backend = OpenAICompatBackend("http://127.0.0.1:9/v1", "x", timeout=2)
    out = run_tasks(backend, load_tasks()[:1], tmp_path)
    rec = load_results(out)[0]
    assert rec["error"].startswith("Verbindungsfehler")
    assert summarize([rec]).errors == 1


def test_anthropic_request_uses_fallbacks_only_against_claude_api():
    cloud = AnthropicBackend().build_request("hallo")
    assert cloud["model"] == "claude-opus-5-5"
    assert cloud["betas"] == [FALLBACK_BETA]
    assert cloud["fallbacks"] == "default"
    assert cloud["output_config"] == {"effort": "high"}

    local = AnthropicBackend(model="flash-next", base_url="http://localhost:8080").build_request("hallo")
    assert "betas" not in local and "fallbacks" not in local and "thinking" not in local
    assert local["model"] == "flash-next"


def test_selftest_scores_perfectly(tmp_path):
    tasks = load_tasks()
    s = summarize(load_results(run_tasks(SelfTestBackend(), tasks, tmp_path)))
    assert s.tasks == len(tasks)
    assert s.recall == 1.0 and s.precision == 1.0 and s.f1 == 1.0
    assert s.fp_on_safe == 0 and s.safe_clean == s.safe_tasks


def test_cli_selftest_and_report(tmp_path, capsys):
    assert main(["run", "--backend", "selftest", "--out", str(tmp_path), "--label", "probe"]) == 0
    out = capsys.readouterr().out
    assert "| probe | selftest: selftest |" in out
    files = list(tmp_path.glob("*.jsonl"))
    assert main(["report", "--details", *map(str, files)]) == 0
    assert "abap-os-command" in capsys.readouterr().out


def test_cli_requires_confirmation_before_sending_to_claude(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["run", "--backend", "anthropic", "--out", str(tmp_path)])
    assert exc.value.code == 2


@pytest.mark.parametrize("strategy", ["direct", "sast", "vote", "verify"])
def test_selftest_all_strategies(strategy, tmp_path):
    tasks = load_tasks()
    out = run_tasks(SelfTestBackend(), tasks, tmp_path, strategy=strategy)
    recs = load_results(out)
    assert {r["strategy"] for r in recs} == {strategy}
    s = summarize(recs)
    assert s.recall == 1.0 and s.precision == 1.0
