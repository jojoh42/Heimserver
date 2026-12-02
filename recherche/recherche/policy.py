"""Was darf ins Internet? Freigabeliste für Domains und Prüfung von Suchanfragen."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from .config import Config


class PolicyError(Exception):
    """Anfrage verstößt gegen die Recherche-Regeln."""


def check_url(url: str, cfg: Config) -> str:
    """Gibt den Host zurück, wenn die URL abgerufen werden darf, sonst PolicyError."""
    if cfg.is_offline:
        raise PolicyError("Offline-/Kundenmodus: keine Internet-Abrufe")
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not host:
        raise PolicyError(f"keine gültige URL: {url}")
    if parsed.scheme == "http":
        if host not in cfg.allow_http_hosts:
            raise PolicyError(f"nur https erlaubt: {url}")
    elif parsed.scheme != "https":
        raise PolicyError(f"Schema nicht erlaubt: {parsed.scheme}")
    if parsed.username or parsed.password:
        raise PolicyError("URLs mit Zugangsdaten sind nicht erlaubt")
    allowed = cfg.allowed_domains + cfg.allow_http_hosts
    if not any(host == d or host.endswith("." + d) for d in allowed):
        raise PolicyError(f"Domain nicht freigegeben: {host}")
    return host


_CODE_HINTS = re.compile(r"[{};]|=>|::|\bSELECT\b.*\bFROM\b|\bdef \w+\(|\bfunction\b", re.I)


def check_query(query: str, cfg: Config) -> str:
    """Prüft eine Suchanfrage, bevor sie an eine Suchmaschine geht."""
    if cfg.is_offline:
        raise PolicyError("Offline-/Kundenmodus: keine Websuche")
    q = " ".join(query.split())
    if not q:
        raise PolicyError("leere Suchanfrage")
    if len(q) > 200:
        raise PolicyError("Suchanfrage zu lang (max. 200 Zeichen) – keine Code-Ausschnitte suchen")
    lowered = q.lower()
    hit = next((t for t in cfg.block_terms if t and t in lowered), None)
    if hit:
        raise PolicyError(f"Suchanfrage enthält gesperrten Begriff ({hit!r}) – bitte allgemein formulieren")
    if len(_CODE_HINTS.findall(q)) >= 2:
        raise PolicyError("Suchanfrage sieht nach Quellcode aus – bitte nur Begriffe/Fehlermeldungen suchen")
    return q
