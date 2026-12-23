# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
import sys
from pathlib import Path

import pytest

from renewdrill.config import parse
from renewdrill.rehearse import rehearse

HERE = Path(__file__).parent


def client(habit, *memory, roots="{ca}", **more):
    return {"name": more.pop("name", habit), "run": [sys.executable, str(HERE / "clients.py"), habit, "{url}", roots, *memory], **more}


@pytest.fixture(scope="session")
def drill():
    def run(*clients, **service):
        return rehearse(parse({"service": service, "client": list(clients)}, HERE))
    return run
