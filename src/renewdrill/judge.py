# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""Turn the pattern of failures into a reason, a date and a fix."""
from __future__ import annotations

from dataclasses import dataclass

from .drills import BY_ID, LONGEST, SERVER_ONLY
from .rehearse import Record

FIRST_100 = f"{LONGEST[1][0]:%B} {LONGEST[1][0].day}, {LONGEST[1][0].year}"
FIRST_47 = f"{LONGEST[2][0]:%B} {LONGEST[2][0].day}, {LONGEST[2][0].year}"
FROM_SERVER_ONLY = f"{SERVER_ONLY:%B} {SERVER_ONLY.day}, {SERVER_ONLY.year}"

BREAKS, UNSAFE, UNKNOWN = "breaks", "unsafe", "unknown"


@dataclass(frozen=True)
class Finding:
    code: str
    level: str
    what: str
    when: str
    fix: str
    proof: str = ""


def _proof(record: Record, drill: str) -> str:
    o = record.outcomes[drill]
    if o.says:
        return f'it said: "{o.says}"'
    if o.alert:
        return f'it told the server: "{o.alert}"'
    return "it accepted the certificate and then closed the connection" if o.after_handshake else ""


def judge(record: Record) -> list[Finding]:
    """Each drill changes one thing, so the first drill that fails in each row names the reason."""
    if record.skipped:
        return []
    o = record.outcomes

    def fails(drill: str) -> bool:
        return drill in o and not o[drill].worked

    if fails("today"):
        t = o["today"]
        why = "It never reached the lab server." if not t.reached else "It refused even a copy of today's certificate."
        return [Finding("not-ready", UNKNOWN, f"{why} The drill cannot say anything about it yet",
                        "", "Point it at {url} and make it trust {ca}. If it has a real pin built in, use the placeholders for pins", _proof(record, "today"))]
    out = []

    def add(code: str, drill: str, what: str, when: str, fix: str, level: str = BREAKS) -> None:
        out.append(Finding(code, level, what, when, fix, _proof(record, drill)))

    if fails("same-key"):
        add("remembers-certificate", "same-key", "It remembers the exact certificate", "at the very next renewal",
            "Stop comparing the certificate. If you need a pin, pin the public key and add a second, spare key")
    else:
        if fails("new-key"):
            add("remembers-key", "new-key", "It remembers the public key", "at the first renewal that makes a new key, as certbot does unless you tell it not to",
                "Add the pin of a spare key now and ship it before the renewal, or keep the same key on purpose")
        if fails("new-issuer"):
            add("remembers-issuer", "new-issuer", "It remembers the issuing certificate", "on the day your CA changes it, and the CA does not have to tell you",
                "Trust the root instead of the issuing certificate")
        elif fails("new-root"):
            add("old-roots", "new-root", "It has its own, old list of roots", "when your CA moves to a new root, or you change CA",
                "Use the list of the operating system, or update the copied list as part of every release")
        if fails("other-key-type") and not fails("new-key"):
            add("one-key-type", "other-key-type", "It only accepts one type of key", "if a renewal switches between RSA and ECDSA",
                "Allow both types, or fix the key type in the renewal settings")
        if fails("100-days"):
            add("wants-many-days", "100-days", "It wants more days than a 100-day certificate has left", f"from {FIRST_100}, shortly before every renewal",
                "Warn when a renewal is late, not when a fixed number of days is left")
        elif fails("47-days"):
            add("wants-many-days", "47-days", "It wants more days than a 47-day certificate has left", f"from {FIRST_47}, shortly before every renewal",
                "Warn when a renewal is late, not when a fixed number of days is left")
    if fails("server-only"):
        add("needs-client-use", "server-only", "It logs in with a public website certificate", f"at the first renewal from {FROM_SERVER_ONLY}, and earlier with some CAs",
            "Get a certificate for logging in from a private CA, and agree on it with the partner")
    trusting = [BY_ID[d].short for d in ("expired", "wrong-name", "stranger") if d in o and o[d].worked]
    if trusting:
        out.append(Finding("too-trusting", UNSAFE, f"It accepts certificates it should refuse ({', '.join(trusting)})", "now: anybody in between can read and change the traffic",
                           "Switch certificate checking back on"))
    return out
