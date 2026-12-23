"""Typed workflow. Only verified inventory can drive compilation and SSH staging."""
import hashlib
import json
from pathlib import Path

from planner import validate_recipe, build
from planner.configure import write_bundle
from transport.protocol import digest, encode, inventory
from .profile import TOOLS


def require(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def fingerprint(value):
    return hashlib.sha256(encode(value)).hexdigest()


class Operations:
    def __init__(self, oc, target, guard, catalog, out):
        self.oc, self.target, self.guard, self.catalog = oc, target, guard, catalog
        self.out, self.calls = out, []
        self.plan = self.bundle_hash = self.receipt = None
        self.complete = False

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
            require(self.plan["decision"] == "prepare", "Ineligible SSH target")
            require(self.target.client.inventory() == self.catalog["ssh-target"], "SSH inventory drift")
            require(self.target.client.status() == {"plan": None, "sha256": None}, "Already staged")
            self.receipt = self.target.client.stage(self.plan)
            require(self.receipt == digest(self.plan), "Incorrect receipt")
            result = {"sha256": self.receipt, "staged": True, "installed": False}
        elif name == "verify_reconnect":
            actual = self.target.reconnect()
            require(actual == {"plan": self.plan, "sha256": self.receipt}, "Lost receipt")
            require(self.target.client.inventory() == self.catalog["ssh-target"], "Reconnected to wrong target")
            self.guard.verify()
            result = {"sha256": self.receipt, "lost_connection_observed": True,
                      "restored": True, "changes_reapplied": 0}
            self.complete = True
        else:
            raise ValueError("No such operation")
        self.calls.append({"name": name, "args": args, "result": result})
        print(f"{len(self.calls):02}  {name}  verified", flush=True)
        return result

    def compile(self, raw):
        recipe = validate_recipe(raw)
        bundles = {tag: build(inventory(item), recipe) for tag, item in self.catalog.items()}
        checked = set()
        for item in bundles.values():
            candidate = item["config"]
            if candidate is not None and fingerprint(candidate) not in checked:
                (self.oc.path / "candidate.json").write_bytes(encode(candidate))
                proof = json.loads(self.oc.cli("config", "validate", "--json", which="candidate.json"))
                require(proof.get("valid") is True and proof.get("warnings") == []
                        and proof.get("path") == "/profile/candidate.json", "Unverified config")
                checked.add(fingerprint(candidate))
        self.bundle_hash = fingerprint(bundles)
        self.plan = bundles["ssh-target"]["plan"]
        for tag, item in bundles.items():
            write_bundle(self.out / tag, item)
        (self.out / "recipe.json").write_bytes(encode(recipe))
        summary = {k: {field: item["plan"][field] for field in
                       ("decision", "backend", "context_tokens", "threads", "reason")}
                   for k, item in bundles.items()}
        if self.plan["decision"] != "prepare":
            self.complete = True
        return {"build_sha256": self.bundle_hash, "cases": summary,
                "validated_configs": sorted(checked), "capacity_screen_only": True}
