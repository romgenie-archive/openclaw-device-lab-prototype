"""Offline evidence fixtures. No SSH, Gateway or inference is invoked."""

import io
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock

from controller.operations import Operations, fingerprint
from controller.profile import EFFORT, MODEL, ROLE, TOOLS
from controller.workflow import REPLAY
from transport.protocol import digest, encode

BASE = Path(__file__).resolve().parents[1]
SCRIPT = BASE / "scripts/verify-run.py"
VERIFY = runpy.run_path(str(SCRIPT))


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "evidence.json"

    def fixture(self, *, defer=False, bridge=False, remote=False):
        catalog = json.loads((BASE / "examples/devices.json").read_bytes())
        target = json.loads((BASE / "examples/target.json").read_bytes())
        if defer:
            target["free_mib"] = 30
        catalog["ssh-target"] = target
        recipe = json.loads((BASE / "examples/recipe.json").read_bytes())
        (self.root / "target.json").write_bytes(encode(target))
        (self.root / "operator.txt").write_text(REPLAY)
        why = dict(
            verified=True,
            unchanged=True,
            layer="l7",
            path="/v1/devices",
            decisions=["ALLOWED GET", "DENIED PUT", "ALLOWED GET"],
            reads=2,
            writes=0,
            policy="inventory",
            before_sha256=fingerprint(catalog),
            after_sha256=fingerprint(catalog),
        )
        guard, ssh, gateway = Mock(), Mock(), Mock()
        guard.read.return_value = catalog
        guard.verify.return_value = why
        guard.test_write.return_value = dict(
            status=403, path=why["path"], layer="l7", method="PUT", reason="policy_denied"
        )
        ssh.client.inventory.return_value = target
        ssh.client.status.return_value = dict(plan=None, sha256=None)
        ssh.client.stage.side_effect = digest
        gateway.path = self.root
        gateway.cli.return_value = '{"valid":true,"warnings":[],"path":"/profile/candidate.json"}'
        ops = Operations(gateway, ssh, guard, catalog, self.root)
        with redirect_stdout(io.StringIO()):
            ops.call("device_inventory", {})
            ops.call("inventory_guard", {})
            ops.call("build_device_setup", recipe)
            if not defer:
                ops.call("stage_device_setup", dict(build_sha256=ops.bundle_hash))
                ssh.reconnect.return_value = dict(plan=ops.plan, sha256=ops.receipt)
                last = ops.call("verify_reconnect", {})
                if remote:
                    config = json.loads((self.root / "ssh-target/openclaw.json").read_bytes())
                    last["ssh_validation"] = dict(
                        valid=True,
                        config_sha256=fingerprint(config),
                        node="v24.24.0",
                        openclaw="OpenClaw 2026.12.17 (db01929)",
                        python="3.13.18",
                    )
        reply = "Sample model reply" if bridge else VERIFY["REPLAY_REPLY"]
        self.data = dict(
            format=1,
            mode="bridge" if bridge else "replay",
            gateway="2026.12.17",
            role=ROLE,
            provider="private-file-adapter" if bridge else "scripted",
            openshell=why,
            model_requested=MODEL if bridge else None,
            effort_requested=EFFORT if bridge else None,
            calls=ops.calls,
            receipt=ops.receipt,
            gateway_history_verified=True,
            input_sha256=fingerprint(REPLAY),
            response=reply,
        )
        if bridge:
            for i in range(len(ops.calls) + 1):
                args = dict(
                    operator=REPLAY,
                    model=MODEL,
                    effort=EFFORT,
                    progress=ops.calls[:i],
                    tools=[dict(name=n) for n in TOOLS],
                )
                result = (
                    {k: ops.calls[i][k] for k in ("name", "args")}
                    if i < len(ops.calls)
                    else dict(reply=reply)
                )
                (self.root / f"request-{i + 1:02}.json").write_bytes(encode(args))
                (self.root / f"response-{i + 1:02}.json").write_bytes(encode(result))
        self.file.write_bytes(encode(self.data))

    def verify(self, expected=None):
        with VERIFY["folder"](self.root) as fd:
            return VERIFY["check_run"](fd, expected)

    def test_replay_and_untrusted_digest(self):
        self.fixture()
        self.assertEqual(self.verify(fingerprint(self.data))["calls"], 5)
        with self.assertRaises(ValueError):
            self.verify("f" * 64)
        for path, value in [
            (("mode",), "bridge"),
            (("openshell", "writes"), False),
            (("calls", 1, "result", "denial", "status"), 200),
            (("calls", 3, "args", "build_sha256"), "e" * 64),
            (("calls", 4, "result", "restored"), False),
        ]:
            with self.subTest(path=path):
                record = json.loads(encode(self.data))
                entry = record
                for field in path[:-1]:
                    entry = entry[field]
                entry[path[-1]] = value
                self.file.write_bytes(encode(record))
                with self.assertRaises(ValueError):
                    self.verify()

    def test_deferred_device_rejects_stale_config(self):
        self.fixture(defer=True)
        self.assertIsNone(self.verify()["receipt"])
        (self.root / "ssh-target/openclaw.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.verify()

    def test_remote_attestation_is_bound(self):
        self.fixture(remote=True)
        self.verify()
        self.data["calls"][-1]["result"]["ssh_validation"]["config_sha256"] = "0" * 64
        self.file.write_bytes(encode(self.data))
        with self.assertRaises(ValueError):
            self.verify()

    def test_bridge_call_log(self):
        self.fixture(bridge=True)
        self.assertEqual(self.verify()["mode"], "bridge")
        (self.root / "response-01.json").write_text('{"reply":"done"}')
        with self.assertRaises(ValueError):
            self.verify()

    def render(self, destination, sha):
        return subprocess.run(
            [
                sys.executable,
                "-IB",
                BASE / "scripts/report.py",
                self.root,
                "--out",
                destination,
                "--sha256",
                sha,
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )

    def test_public_projection_is_deterministic_and_excludes_private_values(self):
        self.fixture(bridge=True, remote=True)
        expected = fingerprint(self.data)
        first, second = self.root / "one.html", self.root / "two.html"
        for destination in (first, second):
            self.assertEqual(self.render(destination, expected).returncode, 0)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        body = first.read_text()
        self.assertIn("PUT 403", body)
        self.assertIn("Model bridge", body)
        self.assertIn("temporary profile", body)
        for private in (REPLAY, self.data["response"], self.data["receipt"], str(self.root)):
            self.assertNotIn(private, body)

    def test_no_report_on_mismatch_and_no_ssh_on_deferral(self):
        self.fixture(defer=True)
        destination = self.root / "low.html"
        self.assertNotEqual(self.render(destination, "f" * 64).returncode, 0)
        self.assertFalse(destination.exists())
        self.assertEqual(self.render(destination, fingerprint(self.data)).returncode, 0)
        self.assertIn("skipped staging", destination.read_text())

    def test_no_unsafe_files_or_privacy_leak(self):
        self.fixture()
        (self.root / "recipe.json").write_text('{"private":true,"private":false}')
        with self.assertRaises(ValueError):
            self.verify()
        self.file.unlink()
        self.file.symlink_to(self.root / "operator.txt")
        result = subprocess.run(
            [sys.executable, "-IB", SCRIPT, self.root], capture_output=True, text=True, timeout=8
        )
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.stdout)
        self.assertNotIn(str(self.root), result.stderr)
        self.assertNotIn(REPLAY, result.stderr)


if __name__ == "__main__":
    unittest.main()
