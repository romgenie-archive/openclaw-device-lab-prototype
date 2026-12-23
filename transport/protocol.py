"""Validation shared by the SSH client and the non-executing target."""
import hashlib
import json
import re

MAX_BYTES = 16_384
USER = "device-lab"
READ = "device-inventory"
STAGE = "stage-plan"
STATUS = "plan-status"


def port(value):
    value = int(value)
    if not 1024 <= value <= 65535:
        raise ValueError("Expected an unprivileged port")
    return value


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Repeated field")
    return obj


def decode(data, limit=MAX_BYTES):
    if len(data) > limit:
        raise ValueError("Oversize record")
    obj = json.loads(data.decode("ascii"), object_pairs_hook=_unique)
    if not isinstance(obj, dict):
        raise ValueError("Expected an object")
    return obj


def inventory(obj):
    enums = {
        "os": {"linux", "macos", "windows", "unknown"},
        "arch": {"x86_64", "arm64", "unknown"},
        "form": {"laptop", "desktop", "server", "unknown"},
        "accelerator": {"cuda", "metal", "rocm", "none", "unknown"},
    }
    minima = {"cores": 1, "ram_mib": 1, "free_mib": 0, "vram_mib": 0}
    if set(obj) != set(enums) | set(minima):
        raise ValueError("Unexpected inventory fields")
    for field, allowed in enums.items():
        if not isinstance(obj[field], str) or obj[field] not in allowed:
            raise ValueError("Unknown category")
    for field, lower in minima.items():
        v = obj[field]
        if v is not None and (type(v) is not int or not lower <= v < 2**48):
            raise ValueError("Invalid capacity")
    return obj


def plan_bytes(plan):
    """Accept compact, inert decision fields. Never interpret a value as code."""
    if not isinstance(plan, dict) or not 1 <= len(plan) <= 64:
        raise ValueError("Expected plan fields")
    for field, value in plan.items():
        if not isinstance(field, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", field):
            raise ValueError("Unexpected plan field")
        if field in {"args", "argv", "command", "cmd", "code", "exec", "script",
                     "key", "password", "secret", "token", "url", "host", "path", "shell"}:
            raise ValueError("Forbidden field")
        if value is None or isinstance(value, bool):
            continue
        if type(value) is int and 0 <= value < 2**48:
            continue
        if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_ .,+-]{0,159}", value):
            continue
        raise ValueError("Expected an inert plan value")
    payload = encode(plan)
    if len(payload) > MAX_BYTES:
        raise ValueError("Plan too large")
    return payload


def digest(plan):
    return hashlib.sha256(plan_bytes(plan)).hexdigest()
