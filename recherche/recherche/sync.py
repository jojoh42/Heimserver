"""Quellen aus ``recherche.toml`` in die Wissensdatenbank laden (regelmäßig, z. B. per cron).

Nur Quellen von freigegebenen Domains; HTML wird in Text umgewandelt. Inhalte nur für den
eigenen Gebrauch speichern und nicht weitergeben (Urheberrecht der jeweiligen Seiten beachten).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .config import load_config
from .policy import PolicyError
from .web import fetch_page


def sync(cfg, out=print, pause: float = 1.0) -> tuple[int, int]:
    cfg.kb_dir.mkdir(parents=True, exist_ok=True)
    ok = failed = 0
    for i, src in enumerate(cfg.sources):
        if i:
            time.sleep(pause)  # Seiten schonen
        try:
            page = fetch_page(src.url, cfg)
        except PolicyError as e:
            out(f"  ✗ {src.name}: {e}")
            failed += 1
            continue
        if page.get("error"):
            out(f"  ✗ {src.name}: {page['error']}")
            failed += 1
            continue
        target = (cfg.kb_dir / src.file).resolve()
        if cfg.kb_dir.resolve() not in target.parents:
            out(f"  ✗ {src.name}: Zielpfad außerhalb der Wissensdatenbank")
            failed += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        header = f"<!-- Quelle: {src.url} | geladen {time.strftime('%Y-%m-%d')} -->\n"
        target.write_text(header + page["text"], encoding="utf-8")
        note = " (gekürzt)" if page.get("truncated") else ""
        out(f"  ✓ {src.name} -> {src.file}{note}")
        ok += 1
    return ok, failed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="recherche-sync", description=__doc__)
    ap.add_argument("--config", help="Pfad zu recherche.toml (oder RECHERCHE_CONFIG)")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    cfg.max_chars = max(cfg.max_chars, 2_000_000)  # für die Datenbank ganze Dokumente speichern
    if not cfg.sources:
        print("Keine Quellen in der Konfiguration ([[sources]]).", file=sys.stderr)
        return 1
    print(f"Lade {len(cfg.sources)} Quellen nach {cfg.kb_dir} …")
    ok, failed = sync(cfg)
    print(f"Fertig: {ok} geladen, {failed} fehlgeschlagen.")
    return 0 if not failed else 3


if __name__ == "__main__":
    raise SystemExit(main())
