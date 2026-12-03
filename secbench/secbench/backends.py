"""Anbindung an die Modelle.

- ``openai``: jede OpenAI-kompatible Schnittstelle (Ollama, llama.cpp-Server, Strata, LiteLLM, vLLM).
- ``anthropic``: Claude über die offizielle Anthropic-SDK. Mit ``--base-url`` lässt sich
  auch ein Anthropic-kompatibler lokaler Server ansprechen (z. B. Strata ``/v1/messages``).
- ``selftest``: antwortet immer perfekt – zum Prüfen der Installation, ganz ohne Modell.

Achtung Datenschutz: ``anthropic`` ohne ``--base-url`` schickt den Code an Anthropic.
Die mitgelieferten Aufgaben sind erfunden; eigene Aufgaben mit Kundencode nur lokal testen.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from .prompts import SYSTEM_PROMPT
from .tasks import Task

CLAUDE_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
RETRY_CODES = {429, 500, 502, 503, 504}
RETRY_WAITS = (5, 15, 30, 60, 90)  # Sekunden; Wartezeit zählt nicht zur gemessenen Antwortzeit


@dataclass
class Reply:
    text: str
    latency_s: float
    output_tokens: int = 0
    input_tokens: int = 0
    model: str = ""
    error: str = ""


class OpenAICompatBackend:
    name = "openai"

    def __init__(self, base_url: str, model: str, api_key: str | None = None,
                 temperature: float = 0.2, max_tokens: int = 4096, timeout: float = 900.0,
                 json_mode: bool = False):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.json_mode = json_mode

    def build_body(self, user_prompt: str, system: str = SYSTEM_PROMPT,
                   temperature: float | None = None) -> dict:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens,
        }
        if self.json_mode:
            body["response_format"] = {"type": "json_object"}
        return body

    def complete(self, task: Task, user_prompt: str, temperature: float | None = None,
                 system: str | None = None) -> Reply:
        return self.chat(system or SYSTEM_PROMPT, user_prompt, temperature)

    def chat(self, system: str, user_prompt: str, temperature: float | None = None) -> Reply:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(self.build_body(user_prompt, system, temperature)).encode(),
            headers=headers,
            method="POST",
        )
        start = time.monotonic()
        for attempt in range(len(RETRY_WAITS) + 1):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode())
                break
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:300]
                if e.code in RETRY_CODES and attempt < len(RETRY_WAITS):
                    time.sleep(RETRY_WAITS[attempt])  # Überlastung/Rate-Limit: warten statt Fehler zählen
                    start = time.monotonic()
                    continue
                return Reply("", time.monotonic() - start, error=f"HTTP {e.code}: {detail}")
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                return Reply("", time.monotonic() - start, error=f"Verbindungsfehler: {e}")
        latency = time.monotonic() - start
        try:
            text = data["choices"][0]["message"].get("content") or ""
        except (KeyError, IndexError, TypeError):
            return Reply("", latency, error=f"unerwartete Antwort: {str(data)[:300]}")
        usage = data.get("usage") or {}
        return Reply(text, latency,
                     output_tokens=int(usage.get("completion_tokens") or 0),
                     input_tokens=int(usage.get("prompt_tokens") or 0),
                     model=str(data.get("model", self.model)))


class AnthropicBackend:
    name = "anthropic"

    def __init__(self, model: str = CLAUDE_MODEL, base_url: str | None = None,
                 effort: str = "high", max_tokens: int = 16000):
        self.model = model
        self.base_url = base_url
        self.effort = effort
        self.max_tokens = max_tokens

    @property
    def is_anthropic_api(self) -> bool:
        return self.base_url is None

    def build_request(self, user_prompt: str, system: str = SYSTEM_PROMPT) -> dict:
        kwargs = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        if self.is_anthropic_api:
            # Nur bei der echten Claude-API: Denken mit einstellbarer Tiefe und
            # serverseitiges Fallback, falls eine Anfrage abgelehnt wird.
            kwargs.update(
                betas=[FALLBACK_BETA],
                fallbacks="default",
                thinking={"type": "adaptive"},
                output_config={"effort": self.effort},
            )
        return kwargs

    def complete(self, task: Task, user_prompt: str, temperature: float | None = None,
                 system: str | None = None) -> Reply:
        return self.chat(system or SYSTEM_PROMPT, user_prompt, temperature)

    def chat(self, system: str, user_prompt: str, temperature: float | None = None) -> Reply:
        # temperature wird bewusst ignoriert: aktuelle Claude-Modelle lehnen Sampling-Parameter ab.
        import anthropic  # erst hier, damit secbench auch ohne SDK läuft

        client = anthropic.Anthropic(base_url=self.base_url) if self.base_url else anthropic.Anthropic()
        kwargs = self.build_request(user_prompt, system)
        start = time.monotonic()
        try:
            if self.is_anthropic_api:
                response = client.beta.messages.create(**kwargs)
            else:
                response = client.messages.create(**kwargs)
        except anthropic.APIStatusError as e:
            return Reply("", time.monotonic() - start, error=f"API-Fehler {e.status_code}: {e.message}")
        except anthropic.APIConnectionError as e:
            return Reply("", time.monotonic() - start, error=f"Verbindungsfehler: {e}")
        latency = time.monotonic() - start
        if response.stop_reason == "refusal":
            category = getattr(getattr(response, "stop_details", None), "category", None)
            return Reply("", latency, model=response.model, error=f"abgelehnt (Kategorie: {category})")
        text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
        usage = response.usage
        return Reply(text, latency,
                     output_tokens=int(getattr(usage, "output_tokens", 0) or 0),
                     input_tokens=int(getattr(usage, "input_tokens", 0) or 0),
                     model=response.model)


class SelfTestBackend:
    """Kennt die Lösungen und antwortet perfekt – prüft Installation und Bewertung."""

    name = "selftest"
    model = "selftest"

    def chat(self, system: str, user_prompt: str, temperature: float | None = None) -> Reply:
        return Reply(json.dumps({"verdict": "real"}), latency_s=0.0, model="selftest")

    def complete(self, task: Task, user_prompt: str, temperature: float | None = None,
                 system: str | None = None) -> Reply:
        findings = [{"cwe": e.cwe, "line": e.lines[0], "severity": "high",
                     "title": e.description or e.cwe, "explanation": "Selbsttest"}
                    for e in task.expected if not e.optional]
        return Reply(json.dumps({"findings": findings}), latency_s=0.0, model="selftest")


class FileBackend:
    """Antworten aus Dateien – für Modelle ohne API, z. B. Claude-Code-Agenten.

    1. Lauf: fehlt ``DIR/answers/<aufgabe>.txt``, wird der exakte Prompt nach ``DIR/prompts/<aufgabe>.md``
       geschrieben (ohne Lösung). 2. Lauf, nachdem jemand die Antworten abgelegt hat: wird normal bewertet.
    Nur für Strategie ``direct`` (ein Aufruf pro Aufgabe).
    """

    name = "file"

    def __init__(self, directory: str, model: str = "agent"):
        from pathlib import Path
        self.dir = Path(directory)
        self.model = model

    def complete(self, task: Task, user_prompt: str, temperature: float | None = None,
                 system: str | None = None) -> Reply:
        answer = self.dir / "answers" / f"{task.id}.txt"
        if answer.exists():
            return Reply(answer.read_text(encoding="utf-8"), 0.0, model=self.model)
        prompts = self.dir / "prompts"
        prompts.mkdir(parents=True, exist_ok=True)
        (prompts / f"{task.id}.md").write_text(
            f"# System\n\n{system or SYSTEM_PROMPT}\n\n# Nutzer\n\n{user_prompt}\n", encoding="utf-8")
        return Reply("", 0.0, model=self.model, error="noch keine Antwort-Datei")

    def chat(self, system: str, user_prompt: str, temperature: float | None = None) -> Reply:
        return Reply("", 0.0, model=self.model, error="FileBackend kann nur Strategie direct")
