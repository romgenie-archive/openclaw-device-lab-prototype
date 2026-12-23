"""Trusted operator-side SSH client. Never mounted in the Gateway container."""

import hashlib
import os
import re
import stat
import subprocess
import tempfile
import time
from pathlib import Path

from planner import build
from transport.protocol import decode, digest, encode, inventory

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def inspect(alias):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}", alias):
        raise ValueError("Expected a trusted SSH alias")
    data = subprocess.run(
        ["bash", SCRIPTS / "inspect-over-ssh.sh", alias],
        stdin=subprocess.DEVNULL,
        check=True,
        stdout=subprocess.PIPE,
        timeout=45,
    )
    return inventory(decode(data.stdout))


def read(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise ValueError("Expected a regular file")
        return decode(file.read(16385))


def approve(run, initial, alias):
    """Rebuild the one eligible config here. No host, command or path comes from the model."""
    request = read(run / "validate.request")
    bundle = build(initial, read(run / "recipe.json"))
    if bundle["plan"]["decision"] != "prepare":
        raise ValueError("Remote validation requires an eligible device")
    content = encode(bundle["config"])
    checksum = hashlib.sha256(content).hexdigest()
    if request != {"config_sha256": checksum, "receipt": digest(bundle["plan"])}:
        raise ValueError("Refusing changed recipe, profile or receipt")
    with tempfile.TemporaryDirectory(prefix="device-validate-") as scratch:
        config = Path(scratch) / "openclaw.json"
        config.write_bytes(content)
        process = subprocess.run(
            ["bash", SCRIPTS / "validate-over-ssh.sh", alias, config],
            stdout=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            check=True,
            timeout=115,
        )
    reply = decode(process.stdout)
    if reply.get("valid") is not True or reply.get("config_sha256") != checksum:
        raise ValueError("Remote result is unverified")
    return reply


def supervise(command, run, initial, alias):
    """Handle at most one optional validation. Never retry a connection after uncertainty."""
    deadline = time.monotonic() + 1100
    with subprocess.Popen(command, env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL) as lab:
        try:
            checked = False
            while lab.poll() is None:
                if time.monotonic() > deadline:
                    raise TimeoutError("Device Lab deadline exceeded")
                if alias and not checked and (run / "validate.request").is_file():
                    checked = True
                    reply = approve(run, initial, alias)
                    pending = run / "operator.pending"
                    with pending.open("xb") as output:
                        output.write(encode(reply))
                    pending.replace(run / "validate.response")
                    print("Remote OpenClaw validation confirmed", reply["config_sha256"], flush=True)
                time.sleep(0.1)
            return lab.returncode
        finally:
            if lab.poll() is None:
                lab.terminate()
                try:
                    lab.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    lab.kill()
