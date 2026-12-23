# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""Small clients with known habits: python clients.py <habit> <url> <roots> [what it remembers]."""
import base64
import hashlib
import socket
import ssl
import sys
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import serialization

habit, url, roots, *memory = sys.argv[1:]
place = urlsplit(url)
context = ssl.create_default_context(cafile=roots)
if habit == "careless":
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
if habit == "ignores-names":
    context.check_hostname = False
if habit == "rsa-only":
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.set_ciphers("ECDHE-RSA-AES128-GCM-SHA256")
if habit == "logs-in":
    context.load_cert_chain(memory[0], memory[1])
if habit == "slow":
    time.sleep(60)
with socket.create_connection((place.hostname, place.port), 10) as raw, context.wrap_socket(raw, server_hostname=place.hostname) as tls:
    der = tls.getpeercert(binary_form=True)
    cert = x509.load_der_x509_certificate(der)
    if habit == "certificate" and hashlib.sha256(der).hexdigest() != memory[0]:
        sys.exit("error: another certificate")
    spki = cert.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    if habit == "key" and base64.b64encode(hashlib.sha256(spki).digest()).decode() != memory[0]:
        sys.exit("error: another key")
    if habit == "issuer" and not cert.issuer.rfc4514_string().startswith("CN=Lab issuing 1,"):
        sys.exit("error: another issuer")
    if habit == "days" and cert.not_valid_after_utc - datetime.now(UTC) < timedelta(days=int(memory[0])):
        sys.exit("error: too few days left")
    tls.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
    if b"renewdrill ok" not in tls.recv(1000) + tls.recv(1000):
        sys.exit("error: no answer")
