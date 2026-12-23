# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""Clients with a known habit go in, and the right reason has to come out."""
import shutil
import sys

import pytest
from conftest import HERE, client

from renewdrill.authority import Authority, pem
from renewdrill.config import load, parse
from renewdrill.judge import judge
from renewdrill.rehearse import rehearse

HABITS = {
    "ready": (client("ready"), set(), set()),
    "certificate": (client("certificate", "{today_sha256}"), {"remembers-certificate"}, {"same-key", "new-key", "new-issuer", "new-root", "other-key-type", "100-days", "47-days"}),
    "key": (client("key", "{today_key_pin}"), {"remembers-key"}, {"new-key", "other-key-type"}),
    "issuer": (client("issuer"), {"remembers-issuer"}, {"new-issuer", "new-root"}),
    "old roots": (client("ready", roots="{old_ca}", name="old roots"), {"old-roots"}, {"new-root"}),
    "one key type": (client("rsa-only"), {"one-key-type"}, {"other-key-type"}),
    "30 days": (client("days", "30", name="30 days"), {"wants-many-days"}, {"47-days"}),
    "60 days": (client("days", "60", name="60 days"), {"wants-many-days"}, {"100-days", "47-days"}),
    "logs in": (client("logs-in", "{client_cert}", "{client_key}", name="logs in", mutual=True), {"needs-client-use"}, {"server-only"}),
    "careless": (client("careless"), {"too-trusting"}, set()),
    "ignores names": (client("ignores-names", name="ignores names"), {"too-trusting"}, set()),
    "two habits": (client("key", "{today_key_pin}", roots="{old_ca}", name="two habits"), {"remembers-key", "old-roots"}, {"new-key", "other-key-type", "new-root"}),
}
RENEWALS = {"same-key", "new-key", "new-issuer", "new-root", "other-key-type", "100-days", "47-days", "server-only"}


@pytest.fixture(scope="module")
def results():
    config = parse({"client": [{**c, "name": name} for name, (c, _, _) in HABITS.items()]}, HERE)
    return {r.client.name: r for r in rehearse(config)}


@pytest.mark.parametrize("name", HABITS)
def test_the_reason_is_right(name, results):
    _, codes, broken = HABITS[name]
    record = results[name]
    assert {f.code for f in judge(record)} == codes
    assert {d for d in RENEWALS if d in record.outcomes and not record.outcomes[d].worked} == broken


def test_only_clients_that_log_in_get_that_drill(results):
    assert {n for n, r in results.items() if "server-only" in r.outcomes} == {"logs in"}


def test_attacks(results):
    def let_in(name):
        return {d for d in ("expired", "wrong-name", "stranger") if results[name].outcomes[d].worked}
    assert let_in("ready") == set() and let_in("careless") == {"expired", "wrong-name", "stranger"} and let_in("ignores names") == {"wrong-name"}


def test_the_date_in_a_finding(results):
    when = {n: judge(results[n])[0].when for n in ("30 days", "60 days", "logs in")}
    assert "March 15, 2029" in when["30 days"] and "March 15, 2027" in when["60 days"] and "March 15, 2027" in when["logs in"]


def test_proof_comes_from_the_client_itself(results):
    assert "another key" in judge(results["key"])[0].proof
    assert results["old roots"].outcomes["new-root"].alert == "unknown ca"
    assert results["certificate"].outcomes["same-key"].after_handshake


def test_elliptic_keys_too(drill):
    record = drill(client("key", "{today_key_pin}"), key="ec")[0]
    assert {f.code for f in judge(record)} == {"remembers-key"}


def test_a_client_that_never_worked_is_not_judged(drill, tmp_path):
    (tmp_path / "wrong.pem").write_bytes(pem(Authority("Wrong").root.cert))
    broken, silent = drill({"name": "broken", "run": [sys.executable, "-c", "raise SystemExit('error: my own bug')"]}, client("ready", roots=str(tmp_path / "wrong.pem"), name="silent"))
    for record in (broken, silent):
        (finding,) = judge(record)
        assert finding.code == "not-ready" and list(record.outcomes) == ["today"]
    assert "never reached" in judge(broken)[0].what and "my own bug" in judge(broken)[0].proof and "refused even a copy" in judge(silent)[0].what


def test_a_slow_client_is_cut_off(drill):
    record = drill(client("slow", timeout=1))[0]
    assert "no answer after 1 seconds" in record.outcomes["today"].says


def test_a_client_that_fails_only_once_is_called_unsteady(drill, tmp_path):
    flag = tmp_path / "flag"
    code = f"import pathlib,sys; p=pathlib.Path({str(flag)!r}); seen=p.exists(); p.touch(); sys.exit(0 if seen else 'error: hiccup')"
    record = drill({"name": "shaky", "run": [sys.executable, "-c", code]})[0]
    assert record.outcomes["today"].worked and record.outcomes["today"].unsteady and not record.outcomes["same-key"].unsteady


def test_a_monitor_is_not_blamed_for_looking(drill):
    record = drill(client("careless", monitor=True))[0]
    assert not judge(record) and "stranger" not in record.outcomes


def test_a_missing_program_is_skipped(drill):
    record = drill({"name": "x", "run": "no-such-program {url}"})[0]
    assert record.skipped == "no-such-program is not installed" and not judge(record)


EXPECTED = {"website check": set(), "mobile app": {"remembers-key"}, "partner script": {"remembers-certificate"}, "checkout service": {"remembers-issuer"}, "billing service": {"old-roots"},
            "report job": set(), "card terminal": {"one-key-type"}, "expiry alarm": {"wants-many-days"}, "bank connection": {"needs-client-use"}, "night backup": {"too-trusting"}}


def test_the_example_with_real_programs():
    """curl, OpenSSL, Python, Node, Java and Go, as far as they are installed."""
    records = rehearse(load(HERE.parent / "examples/drill.toml"))
    tested = [r for r in records if not r.skipped]
    if not shutil.which("curl"):
        pytest.skip("needs at least curl")
    assert {r.client.name: {f.code for f in judge(r)} for r in tested} == {r.client.name: EXPECTED[r.client.name] for r in tested}
