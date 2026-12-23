# renewdrill

Rehearse a certificate renewal before it happens. By Akhil Vase.

From March 15, 2027, a new public website certificate may last 100 days at most. From March 15, 2029, it is 47 days. So the thing that used to happen
once or twice a year will happen all the time, and every hidden assumption about "our certificate" gets tested every time.

Most tools tell you **when** a certificate ends. renewdrill tells you **what breaks** when it is replaced.

It builds a small lab on your machine, swaps in the certificates a renewal could bring, points your real clients at them, and reads what goes wrong.

![Ten clients, and what happens to each of them in every drill](docs/report.png)

```
mobile app: It remembers the public key.
  When   at the first renewal that makes a new key, as certbot does unless you tell it not to
  Proof  it said: "curl: (90) SSL: public key does not match pinned public key"
  Fix    Add the pin of a spare key now and ship it before the renewal, or keep the same key on purpose

bank connection: It logs in with a public website certificate.
  When   at the first renewal from March 15, 2027, and earlier with some CAs
  Proof  it said: "curl: (56) OpenSSL SSL_read: ... sslv3 alert unsupported certificate"
  Fix    Get a certificate for logging in from a private CA, and agree on it with the partner
```

## Try it

Needs Python 3.11 or newer. Everything stays on your machine: no CA account, no domain, no real certificate.

```bash
git clone https://github.com/avase33/renewdrill && cd renewdrill
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .

renewdrill run examples/drill.toml
renewdrill run examples/drill.toml --format html --out report.html
```

The example is a made-up shop with ten clients written with curl, Python, Node, Java, Go and OpenSSL. Seven of them hide a problem. Clients whose program
is not installed are skipped. On Windows the example needs a Unix-like shell for one client.

How many renewals are coming?

```
$ renewdrill dates --expires 2027-02-10
  2027: 5 renewals
  2028: 5 renewals
  2029: 10 renewals
```

## The drills

Each drill changes **one thing**, so a failure has one explanation.

| Drill | What changes | What a failure means |
|---|---|---|
| same key | Only the certificate | The client compares the exact certificate |
| new key | The key too | The client has the public key built in |
| new issuer | The issuing certificate | The client has the issuing certificate built in |
| new root | The root | The client has its own, old list of roots |
| key type | RSA becomes ECDSA, or the other way round | The client only accepts one type |
| 100 days, 47 days | How many days are left just before a renewal | An alarm or check that wants, say, 30 days |
| server only | Your own certificate may no longer be used to log in | You log in to a partner with a website certificate |
| no chain | The issuing certificate is missing on the server | Normal. It shows what this common mistake would do |
| expired, wrong name, stranger | A certificate that has to be refused | If it is **accepted**, the client does not check certificates |

## Use it on your own clients

Write `drill.toml`. A client is any command that connects and ends with exit code 0 when all is well.

```toml
[service]
host = "localhost"
key = "rsa"

[[client]]
name = "mobile app"
run = "curl -sSf --cacert {ca} --pinnedpubkey sha256//{today_key_pin} {url}"
```

renewdrill fills in the words in braces: the address of the lab, the roots to trust, and what a client would have remembered about today's certificate.
[docs/WRITING_DRILLS.md](docs/WRITING_DRILLS.md) lists them all and shows how to test an app with a pin inside.

Exit codes: 0 every client is ready, 1 something breaks or is unsafe, 2 a client could not be judged, 3 error. So it can run in CI.

## Does it work?

- **The lab is honest.** The tests read every lab certificate back and check that each drill changes only what it says. OpenSSL has to agree about which ones are valid.
- **The reasons are right.** Twelve small clients with known habits go in, and the right reason has to come out. The ten example clients are tested the same way.
- **Sabotage.** Breaking the code on purpose in 23 ways made the tests fail 23 times. One of those needed a new test first.

The clients and the rules were written together, so this shows that the known habits are recognised. Your clients may have habits nobody thought of.

## What it does not do

- It does not renew, install or find certificates. Use an ACME client and an inventory for that.
- It uses its own CA. A pin that is built into an app for your **real** certificate cannot be satisfied in the lab, so the pin has to be something you can set.
- It does not test the other half of a renewal: whether the new certificate is really loaded by your servers.
- It runs the commands in `drill.toml`. Only run files you trust.

More in [docs/LIMITS.md](docs/LIMITS.md). Version 0.1, no outside review.

## Where the dates come from

- 200, 100 and 47 days: [CA/Browser Forum ballot SC-081v3](https://cabforum.org/2025/04/11/ballot-sc081v3-introduce-schedule-of-reducing-validity-and-data-reuse-periods/)
- No more logging in with public website certificates: Chrome Root Program Policy, for certificates issued from March 15, 2027. Some CAs stopped earlier.

Both are about **public** certificates. A private CA makes its own rules.

## Credit and license

Created by **Akhil Vase**. Apache License 2.0: you may use and change it, but you must keep the copyright lines and the [NOTICE](NOTICE) file, and say what you changed.
