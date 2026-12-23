# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""How often will a certificate have to be renewed from now on?"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from .drills import longest


def renewals(expires: date, until: date) -> list[tuple[date, int]]:
    """(day, lifetime of the new certificate). Each renewal happens when a third of the lifetime is left."""
    out = []
    issued_for = 0
    day = expires - timedelta(days=30)             # the current one: a month before it ends
    while day <= until:
        issued_for = longest(day)
        out.append((day, issued_for))
        day += timedelta(days=issued_for * 2 // 3)
    return out


def text(expires: date, until: date) -> str:
    plan = renewals(expires, until)
    lines = ["Renewals of one public certificate, always with the longest lifetime allowed and renewed when a third is left:", ""]
    lines += [f"  {day}   valid for {days} days" for day, days in plan[:12]]
    if len(plan) > 12:
        lines.append(f"  ... and {len(plan) - 12} more until {until}")
    lines.append("")
    lines += [f"  {year}: {n} renewal{'s' * (n != 1)}" for year, n in sorted(Counter(d.year for d, _ in plan).items())]
    return "\n".join(lines) + "\n"
