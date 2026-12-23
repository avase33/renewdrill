# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
"""An integration that compares the server's certificate with the one it was given at the start."""
import hashlib
import ssl
import sys
import urllib.request

url, roots, expected = sys.argv[1:]
context = ssl.create_default_context(cafile=roots)


class Checked(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(Connection, req, context=context)


import http.client  # noqa: E402


class Connection(http.client.HTTPSConnection):
    def connect(self):
        super().connect()
        found = hashlib.sha256(self.sock.getpeercert(binary_form=True)).hexdigest()
        if found != expected:
            sys.exit("error: the server certificate is not the one we agreed on")


print(urllib.request.build_opener(Checked).open(url, timeout=10).read().decode())
