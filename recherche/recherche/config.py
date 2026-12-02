"""Einstellungen aus ``recherche.toml`` (Pfad über ``RECHERCHE_CONFIG``).

Wichtig:
- ``allowed_domains``: nur von diesen Domains (und ihren Subdomains) werden Seiten abgerufen.
- ``offline = true`` oder ``RECHERCHE_OFFLINE=1``: Kundenmodus, keine Internet-Anfragen,
  nur die lokale Wissensdatenbank.
- ``block_terms``: Suchanfragen mit diesen Begriffen (z. B. Kunden- oder Projektnamen)
  werden nicht ans Internet geschickt.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_DOMAINS = [
    "help.sap.com", "community.sap.com", "github.com", "raw.githubusercontent.com",
    "owasp.org", "cheatsheetseries.owasp.org", "cwe.mitre.org", "nvd.nist.gov", "cve.org",
    "docs.python.org", "developer.mozilla.org", "abaplint.app",
]


@dataclass
class Source:
    name: str
    url: str
    file: str


@dataclass
class Config:
    allowed_domains: list[str] = field(default_factory=lambda: list(DEFAULT_DOMAINS))
    allow_http_hosts: list[str] = field(default_factory=list)  # nur für lokale Dienste/Tests
    searxng_url: str = "http://127.0.0.1:8888"
    offline: bool = False
    block_terms: list[str] = field(default_factory=list)
    kb_dir: Path = Path("kb")
    max_bytes: int = 2_000_000
    max_chars: int = 20_000
    timeout: float = 20.0
    sources: list[Source] = field(default_factory=list)

    @property
    def is_offline(self) -> bool:
        return self.offline or os.environ.get("RECHERCHE_OFFLINE", "") in {"1", "true", "yes"}


def load_config(path: str | Path | None = None) -> Config:
    path = path or os.environ.get("RECHERCHE_CONFIG")
    if not path:
        return Config()
    p = Path(path)
    raw = tomllib.loads(p.read_text(encoding="utf-8"))
    base = p.parent
    cfg = Config()
    for key in ("allowed_domains", "allow_http_hosts", "block_terms"):
        if key in raw:
            setattr(cfg, key, [str(x).lower() for x in raw[key]])
    for key in ("searxng_url", "offline", "max_bytes", "max_chars", "timeout"):
        if key in raw:
            setattr(cfg, key, raw[key])
    if "kb_dir" in raw:
        cfg.kb_dir = (base / raw["kb_dir"]).resolve()
    cfg.sources = [Source(s["name"], s["url"], s["file"]) for s in raw.get("sources", [])]
    return cfg
