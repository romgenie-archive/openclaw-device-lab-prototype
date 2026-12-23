"""Test the optional operator bridge without any networking."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from controller.operator import approve, inspect
from planner import build
from scripts.lab import allocate
from transport.protocol import decode, digest, encode


class NumberedMessages(unittest.TestCase):
    def test_fresh_and_interrupted_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            lab = Path(folder)
            registered = allocate(lab, "bridge")
            self.assertEqual(registered.name, "OC-001")
            (registered / "operator.txt").write_text("original request")
            self.assertEqual(allocate(lab, "replay").name, "OC-002")
            self.assertEqual(allocate(lab, "check").name, "check-001")
            self.assertEqual(allocate(lab, "bridge").name, "OC-003")
            self.assertEqual((registered / "operator.txt").read_text(), "original request")
            self.assertEqual(registered.stat().st_mode & 0o077, 0)

    def test_output_must_be_private(self):
        with tempfile.TemporaryDirectory() as folder:
            unsafe = Path(folder) / "output"
            unsafe.mkdir()
            unsafe.chmod(0o755)
            with self.assertRaises(ValueError):
                allocate(Path(folder), "bridge")


class OperatorTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.run_dir = Path(scratch.name)
        examples = Path(__file__).resolve().parents[1] / "examples"
        self.recipe = decode((examples / "recipe.json").read_bytes())
        self.profile = decode((examples / "target.json").read_bytes())
        self.bundle = build(self.profile, self.recipe)
        fingerprint = hashlib.sha256(encode(self.bundle["config"])).hexdigest()
        self.request = dict(config_sha256=fingerprint, receipt=digest(self.bundle["plan"]))
        (self.run_dir / "recipe.json").write_bytes(encode(self.recipe))
        (self.run_dir / "validate.request").write_bytes(encode(self.request))
        self.reply = dict(config_sha256=fingerprint, valid=True)

    @patch("controller.operator.subprocess.run")
    def test_invalid_host(self, run):
        for alias in ["-oX", "host/shell", "bad alias", "a\nsecond", ""]:
            with self.assertRaises(ValueError):
                inspect(alias)
        run.assert_not_called()

    @patch("controller.operator.subprocess.run")
    def test_rebuild_and_verify(self, run):
        def check(command, **kwargs):
            self.assertEqual(command[2], "fixed-target")
            self.assertEqual(decode(command[3].read_bytes()), self.bundle["config"])
            return SimpleNamespace(stdout=encode(self.reply))

        run.side_effect = check
        self.assertEqual(approve(self.run_dir, self.profile, "fixed-target"), self.reply)
        self.assertEqual(run.call_count, 1)
        self.assertFalse(run.call_args.args[0][3].exists())

    @patch("controller.operator.subprocess.run")
    def test_changed_inputs_never_contact_host(self, run):
        for change in [dict(config_sha256="0" * 64), dict(receipt="0" * 64), dict(alias="elsewhere")]:
            (self.run_dir / "validate.request").write_bytes(encode(self.request | change))
            with self.assertRaises(ValueError):
                approve(self.run_dir, self.profile, "fixed-target")
        (self.run_dir / "validate.request").write_bytes(encode(self.request))
        for memory in [1, self.profile["free_mib"] - 1]:
            with self.assertRaises(ValueError):
                approve(self.run_dir, self.profile | dict(free_mib=memory), "fixed-target")
        run.assert_not_called()

    @patch("controller.operator.subprocess.run")
    def test_symlink_and_mismatched_response(self, run):
        run.return_value.stdout = encode(dict(self.reply, config_sha256="e" * 64))
        with self.assertRaises(ValueError):
            approve(self.run_dir, self.profile, "fixed-target")
        path = self.run_dir / "recipe.json"
        path.rename(self.run_dir / "other")
        path.symlink_to("other")
        with self.assertRaises(OSError):
            approve(self.run_dir, self.profile, "fixed-target")
        self.assertEqual(run.call_count, 1)
