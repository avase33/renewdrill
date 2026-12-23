# Limits

By Akhil Vase. Version 0.1, no outside review.

- **It is a lab.** Load balancers, proxies, CDNs and inspection boxes between your clients and your servers are not in it.
- **The lab has its own CA.** An app with a fixed pin for your real key fails on the very first drill, and the report says it cannot judge it.
  Make the pin a setting, or build a test version.
- **One thing at a time.** Real renewals can change several things at once. If a client fails a single drill, it will also fail a renewal that includes that change.
- **A client that compares the exact certificate fails everything**, which hides any other problem it has. Fix that first and run the drill again.
- **Old issuing certificates, cross-signed roots, revocation (CRL, OCSP) and certificate transparency** are not tested. A browser may refuse things the lab accepts.
- **It trusts exit codes.** A client that prints an error and still ends with 0 counts as working.
- **"No chain" stops nearly every client.** That is normal, and it is not counted as a problem of the client.
- **The dates are for public certificates**, as published in December 2026. CAs may move earlier, and rules can change.

Private keys of the lab live in a temporary folder that only you can read, and are deleted at the end. The lab only listens on this machine.
