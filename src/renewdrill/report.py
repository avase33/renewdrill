# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""Show the result as text, Markdown, JSON or a web page."""
from __future__ import annotations

import html
import json
from typing import Any

from . import CREDIT
from .drills import ATTACK, DRILLS, MISTAKE, Drill
from .judge import BREAKS, UNKNOWN, UNSAFE, Finding, judge
from .rehearse import Record


def columns(records: list[Record]) -> list[Drill]:
    return [d for d in DRILLS if any(d.id in r.outcomes for r in records)]


def cell(record: Record, drill: Drill) -> str:
    o = record.outcomes.get(drill.id)
    if o is None:
        return ""
    if drill.kind == ATTACK:
        return "OPEN" if o.worked else "refused"
    if drill.kind == MISTAKE:
        return "ok" if o.worked else "stops"
    return "ok" if o.worked else "BREAKS"


def headline(records: list[Record]) -> str:
    tested = [r for r in records if not r.skipped]
    levels = [{f.level for f in judge(r)} for r in tested]
    breaks, unsafe, unknown = (sum(level in x for x in levels) for level in (BREAKS, UNSAFE, UNKNOWN))
    parts = [f"{breaks} of {len(tested)} clients will break at a renewal"]
    if unsafe:
        parts.append(f"{unsafe} accept{'s' * (unsafe == 1)} certificates that should be refused")
    if unknown:
        parts.append(f"{unknown} could not be judged")
    return ". ".join(parts) + "."


def _blocks(records: list[Record]) -> list[tuple[Record, list[Finding]]]:
    return [(r, judge(r)) for r in records]


def text(records: list[Record]) -> str:
    cols = columns(records)
    wide = max(len(r.client.name) for r in records) + 2
    out = [headline(records), "", " " * wide + "  ".join(f"{d.short:>{max(len(d.short), 7)}}" for d in cols)]
    for r in records:
        out.append(f"{r.client.name:{wide}}" + (r.skipped and f"skipped: {r.skipped}" or "  ".join(f"{cell(r, d):>{max(len(d.short), 7)}}" for d in cols).rstrip()))
    for r, findings in _blocks(records):
        for f in findings:
            out += ["", f"{r.client.name}: {f.what}."]
            if f.when:
                out.append(f"  When   {f.when}")
            if f.proof:
                out.append(f"  Proof  {f.proof}")
            out.append(f"  Fix    {f.fix}")
        shaky = [d.short for d in cols if (o := r.outcomes.get(d.id)) and o.unsteady]
        if shaky:
            out += ["", f"{r.client.name}: failed once and then worked ({', '.join(shaky)}). Look at it if this happens again."]
    return "\n".join(out) + f"\n\n{CREDIT}\n"


def markdown(records: list[Record]) -> str:
    cols = columns(records)
    out = [f"### {headline(records)}", "", "| | " + " | ".join(d.short for d in cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for r in records:
        cells = [r.skipped and "skipped" or cell(r, d) for d in cols]
        out.append(f"| {r.client.name} | " + " | ".join(f"**{c}**" if c in ("BREAKS", "OPEN") else c for c in cells) + " |")
    for r, findings in _blocks(records):
        out += [f"\n**{r.client.name}**: {f.what}{', ' + f.when if f.when else ''}. {f.fix}." for f in findings]
    return "\n".join(out) + f"\n\n{CREDIT}\n"


def as_dict(records: list[Record]) -> dict[str, Any]:
    return {"tool": CREDIT, "summary": headline(records), "clients": [
        {"name": r.client.name, "skipped": r.skipped or None, "drills": {d: {"worked": o.worked, "says": o.says, "alert": o.alert, "unsteady": o.unsteady} for d, o in r.outcomes.items()},
         "findings": [{"code": f.code, "level": f.level, "what": f.what, "when": f.when, "fix": f.fix, "proof": f.proof} for f in findings]} for r, findings in _blocks(records)]}


CSS = """:root{--ink:#1c1b22;--soft:#64616e;--line:#d9d6cf;--bad:#b42318;--good:#176b48;--paper:#fff;--bg:#f4f2ec}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 ui-sans-serif,system-ui,"Segoe UI",Roboto,sans-serif}
main{max-width:1260px;margin:0 auto;padding:36px 20px 60px}h1{font-size:28px;line-height:1.2;margin:0 0 22px}h2{font-size:17px;margin:0}
.wide{overflow-x:auto;background:var(--paper);border:1px solid var(--line);border-radius:6px}table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:10px 9px;text-align:center;border-bottom:1px solid var(--line);white-space:nowrap}th:first-child,td:first-child{text-align:left;font-weight:600;position:sticky;left:0;background:var(--paper)}
th{color:var(--soft);font-weight:500}tr:last-child td{border-bottom:0}.no{background:#fbe3df;color:var(--bad);font-weight:700}.yes{color:var(--good)}.mute{color:var(--soft)}
article{background:var(--paper);border:1px solid var(--line);border-radius:6px;padding:16px 18px;margin:12px 0}dl{display:grid;grid-template-columns:56px 1fr;gap:4px 12px;margin:8px 0 0}
dt{color:var(--soft)}dd{margin:0;overflow-wrap:anywhere}footer{margin-top:28px;color:var(--soft);font-size:14px}"""


def page(records: list[Record]) -> str:
    e, cols = html.escape, columns(records)
    style = {"BREAKS": "no", "OPEN": "no", "ok": "yes", "refused": "yes", "stops": "mute", "": "mute"}
    out = [f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="author" content="Akhil Vase"><title>renewdrill</title><style>{CSS}</style><main>',
           f"<h1>{e(headline(records))}</h1><div class=wide><table><tr><th>client</th>" + "".join(f'<th title="{e(d.about)}">{e(d.short)}</th>' for d in cols) + "</tr>"]
    for r in records:
        cells = f'<td class=mute colspan="{len(cols)}">skipped: {e(r.skipped)}</td>' if r.skipped else "".join(f'<td class="{style[cell(r, d)]}">{cell(r, d)}</td>' for d in cols)
        out.append(f"<tr><td>{e(r.client.name)}</td>{cells}</tr>")
    out.append("</table></div>")
    for r, findings in _blocks(records):
        for f in findings:
            rows = "".join(f"<dt>{k}</dt><dd>{e(v)}</dd>" for k, v in (("When", f.when), ("Proof", f.proof), ("Fix", f.fix)) if v)
            out.append(f"<article><h2>{e(r.client.name)}: {e(f.what)}</h2><dl>{rows}</dl></article>")
    return "".join(out) + f"<footer>{CREDIT}</footer></main></html>\n"


def dump(records: list[Record]) -> str:
    return json.dumps(as_dict(records), indent=2) + "\n"
