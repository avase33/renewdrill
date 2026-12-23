# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""Is the lab honest? The certificates are read back here, and checked by OpenSSL as well."""
import shutil
import subprocess
from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID

from renewdrill.authority import key_pin
from renewdrill.drills import DRILLS, prepare

NOW = datetime(2026, 12, 22, 12, tzinfo=UTC)


@pytest.fixture(scope="module", params=["rsa", "ec"])
def stage(request, tmp_path_factory):
    return prepare(tmp_path_factory.mktemp("lab"), ["localhost", "127.0.0.1"], request.param, datetime.now(UTC))


def read(stage, drill):
    return x509.load_pem_x509_certificates(stage.setups[drill].chain.read_bytes())


def facts(chain):
    leaf = chain[0]
    left = leaf.not_valid_after_utc - datetime.now(UTC)
    return {"certificate": leaf.fingerprint(leaf.signature_hash_algorithm), "key": key_pin(leaf), "key type": isinstance(leaf.public_key(), rsa.RSAPublicKey), "issuer": leaf.issuer.rfc4514_string(),
            "root": chain[1].issuer.rfc4514_string() if len(chain) > 1 else None, "days left": "many" if left > timedelta(days=40) else "gone" if left < timedelta(0) else left.days,
            "names": [str(n.value) for n in leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value], "chain": len(chain)}


@pytest.mark.parametrize("drill,changed", [
    ("same-key", set()), ("new-key", {"key"}), ("new-issuer", {"issuer"}), ("new-root", {"issuer", "root"}), ("other-key-type", {"key", "key type"}),
    ("100-days", {"days left"}), ("47-days", {"days left"}), ("no-chain", {"chain", "root"}), ("expired", {"days left"}), ("wrong-name", {"names"}), ("stranger", {"issuer", "root"})])
def test_a_drill_changes_only_what_it_says(stage, drill, changed):
    today, then = facts(read(stage, "today")), facts(read(stage, drill))
    assert {k for k in today if today[k] != then[k]} == changed | {"certificate"}


def test_days_left(stage):
    assert facts(read(stage, "100-days"))["days left"] == 33
    assert facts(read(stage, "47-days"))["days left"] in (15, 16)
    for drill, days in (("100-days", 100), ("47-days", 47)):
        leaf = read(stage, drill)[0]
        assert leaf.not_valid_after_utc - leaf.not_valid_before_utc == timedelta(days=days)


def test_only_the_new_client_certificate_loses_its_use(stage):
    uses = {}
    for d in ("today", "server-only"):
        cert = x509.load_pem_x509_certificates(stage.setups[d].client_cert.read_bytes())[0]
        uses[d] = set(cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value)
    assert uses["today"] - uses["server-only"] == {ExtendedKeyUsageOID.CLIENT_AUTH} and ExtendedKeyUsageOID.SERVER_AUTH in uses["server-only"]


@pytest.mark.skipif(not shutil.which("openssl"), reason="needs openssl")
@pytest.mark.parametrize("drill", [d.id for d in DRILLS])
def test_openssl_agrees(stage, drill, tmp_path):
    chain = stage.setups[drill].chain
    def verify(roots):
        return subprocess.run(["openssl", "verify", "-CAfile", stage.words[roots], "-untrusted", str(chain), "-purpose", "sslserver", "-verify_hostname", "localhost", str(chain)],
                              capture_output=True, text=True)
    good = drill not in ("no-chain", "expired", "wrong-name", "stranger")
    assert (verify("ca").returncode == 0) == good, verify("ca").stderr
    assert (verify("old_ca").returncode == 0) == (good and drill != "new-root")


def test_secrets_stay_private(stage):
    import os
    if os.name != "nt":
        for s in stage.setups.values():
            assert s.key.stat().st_mode & 0o077 == 0


def test_the_lifetime_follows_the_rules(tmp_path):
    from datetime import date

    from renewdrill.drills import longest
    assert [longest(date(*d)) for d in ((2026, 3, 14), (2026, 3, 15), (2027, 3, 14), (2027, 3, 15), (2029, 3, 14), (2029, 3, 15))] == [398, 200, 200, 100, 100, 47]
    chain = x509.load_pem_x509_certificates(prepare(tmp_path, ["localhost"], "ec", NOW).setups["same-key"].chain.read_bytes())
    assert chain[0].not_valid_after_utc - chain[0].not_valid_before_utc == timedelta(days=200)
