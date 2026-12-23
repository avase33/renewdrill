# Writing drills

By Akhil Vase

A client is any command that connects to `{url}` (or `{host}` and `{port}`) and ends with exit code 0 when all is well. It can be a real program, a health check or a small script.

## The words

| Word | What it becomes |
|---|---|
| `{url}`, `{host}`, `{port}` | The lab server |
| `{ca}` | Roots to trust, as an up-to-date machine would have them. Includes the new root |
| `{old_ca}` | The same without the new root: a list somebody copied once |
| `{truststore}`, `{old_truststore}` | The same two for Java (PKCS12, password `changeit`) |
| `{today_key_pin}` | SHA-256 of today's public key in base64, as used by curl, OkHttp and Android |
| `{today_sha256}`, `{today_cert}` | Fingerprint of today's certificate, and the file |
| `{issuer_key_pin}`, `{issuer_sha256}` | The same for the issuing certificate |
| `{client_cert}`, `{client_key}` | For clients that log in with a certificate |
| `{here}` | The folder of `drill.toml` |

`SSL_CERT_FILE`, `CURL_CA_BUNDLE`, `REQUESTS_CA_BUNDLE` and `NODE_EXTRA_CA_CERTS` are set to `{ca}`, so many programs need no change at all.

## Settings of a client

| Setting | Meaning |
|---|---|
| `name`, `run` | What it is called, and the command, as text or as a list |
| `mutual = true` | It logs in with a certificate. The lab server then asks for one |
| `monitor = true` | It only looks at the certificate and sends nothing, so accepting a bad one is not a risk |
| `timeout = 30` | Seconds |
| `env = {NAME = "value"}` | Extra environment variables. Words work here too |

## Examples

An app that reads its pins from the environment:

```toml
[[client]]
name = "app"
run = "./app-under-test --once {url}"
env = {APP_PIN = "sha256/{today_key_pin}", APP_ROOTS = "{ca}"}
```

An app with a spare pin, to prove that the spare works. The second pin is a placeholder for your spare key:

```toml
run = "curl -sSf --cacert {ca} --pinnedpubkey 'sha256//{today_key_pin};sha256//{issuer_key_pin}' {url}"
```

This one still breaks with a new key, because curl only looks at the server's own certificate. That is the kind of surprise a drill is for.

A Java service:

```toml
run = "java -Djavax.net.ssl.trustStore={truststore} -Djavax.net.ssl.trustStorePassword=changeit -jar service.jar --self-test {url}"
```

A partner connection:

```toml
[[client]]
name = "bank"
run = "curl -sSf --cacert {ca} --cert {client_cert} --key {client_key} {url}"
mutual = true
```

## Another host name

The lab listens on 127.0.0.1. If your client insists on a real name, set `host = "shop.example"` and add `127.0.0.1 shop.example` to the hosts file of a **test** machine,
or use the client's own option, such as curl's `--connect-to`.
