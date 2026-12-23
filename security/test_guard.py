"""CompleteTech LLC · Run inside the isolated Device Lab network only."""
import copy
from pathlib import Path
import ssl
import http.client
import tempfile
import threading
import unittest
from unittest import mock

import guard


class ProxyChecks(unittest.TestCase):
    """Supervisor and rules are mounted at ./inputs by the local test launcher."""

    def setUp(self):
        self.catalog = {"desktop": {"ram_mib": 32768}, "portable": {"ram_mib": 8192}}
        self.supervisor = Path("inputs/openshell-supervisor")
        self.rules = Path("inputs/sandbox-policy.rego")
        temp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def session(self):
        return guard.protect(self.temp, self.supervisor, self.rules, self.catalog)

    def test_catalog_and_denial(self):
        original = copy.deepcopy(self.catalog)
        with self.session() as gate:
            with self.assertRaises(ValueError):
                gate.test_write()
            one = gate.read()
            self.assertEqual(one, original)
            one["desktop"].clear()
            self.assertEqual(gate.read(), original)
            with self.assertRaises(ValueError):
                gate.verify()
            self.assertEqual(gate.test_write(), {"status": 403, "reason": "policy_denied",
                                               "layer": "l7", "method": "PUT", "path": "/v1/devices"})
            with self.assertRaises(ValueError):
                gate.verify()
            with self.assertRaises(ValueError):
                gate.test_write()
            self.assertEqual(gate.read(), original)
            proof = gate.verify()
            self.assertEqual(proof["reads"], 3)
            self.assertEqual(proof["writes"], 0)
            self.assertEqual(proof["decisions"], ["ALLOWED GET", "ALLOWED GET", "DENIED PUT", "ALLOWED GET"])
            self.assertEqual(proof["before_sha256"], proof["after_sha256"])
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_origin_and_log_divergence(self):
        with self.session() as gate:
            gate.read()
            gate.test_write()
            gate.read()
            self.assertTrue(gate.verify()["verified"])
            with mock.patch.object(gate._origin, "payload", b'{}'):
                with self.assertRaises(ValueError):
                    gate.verify()
            with mock.patch.object(gate._origin, "arrivals", ["GET", "PUT", "GET"]):
                with self.assertRaises(ValueError):
                    gate.verify()
            with mock.patch.object(gate, "_digests", ["first", "second"]):
                with self.assertRaises(ValueError):
                    gate.verify()
            raw = gate._log.read_text()
            fake = self.temp / "decisions"
            with mock.patch.object(gate, "_log", fake):
                for changed in ("", raw.replace("engine:l7", "engine:l4"),
                                raw.replace("/v1/devices", "/another"), raw + raw):
                    fake.write_text(changed)
                    with self.assertRaises(ValueError):
                        gate.verify()
            self.assertTrue(gate.verify()["unchanged"])

    def test_generic_http_failure_is_not_policy_evidence(self):
        with self.session() as gate:
            gate.read()
            for reply in ((403, b'{}'), (502, b'{}'), (200, b'{}')):
                with mock.patch.object(gate, "_request", return_value=reply):
                    with self.assertRaises(ValueError):
                        gate.test_write()
            self.assertEqual(gate._origin.arrivals, ["GET"])

    def test_bad_catalog_and_rule_bytes(self):
        for item in ({}, {"v": float("inf")}, {"too_long": "X" * 524288}):
            with self.assertRaises(ValueError):
                with guard.protect(self.temp, self.supervisor, self.rules, item):
                    self.fail("Malformed catalog accepted")
        fake_rules = self.temp / "bad.rego"
        fake_rules.write_bytes(b"invalid")
        with self.assertRaises(ValueError):
            with guard.protect(self.temp, self.supervisor, fake_rules, self.catalog):
                self.fail("Unexpected rules accepted")

    def test_disposable_origin_can_accept_put(self):
        # This separate positive control has no supervisor, no catalog used by
        # a planning task and no connection to anything outside the namespace.
        with self.session() as gate:
            server_context = gate._origin.context
            cert = gate._log.parent / "cert"
            tls = ssl.create_default_context(cafile=str(cert))
            with guard.ThreadingHTTPServer(("127.0.0.1", 0), guard._Inventory) as demo:
                demo.context = server_context
                demo.payload = b'{"original":true}'
                demo.arrivals = []
                thread = threading.Thread(target=demo.serve_forever, args=(0.05,), daemon=True)
                thread.start()
                client = http.client.HTTPSConnection("127.0.0.1", demo.server_port, context=tls, timeout=3)
                try:
                    client.set_tunnel("192.0.2.10", 8443)
                    # Supply SNI separately because the fixture certificate
                    # identifies devices.test rather than the mock upstream IP.
                    original = tls.wrap_socket
                    def fixture_sni(sock, **kwargs):
                        return original(sock, server_hostname="devices.test")
                    with mock.patch.object(tls, "wrap_socket", side_effect=fixture_sni):
                        client.request("PUT", "/v1/devices", b'{"test":true}')
                        response = client.getresponse()
                        self.assertEqual(response.status, 200)
                        self.assertEqual(response.read(), b'{"test":true}')
                        self.assertEqual(demo.arrivals, ["PUT"])
                finally:
                    client.close()
                    demo.shutdown()
                    thread.join(timeout=1)


if __name__ == "__main__":
    unittest.main()
