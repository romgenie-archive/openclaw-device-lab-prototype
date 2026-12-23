"""Offline integration tests. Run with tests.sh in an isolated loopback namespace."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import tempfile
import unittest

from . import keys, protocol as p
from .client import Client


PROFILE = {
    "os": "linux", "arch": "arm64", "form": "laptop", "cores": 8,
    "ram_mib": 8192, "free_mib": 2048, "accelerator": "none", "vram_mib": 0,
}
PLAN = {"backend": "cpu", "threads": 2, "enabled": False}


class IsolatedSSH(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if socket.if_nameindex() != [(1, "lo")] or os.geteuid() == 0:
            raise RuntimeError("Run in an unprivileged, loopback-only namespace")

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="ssh lab ")))
        self.keys = self.root / "keys"
        self.state = self.root / "state"
        self.inventory = self.root / "profile.json"
        self.inventory.write_bytes(p.encode(PROFILE))
        self.port = 24579
        keys.create(self.keys, self.port)
        self.client = Client(self.keys / "client", self.port)

    @contextmanager
    def target(self):
        cmd = [
            sys.executable, "-B", "-m", "transport.server",
            "--port", str(self.port), "--state", str(self.state),
            "--keys", str(self.keys / "server"), "--inventory", str(self.inventory),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as process:
            try:
                self.assertTrue(select.select([process.stdout], [], [], 10)[0])
                self.assertEqual(process.stdout.readline(), b"READY\n")
                yield
            finally:
                process.terminate()
                process.wait(timeout=4)

    def test_stage_reconnect_and_no_overwrite(self):
        with self.target():
            self.assertEqual(self.client.inventory(), PROFILE)
            self.assertEqual(self.client.status(), {"plan": None, "sha256": None})
            digest = self.client.stage(PLAN)
            self.assertEqual(digest, p.digest(PLAN))
        with self.assertRaises(ConnectionError):
            self.client.status()
        with self.target():
            receipt = {"plan": PLAN, "sha256": digest}
            self.assertEqual(self.client.status(), receipt)
            self.assertEqual(self.client.stage(PLAN), digest)
            with self.assertRaises(ValueError):
                self.client.stage(dict(PLAN, threads=4))
            self.assertEqual(self.client.status(), receipt)
            self.assertEqual((self.state / "plan.json").stat().st_mode & 0o777, 0o600)

    def test_server_rejects_other_command(self):
        with self.target():
            reply = subprocess.run([
                "/usr/bin/ssh", "-F", "/dev/null", "-T", "-oIdentityAgent=none",
                "-oIdentitiesOnly=yes", "-oBatchMode=yes", "-oStrictHostKeyChecking=yes",
                "-oUserKnownHostsFile=./known_hosts", "-oGlobalKnownHostsFile=/dev/null",
                "-i", "./identity", "-p", str(self.port), "device-lab@127.0.0.1",
                "unsupported-request",
            ], capture_output=True, input=b"", cwd=self.keys / "client", timeout=6)
            self.assertEqual(reply.returncode, 1)
            self.assertIn(b"request refused", reply.stderr)
            self.assertFalse((self.state / "plan.json").exists())

    def test_reject_wrong_pin_and_wrong_client(self):
        other = self.root / "other"
        keys.create(other, self.port)
        with self.target():
            foreign = Client(other / "client", self.port)
            with self.assertRaises(ConnectionError):
                foreign.inventory()
            (other / "client" / "known_hosts").write_bytes(
                (self.keys / "client" / "known_hosts").read_bytes())
            with self.assertRaises(ConnectionError):
                foreign.inventory()
            self.assertEqual(self.client.inventory(), PROFILE)

    def test_reject_invalid_plan_and_detect_corruption(self):
        with self.target():
            for body in (b'{"cmd":"invalid"}', b'{"a":1,"a":2}', b'{}', b" " * (p.MAX_BYTES+1)):
                with self.assertRaises(ValueError):
                    self.client._request(p.STAGE, body)
            self.assertIsNone(self.client.status()["plan"])
            self.client.stage(PLAN)
            (self.state / "plan.json").write_text(json.dumps({"plan": PLAN, "sha256": "0"*64}))
            with self.assertRaises(ValueError):
                self.client.status()

    def test_extra_identifying_fields_refused(self):
        with self.assertRaises(ValueError):
            p.inventory(dict(PROFILE, serial="example"))


if __name__ == "__main__":
    unittest.main()
