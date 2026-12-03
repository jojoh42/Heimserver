"""Kleine Kommandozeile zum Ausprobieren: recherche kb|search|fetch."""

from __future__ import annotations

import argparse
import json

from .config import load_config
from .server import Recherche


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="recherche")
    ap.add_argument("--config", help="Pfad zu recherche.toml (oder RECHERCHE_CONFIG)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("kb", help="Wissensdatenbank durchsuchen")
    k.add_argument("query")
    k.add_argument("-k", type=int, default=5)
    s = sub.add_parser("search", help="Websuche über SearXNG")
    s.add_argument("query")
    sp = sub.add_parser("sap", help="Live-Suche in SAP-Quellen")
    sp.add_argument("query")
    sp.add_argument("--quelle", default="alle", choices=["alle", "help", "community", "samples", "notes"])
    f = sub.add_parser("fetch", help="Seite einer freigegebenen Domain abrufen")
    f.add_argument("url")
    args = ap.parse_args(argv)

    r = Recherche(load_config(args.config))
    if args.cmd == "kb":
        out = r.kb_search(args.query, args.k)
    elif args.cmd == "search":
        out = r.web_search(args.query)
    elif args.cmd == "sap":
        out = r.sap_search(args.query, args.quelle)
    else:
        out = r.fetch_page(args.url)
    print(json.dumps(json.loads(out), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
