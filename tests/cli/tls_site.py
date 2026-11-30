"""A local https server for the download tests: a throwaway certificate authority and a server
certificate for 127.0.0.1 made with the openssl command line, and a threaded server that serves
a folder (for example a real `build_site.py` output) or fixed answers. A client trusts it only
through SSL_CERT_FILE=<trust.pem> (the system bundle plus the test CA); nothing in opp knows it is
a test."""
from __future__ import annotations

import http.server
import os
import shutil
import ssl
import subprocess
import threading
from pathlib import Path

import pytest


def system_bundle() -> Path:
    """The CA bundle this machine trusts (SSL_CERT_FILE when set, else OpenSSL's default file)."""
    paths = ssl.get_default_verify_paths()
    candidates = [os.environ.get("SSL_CERT_FILE"), paths.cafile, paths.openssl_cafile,
                  "/etc/ssl/certs/ca-certificates.crt"]
    system = next((Path(c) for c in candidates if c and Path(c).is_file()), None)
    if system is None:
        pytest.fail("no system CA bundle was found to extend with the test CA")
    return system


def trust_file(ca: Path, folder: Path) -> Path:
    """The machine's own CA bundle plus the test CA: SSL_CERT_FILE replaces the trust store of every
    process that reads it, uv included, which still has to reach the package index."""
    out = folder / "trust.pem"
    out.write_bytes(system_bundle().read_bytes().rstrip(b"\n") + b"\n" + ca.read_bytes())
    return out


def https_env(env: dict, trust: Path) -> dict:
    """`env` trusting exactly the CA bundle `trust` (uv reads it too) and reaching 127.0.0.1
    directly, never through a proxy."""
    env = type(env)(env)
    env.pop("SSL_CERT_DIR", None)
    env["SSL_CERT_FILE"] = str(trust)
    for k in ("NO_PROXY", "no_proxy"):
        env[k] = ",".join(x for x in (env.get(k), "127.0.0.1,localhost") if x)
    return env


def make_certificates(folder: Path) -> tuple[Path, Path, Path]:
    """(trust.pem, server.pem, server.key) for 127.0.0.1 and localhost, valid for two days;
    trust.pem is the system CA bundle plus the throwaway CA that signed server.pem."""
    openssl = shutil.which("openssl")
    if not openssl:
        pytest.fail("the download tests need the openssl command line to make a test certificate")
    folder.mkdir(parents=True, exist_ok=True)
    ca_key, ca, key, csr, cert = (folder / n for n in ("ca.key", "ca.pem", "server.key", "server.csr", "server.pem"))
    ext = folder / "server.ext"
    ext.write_text("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n"
                   "extendedKeyUsage=serverAuth\nsubjectAltName=IP:127.0.0.1,DNS:localhost\n"
                   "subjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid\n", encoding="ascii")
    steps = [
        [openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(ca_key), "-out", str(ca),
         "-days", "2", "-subj", "/CN=opp test CA", "-addext", "basicConstraints=critical,CA:TRUE",
         "-addext", "keyUsage=critical,keyCertSign,cRLSign"],
        [openssl, "req", "-newkey", "rsa:2048", "-nodes", "-keyout", str(key), "-out", str(csr),
         "-subj", "/CN=127.0.0.1"],
        [openssl, "x509", "-req", "-in", str(csr), "-CA", str(ca), "-CAkey", str(ca_key), "-CAcreateserial",
         "-out", str(cert), "-days", "2", "-extfile", str(ext)],
    ]
    for argv in steps:
        r = subprocess.run(argv, capture_output=True, text=True, check=False, timeout=120)
        if r.returncode != 0:
            pytest.fail(f"openssl failed: {' '.join(argv[:3])}: {r.stderr}")
    return trust_file(ca, folder), cert, key


class Server:
    """https://127.0.0.1:<port>/ serving `root` (a folder) plus `routes` (path -> (status, headers,
    body)), which win over the folder. Use as a context manager."""

    def __init__(self, cert: Path, key: Path, root: Path | None = None, routes: dict | None = None):
        self.root, self.routes, self.requests = root, dict(routes or {}), []
        outer = self

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(outer.root or cert.parent), **kwargs)

            def log_message(self, *args):
                pass

            def do_GET(self):
                outer.requests.append(self.path)
                answer = outer.routes.get(self.path)
                if answer is None:
                    if outer.root is None:
                        self.send_error(404)
                        return
                    super().do_GET()
                    return
                status, headers, body = answer
                self.send_response(status)
                for k, v in headers.items():
                    if v is not None:          # None: leave the header out
                        self.send_header(k, v)
                if "Content-Length" not in headers:
                    self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(str(cert), str(key))
        self.httpd.socket = ctx.wrap_socket(self.httpd.socket, server_side=True)
        self.url = f"https://127.0.0.1:{self.httpd.server_address[1]}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> Server:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
