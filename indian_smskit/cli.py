"""Command line: ``smskit lookup VM-HDFCBK-S``, ``smskit search --category Bank``, ``smskit stats``."""
from __future__ import annotations

import argparse
import json
import sys

from . import SMSKit, __version__


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="smskit", description="Indian SMS sender-ID lookup")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("lookup", help="look up sender IDs")
    a.add_argument("senders", nargs="+")
    a.add_argument("--fuzzy", action="store_true", help="allow approximate matches (off by default)")
    s = sub.add_parser("search", help="search entities")
    s.add_argument("--entity")
    s.add_argument("--category")
    s.add_argument("--limit", type=int, default=10)
    sub.add_parser("stats", help="dataset statistics")
    u = sub.add_parser("update", help="download a newer dataset")
    u.add_argument("--url")
    u.add_argument("--meta-url")
    args = p.parse_args(argv)

    kit = SMSKit()
    if args.cmd == "lookup":
        out = [kit.lookup(x, use_fuzzy=args.fuzzy) or {"input": x, "found": False} for x in args.senders]
    elif args.cmd == "search":
        out = kit.search(args.entity, args.category, limit=args.limit)
    elif args.cmd == "stats":
        out = kit.get_stats()
    else:
        out = {"updated": kit.update(url=args.url, meta_url=args.meta_url)}
    json.dump(out, sys.stdout, indent=2, default=str)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
