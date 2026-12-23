# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""A real TLS server on this machine for every drill. It writes down what each client did."""
from __future__ import annotations

import socket
import ssl
import threading
from dataclasses import dataclass, field
from pathlib import Path

from .drills import Setup

ANSWER = b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 14\r\nConnection: close\r\n\r\nrenewdrill ok\n"


@dataclass
class Visit:
    handshake: bool = False
    said: str = ""                 # the alert the client sent, or why the server refused it
    asked: bool = False            # did it send a request after the handshake?


@dataclass
class Server:
    setup: Setup
    mutual_ca: Path | None = None
    visits: list[Visit] = field(default_factory=list)

    def __enter__(self) -> Server:
        self._context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self._context.load_cert_chain(self.setup.chain, self.setup.key)
        self._context.minimum_version = ssl.TLSVersion.TLSv1_2
        if self.mutual_ca:
            self._context.verify_mode = ssl.CERT_REQUIRED
            self._context.load_verify_locations(self.mutual_ca)
        self._socket = socket.create_server(("127.0.0.1", 0))
        self.port: int = self._socket.getsockname()[1]
        self._stop = False
        threading.Thread(target=self._accept, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stop = True
        self._socket.close()

    def _accept(self) -> None:
        while not self._stop:
            try:
                raw, _ = self._socket.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(raw,), daemon=True).start()

    def _serve(self, raw: socket.socket) -> None:
        visit = Visit()
        self.visits.append(visit)
        raw.settimeout(10)
        try:
            with self._context.wrap_socket(raw, server_side=True) as tls:
                visit.handshake = True
                data = tls.recv(65536)      # with TLS 1.3 a client's refusal only shows up here
                if data:
                    visit.asked = True
                    tls.sendall(ANSWER)
                    tls.unwrap()
        except ssl.SSLError as e:
            if not visit.asked:
                visit.handshake = False
                visit.said = plain(e.reason or str(e))
        except OSError:
            pass
        finally:
            raw.close()


def plain(reason: str) -> str:
    """TLSV1_ALERT_UNKNOWN_CA -> unknown ca"""
    text = reason.lower().replace("_", " ")
    for start in ("tlsv13 alert ", "tlsv1 alert ", "sslv3 alert "):
        text = text.removeprefix(start)
    return text
