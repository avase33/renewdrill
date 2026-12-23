# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""Read drill.toml: which service, and which clients depend on it."""
from __future__ import annotations

import shlex
import string
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

WORDS = {"url", "host", "port", "ca", "old_ca", "truststore", "old_truststore", "today_cert", "today_sha256", "today_key_pin", "issuer_sha256", "issuer_key_pin",
         "client_cert", "client_key", "here"}


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Client:
    name: str
    run: tuple[str, ...]
    mutual: bool = False           # it logs in with a certificate of its own
    monitor: bool = False          # it only looks at the certificate and sends nothing, like an expiry alarm
    timeout: float = 30.0
    env: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Config:
    host: str
    names: list[str]
    key: str
    clients: list[Client]
    folder: Path


def fill(text: str, words: dict[str, str]) -> str:
    """Replace {word}. Other braces are left alone, because commands may contain them."""
    for name, value in words.items():
        text = text.replace("{" + name + "}", value)
    return text


def _table(where: str, value: Any, allowed: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{where}: expected a table")
    if unknown := set(value) - allowed:
        raise ConfigError(f"{where}: unknown setting {', '.join(sorted(unknown))}")
    return value


def _check_words(where: str, text: str) -> None:
    try:
        used = {name for _, name, _, _ in string.Formatter().parse(text) if name}
    except ValueError:
        return                     # braces of the command's own
    for name in used:
        if name.isidentifier() and name not in WORDS and name.islower():
            raise ConfigError(f"{where}: there is no {{{name}}}. Known: {', '.join(sorted(WORDS))}")


def parse(data: dict[str, Any], folder: Path) -> Config:
    _table("drill.toml", data, {"service", "client"})
    service = _table("service", data.get("service", {}), {"host", "names", "key"})
    host = service.get("host", "localhost")
    key = service.get("key", "rsa")
    if key not in ("rsa", "ec"):
        raise ConfigError("service.key: rsa or ec")
    names = service.get("names", [host])
    if not isinstance(names, list) or host not in names:
        raise ConfigError("service.names: a list that contains service.host")
    clients = []
    for i, raw in enumerate(data.get("client") or [], 1):
        c = _table(f"client {i}", raw, {"name", "run", "mutual", "monitor", "timeout", "env"})
        where = f"client {c.get('name', i)}"
        run = c.get("run")
        command = shlex.split(run) if isinstance(run, str) else run
        if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
            raise ConfigError(f"{where}: run is a command, as text or as a list")
        for part in [*command, *c.get("env", {}).values()]:
            _check_words(where, part)
        clients.append(Client(str(c.get("name", command[0])), tuple(command), bool(c.get("mutual", False)), bool(c.get("monitor", False)), float(c.get("timeout", 30)), dict(c.get("env", {}))))
    if not clients:
        raise ConfigError("there are no clients to test. Add a [[client]] with a name and a run command")
    if len({c.name for c in clients}) != len(clients):
        raise ConfigError("two clients have the same name")
    return Config(host, names, key, clients, folder)


def load(path: Path) -> Config:
    try:
        return parse(tomllib.loads(path.read_text(encoding="utf-8")), path.resolve().parent)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path}: {e}") from None
