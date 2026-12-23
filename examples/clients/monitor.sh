#!/bin/sh
# Copyright 2026 Akhil Vase
# SPDX-License-Identifier: Apache-2.0
# The usual expiry check: raise an alarm when fewer than 30 days are left.
echo | openssl s_client -connect "$1" -servername "$2" 2>/dev/null | openssl x509 -noout -checkend 2592000 >/dev/null || {
  echo "error: certificate expires in less than 30 days" >&2
  exit 1
}
