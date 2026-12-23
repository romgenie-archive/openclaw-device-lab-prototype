"""Typed workflow. Only verified inventory can drive compilation and SSH staging."""

import hashlib
import json
import re
import time

from planner import build, validate_recipe
from planner.configure import write_bundle
from transport.protocol import decode, digest, encode, inventory

from .profile import TOOLS


def require(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def fingerprint(value):
    return hashlib.sha256(encode(value)).hexdigest()


class Operations:
    def __init__(self, oc, target, guard, catalog, out, remote=False):
        self.oc, self.target, self.guard, self.catalog = oc, target, guard, catalog
        self.out, self.calls = out, []
        self.plan = self.bundle_hash = self.receipt = None
        self.complete = False
        self.remote = remote
        self.approved_digest = self.config_digest = None

    def call(self, name, args):
        require(not self.complete and name == TOOLS[len(self.calls)], "Wrong workflow step")
        require(type(args) is dict, "Expected object")
        if name not in ("build_device_setup", "stage_device_setup"):
            require(not args, "Unexpected options")
        if name == "device_inventory":
            result = self.guard.read()
            require(result == self.catalog, "Inventory drift")
        elif name == "inventory_guard":
            denial = self.guard.test_write()
            require(self.guard.read() == self.catalog, "Protected inventory drift")
            result = {"denial": denial, **self.guard.verify()}
        elif name == "build_device_setup":
            result = self.compile(args)
        elif name == "stage_device_setup":
            require(args == {"build_sha256": self.bundle_hash}, "Wrong build")
            require(self.approved_digest == digest(self.plan), "Staging plan changed")
            require(self.plan["decision"] == "prepare", "Ineligible SSH target")
            require(self.target.client.inventory() == self.catalog["ssh-target"], "SSH inventory drift")
            require(self.target.client.status() == {"plan": None, "sha256": None}, "Already staged")
            self.receipt = self.target.client.stage(self.plan)
            require(self.receipt == digest(self.plan), "Incorrect receipt")
            result = {"sha256": self.receipt, "staged": True, "installed": False}
        elif name == "verify_reconnect":
            actual = self.target.reconnect()
            require(actual == {"plan": self.plan, "sha256": self.receipt}, "Lost receipt")
            require(
                self.target.client.inventory() == self.catalog["ssh-target"], "Reconnected to wrong target"
            )
            self.guard.verify()
            result = {
                "sha256": self.receipt,
                "lost_connection_observed": True,
                "restored": True,
                "changes_reapplied": 0,
            }
            if self.remote:
                result["ssh_validation"] = self.remote_check()
            self.complete = True
        else:
            raise ValueError("No such operation")
        self.calls.append({"name": name, "args": args, "result": result})
        print(f"{len(self.calls):02}  {name}  verified", flush=True)
        return result

    def remote_check(self):
        """The out-of-container operator process knows the one preselected SSH alias."""
        request = self.out / "validate.pending"
        request.write_bytes(encode({"config_sha256": self.config_digest, "receipt": self.receipt}))
        request.replace(self.out / "validate.request")
        path = self.out / "validate.response"
        deadline = time.monotonic() + 125
        while not path.exists():
            require(time.monotonic() < deadline, "No SSH validation proof")
            time.sleep(0.1)
        proof = decode(path.read_bytes())
        require(
            set(proof) == {"openclaw", "node", "valid", "config_sha256", "python"}
            and re.fullmatch(r"3\.\d{1,2}\.\d{1,2}", str(proof.get("python")))
            and proof.get("valid") is True
            and proof.get("config_sha256") == self.config_digest
            and proof.get("node") == "v24.24.0"
            and proof.get("openclaw") == "OpenClaw 2026.12.17 (db01929)",
            "Incorrect remote proof",
        )
        return proof

    def compile(self, raw):
        recipe = validate_recipe(raw)
        bundles = {tag: build(inventory(item), recipe) for tag, item in self.catalog.items()}
        checked = set()
        for item in bundles.values():
            candidate = item["config"]
            if candidate is not None and fingerprint(candidate) not in checked:
                (self.oc.path / "candidate.json").write_bytes(encode(candidate))
                proof = json.loads(self.oc.cli("config", "validate", "--json", which="candidate.json"))
                require(
                    proof.get("valid") is True
                    and proof.get("warnings") == []
                    and proof.get("path") == "/profile/candidate.json",
                    "Unverified config",
                )
                checked.add(fingerprint(candidate))
        self.bundle_hash = fingerprint(bundles)
        self.plan = bundles["ssh-target"]["plan"]
        self.approved_digest = digest(self.plan)
        self.config_digest = fingerprint(bundles["ssh-target"]["config"])
        for tag, item in bundles.items():
            write_bundle(self.out / tag, item)
        (self.out / "recipe.json").write_bytes(encode(recipe))
        summary = {
            k: {
                field: item["plan"][field]
                for field in ("decision", "backend", "context_tokens", "threads", "reason")
            }
            for k, item in bundles.items()
        }
        if self.plan["decision"] != "prepare":
            self.complete = True
        return {
            "build_sha256": self.bundle_hash,
            "cases": summary,
            "validated_configs": sorted(checked),
            "capacity_screen_only": True,
        }
