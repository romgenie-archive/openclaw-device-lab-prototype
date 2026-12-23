"""Offline controller regressions. The Gateway, policy proxy and SSH client are doubles."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from controller.operations import Operations
from controller.profile import EFFORT, MODEL, REPLAY_MODEL, ROLE, TOOLS, config
from controller.workflow import Broker, decision, from_utf8, verify_history
from transport.protocol import digest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class NativeHistory(unittest.TestCase):
    def setUp(self):
        self.ops = SimpleNamespace(calls=[], complete=True)
        self.events = [{"role": "user", "content": [{"type": "text", "text": "Test"}]}]
        for i, name in enumerate(TOOLS):
            args, result = {}, {"index": i}
            self.ops.calls.append({"name": name, "args": args, "result": result})
            self.events.extend(
                [
                    {
                        "role": "assistant",
                        "content": [
                            {"type": "toolCall", "id": str(i), "name": name, "arguments": args.copy()}
                        ],
                    },
                    {
                        "role": "toolResult",
                        "toolCallId": str(i),
                        "toolName": name,
                        "isError": False,
                        "content": [{"type": "text", "text": json.dumps(result)}],
                    },
                ]
            )
        self.events.append({"role": "assistant", "content": [{"type": "text", "text": "Done"}]})

    def test_checked_history_and_answer(self):
        verify_history(self.events, self.ops, "Done")
        with self.assertRaises(ValueError):
            verify_history(self.events, self.ops, "Different")

    def test_failed_or_altered_result(self):
        for change in (
            {"isError": True},
            {"toolName": TOOLS[1]},
            {"toolCallId": "unknown"},
            {"content": [{"type": "text", "text": '{"index":4}'}]},
            {"content": [{"type": "text", "text": '{"index":4,"index":0}'}]},
        ):
            events = copy.deepcopy(self.events)
            events[2].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify_history(events, self.ops, "Done")

    def test_duplicate_call_id(self):
        self.events[3]["content"][0]["id"] = self.events[4]["toolCallId"] = "0"
        with self.assertRaises(ValueError):
            verify_history(self.events, self.ops, "Done")

    def test_results_must_follow_calls_and_precede_answer(self):
        for i, j in ((1, 2), (2, 3), (-2, -1)):
            events = self.events.copy()
            events[i], events[j] = events[j], events[i]
            with self.subTest(swapped=(i, j)), self.assertRaises(ValueError):
                verify_history(events, self.ops, "Done")

    def test_dropped_result_and_modified_argument(self):
        with self.assertRaises(ValueError):
            verify_history(self.events[:2] + self.events[3:], self.ops, "Done")
        self.events[1]["content"][0]["arguments"]["host"] = "unexpected"
        with self.assertRaises(ValueError):
            verify_history(self.events, self.ops, "Done")


class BrokerTests(unittest.TestCase):
    def test_tool_and_session_scope(self):
        settings = config()
        self.assertEqual(settings["agents"]["defaults"]["model"]["primary"], "lab-astra/" + MODEL)
        self.assertEqual(
            config(True)["agents"]["defaults"]["model"]["primary"], "lab-replay/" + REPLAY_MODEL
        )
        self.assertEqual(
            settings["tools"]["allow"],
            [
                "device_inventory",
                "inventory_guard",
                "build_device_setup",
                "stage_device_setup",
                "verify_reconnect",
            ],
        )
        self.assertEqual(settings["agents"]["entries"][ROLE]["newSessionPermissionMode"], "read-only")
        self.assertEqual(settings["agents"]["defaults"]["model"]["fallbacks"], [])
        self.assertEqual(settings["gateway"]["bind"], "loopback")
        with self.assertRaises(ValueError):
            decision({"name": "exec", "args": {}})
        with self.assertRaises(ValueError):
            from_utf8(b'{"args":{"host":1,"host":2}}')

    def test_admission_and_pending_request(self):
        ops = Mock(calls=[], complete=False)
        broker = Broker(None, ops, "replay", "Test")
        request = {
            "model": REPLAY_MODEL,
            "reasoning_effort": EFFORT,
            "tools": [{"type": "function", "function": {"name": n}} for n in TOOLS],
            "messages": [{"role": "user", "content": "Test"}],
        }
        for override in (
            {"model": "fallback"},
            {"reasoning_effort": "low"},
            {"tools": request["tools"][:-1]},
            {"messages": []},
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                broker.respond("/v1/chat/completions", request | override)
        payload = {"name": "device_inventory", "args": {}}
        with self.assertRaises(ValueError):
            broker.respond("/tool", payload)
        broker.respond("/v1/chat/completions", request)
        with self.assertRaises(ValueError):
            broker.respond("/tool", payload | {"args": {"extra": True}})
        with self.assertRaises(ValueError):
            broker.respond("/tool", payload | {"name": "inventory_guard"})
        ops.call.assert_not_called()
        broker.respond("/tool", payload)
        with self.assertRaises(ValueError):
            broker.respond("/tool", payload)
        ops.call.assert_called_once_with("device_inventory", {})


class PlanningTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)
        self.recipe = json.loads((EXAMPLES / "recipe.json").read_bytes())
        self.profile = json.loads((EXAMPLES / "target.json").read_bytes())
        self.oc, self.target, guard = Mock(path=self.out), Mock(), Mock()
        self.oc.cli.return_value = json.dumps(
            {"valid": True, "warnings": [], "path": "/profile/candidate.json"}
        )
        self.client = self.target.client
        self.client.inventory.side_effect = lambda: self.profile.copy()
        self.client.status.return_value = {"plan": None, "sha256": None}
        self.client.stage.side_effect = digest
        catalog = {"ssh-target": self.profile}
        guard.read.side_effect = lambda: copy.deepcopy(catalog)
        guard.verify.return_value = {"verified": True, "writes": 0}
        guard.test_write.return_value = {"status": 403}
        self.ops = Operations(self.oc, self.target, guard, catalog, self.out)

    def compile(self):
        self.ops.call("device_inventory", {})
        self.ops.call("inventory_guard", {})
        result = self.ops.call("build_device_setup", self.recipe)
        return {"build_sha256": result["build_sha256"]}

    def test_stage_and_reconnect_once(self):
        receipt = self.ops.call("stage_device_setup", self.compile())
        plan = json.loads((self.out / "ssh-target/plan.json").read_bytes())
        self.assertEqual(plan["backend"], "cpu")
        self.assertEqual(receipt["sha256"], digest(plan))
        self.assertFalse(receipt["installed"])
        self.target.reconnect.return_value = {"plan": plan, "sha256": digest(plan)}
        self.ops.call("verify_reconnect", {})
        self.assertTrue(self.ops.complete)
        with self.assertRaises(ValueError):
            self.ops.call("verify_reconnect", {})
        self.client.stage.assert_called_once_with(plan)
        self.target.reconnect.assert_called_once_with()

    def test_low_memory_target_cannot_stage(self):
        self.profile["free_mib"] = 1024
        args = self.compile()
        self.assertTrue(self.ops.complete)
        self.assertEqual(self.ops.plan["decision"], "defer")
        self.assertFalse((self.out / "ssh-target/openclaw.json").exists())
        self.oc.cli.assert_not_called()
        with self.assertRaises(ValueError):
            self.ops.call("stage_device_setup", args)
        self.client.stage.assert_not_called()

    def test_wrong_configuration_proof(self):
        self.oc.cli.return_value = json.dumps({"valid": True, "warnings": [], "path": "/other.json"})
        with self.assertRaises(ValueError):
            self.compile()
        self.assertFalse((self.out / "ssh-target").exists())
        self.client.stage.assert_not_called()

    def test_wrong_build_or_changed_plan(self):
        args = self.compile()
        with self.assertRaises(ValueError):
            self.ops.call("stage_device_setup", {"build_sha256": "0" * 64})
        self.ops.plan["threads"] += 1
        with self.assertRaises(ValueError):
            self.ops.call("stage_device_setup", args)
        self.client.stage.assert_not_called()

    def test_target_drift_before_staging(self):
        args = self.compile()
        self.client.inventory.side_effect = lambda: self.profile | {"free_mib": 1024}
        with self.assertRaises(ValueError):
            self.ops.call("stage_device_setup", args)
        self.client.stage.assert_not_called()

    def test_receipt_drift_on_reconnect(self):
        self.ops.call("stage_device_setup", self.compile())
        self.target.reconnect.return_value = {"plan": self.ops.plan, "sha256": "0" * 64}
        with self.assertRaises(ValueError):
            self.ops.call("verify_reconnect", {})
        self.assertFalse(self.ops.complete)
        self.client.stage.assert_called_once()

    def test_remote_validation_must_match_local_config(self):
        self.ops.remote = True
        receipt = self.ops.call("stage_device_setup", self.compile())
        self.target.reconnect.return_value = {"plan": self.ops.plan, "sha256": receipt["sha256"]}
        proof = {
            "valid": True,
            "config_sha256": "0" * 64,
            "node": "v24.24.0",
            "python": "3.13.18",
            "openclaw": "OpenClaw 2026.12.17 (db01929)",
        }
        (self.out / "validate.response").write_text(json.dumps(proof))
        with self.assertRaises(ValueError):
            self.ops.call("verify_reconnect", {})
        self.assertFalse(self.ops.complete)
        self.client.stage.assert_called_once()
