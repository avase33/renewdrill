// Copyright 2026 Akhil Vase
// SPDX-License-Identifier: Apache-2.0
// A Node service that checks which certificate signed the server's certificate.
const https = require("https"), fs = require("fs");
const [url, roots, issuer] = process.argv.slice(2);
https.get(url, { ca: fs.readFileSync(roots) }, (res) => {
  const signer = res.socket.getPeerCertificate(true).issuerCertificate;
  if (signer.fingerprint256.replaceAll(":", "").toLowerCase() !== issuer) {
    console.error("Error: unexpected issuer certificate");
    process.exit(1);
  }
  res.resume().on("end", () => process.exit(0));
}).on("error", (e) => { console.error("Error: " + e.message); process.exit(1); });
