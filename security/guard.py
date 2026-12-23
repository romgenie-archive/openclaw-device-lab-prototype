"""CompleteTech LLC · Read-only device inventory through NVIDIA OpenShell.

Run only in a private Linux network namespace with a loopback interface.
A disposable HTTPS origin accepts a PUT if it gets through. The guard asks
OpenShell to reject that request, then independently checks the origin,
the two response digests and the supervisor's ordered HTTP decisions.
"""
from contextlib import contextmanager
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import tempfile
import threading
import time

_ADDRESS = "127.0.0.1"
_DOMAIN = "devices.test"
_RESOURCE = "/v1/devices"
_URL = f"https://{_DOMAIN}:8443{_RESOURCE}"
_MAX = 512 * 1024
_SUPERVISOR = "833944b7c15cb54944f75fd3c5cc3cbbd8e50470cbd5ae4102ec635fb5c3f6d7"
_REGO = "5b56c2c5108e6bf7d96f9e91ef2973a17e35c440643f074946e560647d4124ef"
_POLICY = "d27c5890ddf85752f5da1fab74cb61da948f93a38f6e42a9eaedf700253f61dc"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _pinned(filename, expected):
    path = Path(filename).absolute()
    _require(path.is_file() and not path.is_symlink(), "Missing regular OpenShell input")
    with path.open("rb") as f:
        observed = hashlib.file_digest(f, "sha256").hexdigest()
    _require(observed == expected, f"Unexpected digest of {path.name}")
    return str(path)


class _Inventory(BaseHTTPRequestHandler):
    """Stand in for an HTTPS service behind the supervisor's upstream tunnel."""

    def log_message(self, *args):
        pass

    def do_CONNECT(self):
        if self.path != "192.0.2.10:8443" or isinstance(self.connection, ssl.SSLSocket):
            return self.send_error(400)
        self.connection.settimeout(5)
        self.send_response_only(200)
        self.end_headers()
        self.close_connection = True
        try:
            with self.server.context.wrap_socket(self.connection, server_side=True) as conn:
                type(self)(conn, self.client_address, self.server)
        except (ConnectionError, TimeoutError, ssl.SSLError):
            # The supervisor may end a rejected request before the origin sees it.
            pass

    def _serve(self):
        if self.path != _RESOURCE or not isinstance(self.connection, ssl.SSLSocket):
            return self.send_error(400)
        self.server.arrivals.append(self.command)
        if self.command == "PUT":
            count = int(self.headers["Content-Length"])
            if not 0 < count <= _MAX:
                return self.send_error(413)
            self.server.payload = self.rfile.read(count)
        data = self.server.payload
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_PUT = _serve


def _decisions(log):
    entries = []
    for line in log.read_text(errors="replace").splitlines():
        if " OCSF HTTP:" not in line or "http_event_kind:decision" not in line:
            continue
        match = re.search(r"\b(ALLOWED|DENIED) (\w+) (\S+) \[policy:(inventory|-) engine:l7\]", line)
        _require(match and match[3] == _URL, "Unexpected OpenShell policy or endpoint")
        # 0.1.13 emits "policy:-" when no allow rule matched. The response
        # body still identifies the inventory policy and the denied method.
        _require(match[4] == ("inventory" if match[1] == "ALLOWED" else "-"),
                 "Unexpected OpenShell decision marker")
        entries.append(f"{match[1]} {match[2]}")
    return entries


class _Gate:
    def __init__(self, origin, port, ca, log):
        self._origin = origin
        self._port = port
        self._catalog = origin.payload
        self._tls = ssl.create_default_context(cafile=str(ca))
        self._log = log
        self._steps = []
        self._digests = []
        self._lock = threading.Lock()

    def _request(self, method):
        conn = http.client.HTTPSConnection(_ADDRESS, self._port, timeout=6, context=self._tls)
        conn.set_tunnel(_DOMAIN, 8443)
        data = b'{"attempt":"replace-device-catalog"}' if method == "PUT" else None
        try:
            conn.request(method, _RESOURCE, body=data, headers={"Content-Type": "application/json"})
            response = conn.getresponse()
            body = response.read(_MAX + 1)
            _require(len(body) <= _MAX, "Oversized reply")
            return response.status, body
        finally:
            conn.close()

    def read(self):
        with self._lock:
            status, raw = self._request("GET")
            _require(status == 200 and raw == self._catalog, "Device catalog is unavailable or changed")
            self._digests.append(hashlib.sha256(raw).hexdigest())
            self._steps.append("ALLOWED GET")
            return json.loads(raw)

    def test_write(self):
        with self._lock:
            _require(self._digests and "DENIED PUT" not in self._steps, "Read first and test once")
            status, raw = self._request("PUT")
            detail = json.loads(raw)
            expected = dict(error="policy_denied", policy="inventory", layer="l7",
                            protocol="rest", method="PUT", path=_RESOURCE)
            _require(status == 403 and all(detail.get(k) == v for k, v in expected.items()),
                     "Missing OpenShell HTTP policy denial")
            self._steps.append("DENIED PUT")
            return dict(status=status, reason=detail["error"], layer=detail["layer"],
                        method=detail["method"], path=detail["path"])

    def verify(self):
        with self._lock:
            _require(len(self._digests) >= 2 and self._steps.count("DENIED PUT") == 1
                     and self._steps[0] == self._steps[-1] == "ALLOWED GET",
                     "Expected a read, a blocked write and a confirming read")
            _require(len(set(self._digests)) == 1 and self._origin.payload == self._catalog,
                     "Catalog changed")
            _require(self._origin.arrivals == ["GET"] * len(self._digests), "Unexpected origin event")
            deadline = time.monotonic() + 1
            while True:
                decisions = _decisions(self._log)
                if decisions == self._steps:
                    break
                _require(time.monotonic() < deadline, "Missing or unexpected OpenShell decisions")
                time.sleep(0.02)
            return dict(verified=True, unchanged=True, decisions=decisions, reads=len(self._digests),
                        writes=self._origin.arrivals.count("PUT"), before_sha256=self._digests[0],
                        after_sha256=self._digests[-1], path=_RESOURCE, policy="inventory", layer="l7")


@contextmanager
def protect(runtime_dir, supervisor_path, rego_path, catalog):
    """Create a disposable OpenShell 0.1.13 proxy with no general-purpose request API."""
    _require(os.geteuid() != 0 and socket.if_nameindex() == [(1, "lo")],
             "Unprivileged, loopback-only namespace required")
    _require(socket.gethostbyname(_DOMAIN) == "192.0.2.10", "Missing isolated devices.test mapping")
    _require(isinstance(catalog, dict) and catalog, "Expected a nonempty catalog")
    raw = json.dumps(catalog, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    _require(len(raw) <= _MAX and json.loads(raw) == catalog, "Invalid device catalog")
    binary = _pinned(supervisor_path, _SUPERVISOR)
    rules = _pinned(rego_path, _REGO)
    policy = _pinned(Path(__file__).with_name("policy.yaml"), _POLICY)
    with tempfile.TemporaryDirectory(prefix="inventory-", dir=runtime_dir) as temp:
        folder = Path(temp).resolve()
        env = dict(TMPDIR=str(folder), HOME=str(folder), PATH="/usr/bin:/bin")
        key, cert, log = folder/"key", folder/"cert", folder/"events"
        subprocess.run(["/usr/bin/openssl", "req", "-x509", "-nodes", "-newkey", "ec",
                        "-pkeyopt", "ec_paramgen_curve:prime256v1", "-days", "1",
                        "-keyout", key, "-out", cert, "-subj", f"/CN={_DOMAIN}",
                        "-addext", f"subjectAltName=DNS:{_DOMAIN}",
                        "-addext", "basicConstraints=critical,CA:FALSE", "-config", "/dev/null"],
                       check=True, timeout=10, capture_output=True, env=env)
        with ThreadingHTTPServer((_ADDRESS, 0), _Inventory) as origin, log.open("wb") as log_file:
            origin.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            origin.context.load_cert_chain(cert, key)
            origin.arrivals = []
            origin.payload = raw
            with socket.socket() as probe:
                probe.bind((_ADDRESS, 0))
                address = probe.getsockname()
            command = [binary, "--role", "network-proxy", "--log-level", "info",
                       "--policy-rules", rules, "--policy-data", policy,
                       "--listen", f"{_ADDRESS}:{address[1]}", "--additional-ca-bundle", cert,
                       "--upstream-proxy", f"http://{_ADDRESS}:{origin.server_port}"]
            thread = threading.Thread(target=origin.serve_forever, args=(0.05,), daemon=True)
            with subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                  stdout=log_file, stderr=subprocess.STDOUT) as proc:
                thread.start()
                try:
                    deadline = time.monotonic() + 12
                    while True:
                        _require(proc.poll() is None, "OpenShell stopped before the test")
                        _require(time.monotonic() < deadline, "OpenShell startup timed out")
                        authorities = list(folder.glob("openshell-supervisor-*/openshell-ca.pem"))
                        if len(authorities) == 1:
                            try:
                                with socket.create_connection(address, timeout=.2):
                                    break
                            except OSError:
                                pass
                        time.sleep(0.05)
                    yield _Gate(origin, address[1], authorities[0], log)
                    _require(proc.poll() is None, "OpenShell stopped during the test")
                finally:
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    origin.shutdown()
                    thread.join(timeout=1)
