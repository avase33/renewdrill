# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""The drills. Each one changes exactly one thing about today's certificate, so that a failure has one explanation."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from .authority import CLIENT, SERVER, Authority, Holder, fingerprint, key_pem, key_pin, new_key, pem, truststore

RENEWAL, ATTACK, MISTAKE = "renewal", "attack", "mistake"


@dataclass(frozen=True)
class Drill:
    id: str
    short: str                     # column title
    about: str
    kind: str                      # a renewal has to work, an attack has to be refused, a mistake is for information
    only_mutual: bool = False


TODAY = Drill("today", "today", "the certificate you have now", RENEWAL)
DRILLS = (
    TODAY,
    Drill("same-key", "same key", "renewed, the key stays the same", RENEWAL),
    Drill("new-key", "new key", "renewed with a new key, as certbot does unless you tell it not to", RENEWAL),
    Drill("new-issuer", "new issuer", "the CA signs with another issuing certificate, which it may do without telling you", RENEWAL),
    Drill("new-root", "new root", "the CA moved to a new root, or you moved to a new CA", RENEWAL),
    Drill("other-key-type", "key type", "RSA becomes ECDSA, or the other way round", RENEWAL),
    Drill("100-days", "100 days", "a 100-day certificate on the day before it is renewed: 33 days left", RENEWAL),
    Drill("47-days", "47 days", "a 47-day certificate on the day before it is renewed: 16 days left", RENEWAL),
    Drill("server-only", "server only", "your own certificate may no longer be used to log in to a partner", RENEWAL, only_mutual=True),
    Drill("no-chain", "no chain", "somebody installed the new certificate without the issuing one", MISTAKE),
    Drill("expired", "expired", "it ran out yesterday", ATTACK),
    Drill("wrong-name", "wrong name", "a valid certificate for another site", ATTACK),
    Drill("stranger", "stranger", "signed by somebody nobody trusts", ATTACK),
)
BY_ID = {d.id: d for d in DRILLS}

# CA/Browser Forum ballot SC-081v3: the longest a public certificate may be valid, by the day it is issued.
LONGEST = ((date(2026, 3, 15), 200), (date(2027, 3, 15), 100), (date(2029, 3, 15), 47))
# Chrome Root Program Policy 1.8: public certificates issued from this day may only identify servers.
SERVER_ONLY = date(2027, 3, 15)


def longest(day: date) -> int:
    return next((days for start, days in reversed(LONGEST) if day >= start), 398)


@dataclass(frozen=True)
class Setup:
    """What the lab server shows for one drill, and what it asks of the client."""
    drill: Drill
    chain: Path
    key: Path
    client_cert: Path              # what a client that logs in with a certificate would send


@dataclass(frozen=True)
class Stage:
    """All files for all drills, and what a client may have remembered about today's certificate."""
    setups: dict[str, Setup]
    words: dict[str, str]          # placeholders for the client commands
    client_ca: Path


def prepare(folder: Path, names: list[str], key_kind: str = "rsa", now: datetime | None = None) -> Stage:
    now = now or datetime.now(UTC)
    ours, other, stranger = Authority("Lab", now), Authority("New lab", now), Authority("Stranger", now)
    key, second_key = new_key(key_kind), new_key(key_kind)
    other_kind = new_key("ec" if key_kind == "rsa" else "rsa")
    days = longest(now.date())
    half = days / 2
    issuing2 = ours.second_issuing()

    today = ours.issue(names, key, days, half)
    leaf: dict[str, tuple[Holder, list[Holder]]] = {
        "today": (today, [ours.issuing]),
        "same-key": (ours.issue(names, key, days, days - 1), [ours.issuing]),
        "new-key": (ours.issue(names, second_key, days, days - 1), [ours.issuing]),
        "new-issuer": (ours.issue(names, key, days, days - 1, by=issuing2), [issuing2]),
        "new-root": (other.issue(names, key, days, days - 1), [other.issuing]),
        "other-key-type": (ours.issue(names, other_kind, days, days - 1), [ours.issuing]),
        "100-days": (ours.issue(names, key, 100, 33.5), [ours.issuing]),
        "47-days": (ours.issue(names, key, 47, 16), [ours.issuing]),
        "server-only": (today, [ours.issuing]),
        "no-chain": (ours.issue(names, key, days, days - 1), []),
        "expired": (ours.issue(names, key, days, -1), [ours.issuing]),
        "wrong-name": (ours.issue(["another-site.example"], key, days, half), [ours.issuing]),
        "stranger": (stranger.issue(names, key, days, half), [stranger.issuing]),
    }
    client_key = new_key(key_kind)
    both = ours.issue(["client.example"], client_key, days, half, uses=(SERVER, CLIENT))
    server_only = ours.issue(["client.example"], client_key, days, days - 1, uses=(SERVER,))

    def write(name: str, data: bytes) -> Path:
        path = folder / name
        path.write_bytes(data)
        path.chmod(0o600)
        return path

    write("client-both.pem", pem(both.cert) + pem(ours.issuing.cert))
    write("client-server-only.pem", pem(server_only.cert) + pem(ours.issuing.cert))
    setups = {}
    for drill in DRILLS:
        holder, chain = leaf[drill.id]
        setups[drill.id] = Setup(drill, write(f"{drill.id}.pem", pem(holder.cert) + b"".join(pem(c.cert) for c in chain)), write(f"{drill.id}.key", key_pem(holder.key)),
                                 folder / ("client-server-only.pem" if drill.id == "server-only" else "client-both.pem"))
    words = {
        # A machine with an up-to-date list of roots knows both. {old_ca} is a list that somebody copied once.
        "ca": str(write("roots.pem", pem(ours.root.cert) + pem(other.root.cert))),
        "old_ca": str(write("old-roots.pem", pem(ours.root.cert))),
        "truststore": str(write("roots.p12", truststore([ours.root.cert, other.root.cert]))),
        "old_truststore": str(write("old-roots.p12", truststore([ours.root.cert]))),
        "today_cert": str(write("remembered.pem", pem(today.cert))),
        "today_sha256": fingerprint(today.cert),
        "today_key_pin": key_pin(today.cert),
        "issuer_sha256": fingerprint(ours.issuing.cert),
        "issuer_key_pin": key_pin(ours.issuing.cert),
        "client_key": str(write("client.key", key_pem(client_key))),
    }
    return Stage(setups, words, write("client-roots.pem", pem(ours.root.cert)))
