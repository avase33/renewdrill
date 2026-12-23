# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""A certificate authority that only exists for the length of a drill."""
from __future__ import annotations

import base64
import hashlib
import ipaddress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

Key = rsa.RSAPrivateKey | ec.EllipticCurvePrivateKey
SERVER, CLIENT = ExtendedKeyUsageOID.SERVER_AUTH, ExtendedKeyUsageOID.CLIENT_AUTH


def new_key(kind: str) -> Key:
    if kind == "rsa":
        return rsa.generate_private_key(65537, 2048)
    if kind == "ec":
        return ec.generate_private_key(ec.SECP256R1())
    raise ValueError(f"key must be rsa or ec, not {kind}")


def pem(cert: x509.Certificate) -> bytes:
    return cert.public_bytes(serialization.Encoding.PEM)


def key_pem(key: Key) -> bytes:
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())


def key_pin(cert: x509.Certificate) -> str:
    """The pin that apps, curl and HPKP use: SHA-256 of the public key, in base64."""
    spki = cert.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return base64.b64encode(hashlib.sha256(spki).digest()).decode()


def fingerprint(cert: x509.Certificate) -> str:
    return cert.fingerprint(hashes.SHA256()).hex()


def truststore(certs: list[x509.Certificate], password: bytes = b"changeit") -> bytes:
    entries = [pkcs12.PKCS12Certificate(c, f"root{i}".encode()) for i, c in enumerate(certs)]
    return pkcs12.serialize_java_truststore(entries, serialization.BestAvailableEncryption(password))


@dataclass(frozen=True)
class Holder:
    """A certificate and the private key that belongs to it."""
    cert: x509.Certificate
    key: Key


def _name(text: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "renewdrill lab, not a real CA"), x509.NameAttribute(NameOID.COMMON_NAME, text)])


def _build(subject: x509.Name, issuer: x509.Name, public: object, start: datetime, end: datetime) -> x509.CertificateBuilder:
    return (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer).public_key(public)  # type: ignore[arg-type]
            .serial_number(x509.random_serial_number()).not_valid_before(start).not_valid_after(end))


def _ca(title: str, parent: Holder | None, now: datetime) -> Holder:
    key = new_key("ec")
    issuer = parent.cert.subject if parent else _name(title)
    signer = parent.key if parent else key
    usage = x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False, key_encipherment=False,
                          data_encipherment=False, key_agreement=False, encipher_only=False, decipher_only=False)
    cert = (_build(_name(title), issuer, key.public_key(), now - timedelta(days=400), now + timedelta(days=3000))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0 if parent else 1), critical=True)
            .add_extension(usage, critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signer.public_key()), critical=False)
            .sign(signer, hashes.SHA256()))
    return Holder(cert, key)


class Authority:
    """A root and one issuing certificate under it. Issuing certificates use elliptic keys, as public CAs do more and more."""

    def __init__(self, title: str = "Lab", now: datetime | None = None) -> None:
        self.title, self.now = title, (now or datetime.now(UTC)).replace(microsecond=0)
        self.root = _ca(f"{title} root", None, self.now)
        self.issuing = _ca(f"{title} issuing 1", self.root, self.now)

    def second_issuing(self) -> Holder:
        return _ca(f"{self.title} issuing 2", self.root, self.now)

    def issue(self, names: list[str], key: Key, days: float, left: float, uses: tuple[x509.ObjectIdentifier, ...] = (SERVER,), by: Holder | None = None) -> Holder:
        """A certificate that was issued for `days` and still has `left` of them. A negative `left` means it has expired."""
        by = by or self.issuing
        end = self.now + timedelta(days=left)
        rsa_key = isinstance(key, rsa.RSAPrivateKey)
        usage = x509.KeyUsage(digital_signature=True, key_encipherment=rsa_key, key_cert_sign=False, crl_sign=False, content_commitment=False,
                              data_encipherment=False, key_agreement=False, encipher_only=False, decipher_only=False)
        cert = (_build(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, names[0])]), by.cert.subject, key.public_key(), end - timedelta(days=days), end)
                .add_extension(x509.SubjectAlternativeName([_alternative(n) for n in names]), critical=False)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(usage, critical=True)
                .add_extension(x509.ExtendedKeyUsage(list(uses)), critical=False)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(by.key.public_key()), critical=False)
                .sign(by.key, hashes.SHA256()))
        return Holder(cert, key)


def _alternative(name: str) -> x509.GeneralName:
    try:
        return x509.IPAddress(ipaddress.ip_address(name))
    except ValueError:
        return x509.DNSName(name)
