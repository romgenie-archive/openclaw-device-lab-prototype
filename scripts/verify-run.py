#!/usr/bin/env python3
"""CompleteTech LLC · Check a saved run offline against the reviewed compiler.

Without a separately retained digest this establishes internal consistency only.
It cannot attest the provider, a physical device or live execution.
"""

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from controller.profile import EFFORT, MODEL, ROLE, TOOLS
from controller.workflow import REPLAY
from planner import build, validate_recipe
from transport.protocol import digest, encode, inventory

BASE = Path(__file__).resolve().parents[1]
EXAMPLES = BASE / "examples"
REPLAY_REPLY = "Scripted replay complete. Review the receipt and any deferred plans."


def check(condition):
    if not condition:
        raise ValueError("Evidence mismatch")


def same(first, second):
    # JSON canonicalization distinguishes true, 1 and 1.0.
    check(encode(first) == encode(second))


def sha(value):
    return hashlib.sha256(encode(value)).hexdigest()


@contextmanager
def folder(path, parent=None):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def read(fd, name, limit=65536):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as file:
        info = os.fstat(file.fileno())
        check(stat.S_ISREG(info.st_mode) and info.st_size <= limit)
        raw = file.read(limit + 1)
        check(len(raw) == info.st_size)
        return raw.decode("utf-8")


def load(fd, name):
    def unique(pairs):
        obj = dict(pairs)
        check(len(obj) == len(pairs))
        return obj

    value = json.loads(read(fd, name), object_pairs_hook=unique)
    check(isinstance(value, dict))
    return value


def check_bridge(fd, prompt, calls, reply):
    tools = None
    for index in range(len(calls) + 1):
        req = load(fd, f"request-{index + 1:02}.json")
        if tools is None:
            tools = req["tools"]
            check(type(tools) is list and sorted(t["name"] for t in tools) == sorted(TOOLS))
        same(req, dict(operator=prompt, model=MODEL, effort=EFFORT, tools=tools, progress=calls[:index]))
        expected = (
            dict(name=calls[index]["name"], args=calls[index]["args"])
            if index < len(calls)
            else dict(reply=reply)
        )
        same(load(fd, f"response-{index + 1:02}.json"), expected)


def check_run(fd, expected_sha):
    evidence = load(fd, "evidence.json")
    checksum = sha(evidence)
    check(expected_sha is None or expected_sha == checksum)
    mode = evidence["mode"]
    check(mode in ("bridge", "replay"))
    replay = mode == "replay"
    prompt = read(fd, "operator.txt", 7000).strip()
    reply = evidence["response"]
    check(prompt and "\0" not in prompt and type(reply) is str and 0 < len(reply.strip()) <= 4096)
    recipe = validate_recipe(load(fd, "recipe.json"))
    with folder(EXAMPLES) as examples:
        if replay:
            same(recipe, load(examples, "recipe.json"))
            check(prompt == REPLAY and reply == REPLAY_REPLY)
        catalog = {"ssh-target": inventory(load(fd, "target.json")), **load(examples, "devices.json")}

    bundles, cases, configs = {}, {}, set()
    for tag, profile in catalog.items():
        check(re.fullmatch("[a-z0-9-]+", tag))
        bundles[tag] = item = build(profile, recipe)
        fields = ("decision", "backend", "context_tokens", "threads", "reason")
        cases[tag] = {k: item["plan"][k] for k in fields}
        with folder(tag, fd) as case:
            same(load(case, "plan.json"), item["plan"])
            if item["config"] is None:
                check("openclaw.json" not in os.listdir(case))
            else:
                same(load(case, "openclaw.json"), item["config"])
                configs.add(sha(item["config"]))

    guard = dict(
        verified=True,
        unchanged=True,
        decisions=["ALLOWED GET", "DENIED PUT", "ALLOWED GET"],
        reads=2,
        writes=0,
        before_sha256=sha(catalog),
        after_sha256=sha(catalog),
        path="/v1/devices",
        policy="inventory",
        layer="l7",
    )
    denial = dict(status=403, reason="policy_denied", layer="l7", method="PUT", path="/v1/devices")
    compiled = dict(
        build_sha256=sha(bundles), cases=cases, validated_configs=sorted(configs), capacity_screen_only=True
    )
    calls = [
        dict(name="device_inventory", args={}, result=catalog),
        dict(name="inventory_guard", args={}, result=dict(guard, denial=denial)),
        dict(name="build_device_setup", args=recipe, result=compiled),
    ]
    target = bundles["ssh-target"]
    receipt = remote = None
    if target["plan"]["decision"] == "prepare":
        receipt = digest(target["plan"])
        calls.append(
            dict(
                name="stage_device_setup",
                args=dict(build_sha256=sha(bundles)),
                result=dict(sha256=receipt, staged=True, installed=False),
            )
        )
        observed = dict(sha256=receipt, lost_connection_observed=True, restored=True, changes_reapplied=0)
        result = evidence["calls"][4]["result"]
        if "ssh_validation" in result:
            python = result["ssh_validation"]["python"]
            check(re.fullmatch(r"3\.[0-9]{1,2}\.[0-9]{1,2}", python))
            remote = dict(
                valid=True,
                config_sha256=sha(target["config"]),
                openclaw="OpenClaw 2026.12.17 (db01929)",
                node="v24.24.0",
                python=python,
            )
            observed["ssh_validation"] = remote
        calls.append(dict(name="verify_reconnect", args={}, result=observed))

    same(
        evidence,
        dict(
            format=1,
            gateway="2026.12.17",
            mode=mode,
            role=ROLE,
            provider="scripted" if replay else "private-file-adapter",
            model_requested=None if replay else MODEL,
            effort_requested=None if replay else EFFORT,
            calls=calls,
            gateway_history_verified=True,
            receipt=receipt,
            openshell=guard,
            response=reply,
            input_sha256=sha(prompt),
        ),
    )
    if {"validate.request", "validate.response"}.intersection(os.listdir(fd)):
        check(remote is not None)
        same(load(fd, "validate.request"), dict(config_sha256=remote["config_sha256"], receipt=receipt))
        same(load(fd, "validate.response"), remote)
    turns = 0 if replay else len(calls) + 1
    expected = {f"{kind}-{i:02}.json" for kind in ("request", "response") for i in range(1, turns + 1)}
    check({n for n in os.listdir(fd) if n.startswith(("request-", "response-"))} == expected)
    if not replay:
        check_bridge(fd, prompt, calls, reply)
    return dict(
        consistent=True,
        digest_matched=expected_sha is not None,
        sha256=checksum,
        mode=mode,
        calls=len(calls),
        cases=len(cases),
        target=target["plan"]["decision"],
        unique_configs=len(configs),
        receipt=receipt,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--sha256", help="Use the digest printed by the original verified Gateway run.")
    args = parser.parse_args()
    try:
        with folder(args.run) as fd:
            summary = check_run(fd, args.sha256)
    except (OSError, ValueError, TypeError, KeyError, IndexError, RecursionError):
        sys.exit("Unverified run. Check the input bundle, receipt, mode and expected digest.")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
