# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from . import CREDIT, __version__, dates, report
from .config import ConfigError, load
from .drills import DRILLS
from .judge import BREAKS, UNKNOWN, UNSAFE, judge
from .rehearse import rehearse


def _run(a: argparse.Namespace) -> int:
    config = load(a.config)
    print(f"running {len(config.clients)} clients through the drills...", file=sys.stderr)
    records = rehearse(config, lambda c: print(f"  {c.name}", file=sys.stderr), a.workers)
    body = {"text": report.text, "markdown": report.markdown, "json": report.dump, "html": report.page}[a.format](records)
    if a.out:
        a.out.write_text(body, encoding="utf-8")
    else:
        sys.stdout.write(body)
    levels = {f.level for r in records for f in judge(r)}
    if levels & {BREAKS, UNSAFE}:
        return 1
    return 2 if UNKNOWN in levels or all(r.skipped for r in records) else 0


def _dates(a: argparse.Namespace) -> int:
    sys.stdout.write(dates.text(a.expires, a.until))
    return 0


def _list(_: argparse.Namespace) -> int:
    for d in DRILLS:
        print(f"{d.id:16}{d.about}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="renewdrill", description="Rehearse a certificate renewal before it happens.",
                                epilog=f"Exit codes of run: 0 every client is ready, 1 something breaks or is unsafe, 2 a client could not be judged, 3 error. {CREDIT}.")
    p.add_argument("--version", action="version", version=f"renewdrill {__version__} by Akhil Vase")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("run", help="run the clients in drill.toml through every drill")
    s.add_argument("config", type=Path, nargs="?", default=Path("drill.toml"))
    s.add_argument("--format", choices=("text", "markdown", "json", "html"), default="text")
    s.add_argument("--out", type=Path)
    s.add_argument("--workers", type=int, default=4)
    s.set_defaults(go=_run)
    s = sub.add_parser("dates", help="show how often one certificate has to be renewed from now on")
    s.add_argument("--expires", type=date.fromisoformat, required=True, help="when the current certificate ends, as 2027-02-10")
    s.add_argument("--until", type=date.fromisoformat, default=date(2029, 12, 31))
    s.set_defaults(go=_dates)
    s = sub.add_parser("drills", help="list the drills")
    s.set_defaults(go=_list)
    a = p.parse_args(argv)
    try:
        return a.go(a)
    except (ConfigError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
