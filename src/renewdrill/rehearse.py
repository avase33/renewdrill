# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""Run every client against every drill."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .config import Client, Config, fill
from .drills import ATTACK, DRILLS, Drill, Stage, prepare
from .lab import Server, Visit

DROP = {"http_proxy", "https_proxy", "all_proxy"}


@dataclass(frozen=True)
class Outcome:
    worked: bool
    says: str = ""                 # the client's own last words
    alert: str = ""                # what it told the server
    reached: bool = True           # did it connect at all?
    after_handshake: bool = False  # it accepted the certificate first and gave up later
    unsteady: bool = False         # a second try went differently


@dataclass
class Record:
    client: Client
    outcomes: dict[str, Outcome] = field(default_factory=dict)
    skipped: str = ""


def _last_words(text: str) -> str:
    lines = [" ".join("".join(c if c.isprintable() else " " for c in x).split()) for x in text.splitlines()]
    lines = [x for x in lines if x]
    telling = [x for x in lines if any(w in x.lower() for w in ("error", "fail", "certificate", "pin", "days", "expire", "refus", "exception"))]
    chosen = (telling or lines or [""])[-1 if not telling else 0]
    return chosen if len(chosen) <= 160 else chosen[:157] + "..."


def once(client: Client, drill: Drill, stage: Stage, host: str, folder: Path) -> Outcome:
    setup = stage.setups[drill.id]
    with Server(setup, stage.client_ca if client.mutual else None) as server:
        words = {**stage.words, "host": host, "port": str(server.port), "url": f"https://{host}:{server.port}/", "client_cert": str(setup.client_cert), "here": str(folder)}
        env = {k: v for k, v in os.environ.items() if k.lower() not in DROP}
        # The usual ways to tell a program which roots to trust, so that ordinary clients need no changes.
        env |= dict.fromkeys(("SSL_CERT_FILE", "CURL_CA_BUNDLE", "REQUESTS_CA_BUNDLE", "NODE_EXTRA_CA_CERTS"), words["ca"])
        env |= {k: fill(v, words) for k, v in client.env.items()}
        command = [fill(x, words) for x in client.run]
        try:
            done = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True, errors="replace", timeout=client.timeout, stdin=subprocess.DEVNULL)
            worked, output = done.returncode == 0, done.stderr + "\n" + done.stdout
        except subprocess.TimeoutExpired:
            worked, output = False, f"no answer after {client.timeout:g} seconds"
        except OSError as e:
            worked, output = False, str(e)
    visits: list[Visit] = server.visits
    alert = next((v.said for v in visits if v.said), "")
    return Outcome(worked, "" if worked else _last_words(output), alert, bool(visits), any(v.handshake for v in visits))


def attempt(client: Client, drill: Drill, stage: Stage, host: str, folder: Path) -> Outcome:
    first = once(client, drill, stage, host, folder)
    if first.worked:
        return first
    second = once(client, drill, stage, host, folder)      # a slow machine is not a broken client
    return Outcome(True, unsteady=True) if second.worked else second


def rehearse(config: Config, on_done: Callable[[Client], None] | None = None, workers: int = 4) -> list[Record]:
    with tempfile.TemporaryDirectory(prefix="renewdrill-") as tmp:
        stage = prepare(Path(tmp), config.names, config.key)

        def one(client: Client) -> Record:
            record = Record(client)
            if not (shutil.which(client.run[0]) or (config.folder / client.run[0]).is_file()):
                record.skipped = f"{client.run[0]} is not installed"
                return record
            for drill in DRILLS:
                if drill.only_mutual and not client.mutual or drill.kind == ATTACK and client.monitor:
                    continue
                record.outcomes[drill.id] = attempt(client, drill, stage, config.host, config.folder)
                if drill.id == "today" and not record.outcomes["today"].worked:
                    break          # if today's certificate does not work, the rest says nothing
            if on_done:
                on_done(client)
            return record

        with ThreadPoolExecutor(workers) as pool:
            return list(pool.map(one, config.clients))
