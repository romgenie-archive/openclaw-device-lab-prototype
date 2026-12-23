#!/usr/bin/env bash
# CompleteTech LLC · Validate a Device Lab export inside an empty remote profile.
set -euo pipefail
if [[ $# != 2 || ! ( $1 == --check-input || $1 =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,126}$ ) ]]; then
    echo "Usage: $0 <trusted-ssh-alias|--check-input> <openclaw.json>" >&2
    exit 2
fi
base="$(cd -- "$(dirname -- "$0")/.." && pwd -P)"
exec python3 -IBS - "$base" "$1" "$2" <<'LOCAL'
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import sys

sys.path.insert(0, sys.argv[1])
from planner import _config
from transport.protocol import MAX_BYTES, decode, encode

alias, source = sys.argv[2:]
try:
    with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError
        data = encode(decode(f.read(MAX_BYTES + 1)))
    if data not in [encode(_config(n)) for n in (4096, 8192, 16384)]:
        raise ValueError
except (ValueError, OSError, RecursionError):
    sys.exit("Expected an unmodified Device Lab staging config in a regular file.")
checksum = hashlib.sha256(data).hexdigest()
if alias == "--check-input":
    print(json.dumps({"input_match": True, "config_sha256": checksum, "remote": False}))
    sys.exit(0)

# Only the fixed script goes in the command. The config travels on stdin.
bootstrap = r"""
set -eu
test "$(id -u)" != 0
python="$(readlink -f "$(command -v python3)")"
node="$(readlink -f "$(command -v node)")"
claw="$(readlink -f "$(command -v openclaw)")"
case "$python:$node:$claw" in
    /nix/store/*:/nix/store/*:/nix/store/*)
        set -- --ro-bind /nix/store /nix/store
        ;;
    /usr/*:/usr/*:/usr/*)
        set -- --ro-bind /usr /usr --ro-bind-try /lib /lib --ro-bind-try /lib64 /lib64 --ro-bind-try /bin /bin
        ;;
    *) exit 13 ;;
esac
exec bwrap --unshare-all --new-session --die-with-parent --cap-drop ALL "$@" \
    --proc /proc --dev /dev --tmpfs /tmp --dir /tmp/home --dir /tmp/state \
    --clearenv --setenv HOME /tmp/home --chdir /tmp -- "$python" -IBS -c """
validator = r"""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys

if os.geteuid() == 0 or socket.if_nameindex() != [(1, "lo")]:
    sys.exit(14)
os.umask(0o077)
node, claw = sys.argv[1:]
config = Path("/tmp/state/openclaw.json")
data = sys.stdin.buffer.read(16385)
if not 1 <= len(data) <= 16384:
    sys.exit(15)
config.write_bytes(data)
env = dict(HOME="/tmp/home", TMPDIR="/tmp", PATH=f"{Path(node).parent}:/usr/bin:/bin",
           XDG_CONFIG_HOME="/tmp/home/.config", XDG_STATE_HOME="/tmp/home/.local/state",
           XDG_DATA_HOME="/tmp/home/.local/share", XDG_CACHE_HOME="/tmp/home/.cache",
           OPENCLAW_CONFIG_PATH=str(config), OPENCLAW_STATE_DIR="/tmp/state",
           OPENCLAW_PROFILE="device-lab", OPENCLAW_NO_RESPAWN="1",
           OPENCLAW_DISABLE_BONJOUR="1", OPENCLAW_GATEWAY_TOKEN=secrets.token_hex(32))

def check(command, code):
    try:
        result = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=30, check=True)
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        sys.exit(code)

version = check([node, "--version"], 16)
cli = [claw, "--profile", "device-lab"]
runtime = check(cli + ["--version"], 17)
if version != "v24.24.0" or runtime != "OpenClaw 2026.12.17 (db01929)":
    sys.exit(18)
result = json.loads(check(cli + ["config", "validate", "--json"], 19))
if (result.get("valid") is not True or result.get("path") != str(config)
        or result.get("warnings") != [] or config.read_bytes() != data):
    sys.exit(20)
print(json.dumps(dict(valid=True, config_sha256=hashlib.sha256(data).hexdigest(),
                      openclaw=runtime, node=version, python=sys.version.split()[0])))
"""
command = bootstrap + shlex.quote(validator) + ' "$node" "$claw"'
options = ["BatchMode=yes", "StrictHostKeyChecking=yes", "UpdateHostKeys=no",
           "ClearAllForwardings=yes", "ForwardAgent=no", "ForwardX11=no", "PermitLocalCommand=no",
           "ControlMaster=no", "ControlPath=none", "ConnectTimeout=8",
           "ServerAliveInterval=10", "ServerAliveCountMax=2"]
try:
    reply = subprocess.run(["ssh", "-T", *["-o" + opt for opt in options], alias, command],
                           input=data, capture_output=True, timeout=110)
    if reply.returncode:
        reason = {13: "expected system runtimes under /nix/store or /usr",
                  14: "expected unprivileged loopback isolation",
                  16: "Node unavailable", 17: "OpenClaw unavailable",
                  18: "runtime version mismatch", 19: "validation command failed",
                  20: "unexpected validation result", 255: "SSH unavailable or untrusted"}
        sys.exit("No remote validation. " + reason.get(reply.returncode, "Check isolated runtime prerequisites."))
    report = decode(reply.stdout)
    if (set(report) != {"valid", "config_sha256", "openclaw", "node", "python"}
            or report["valid"] is not True or report["config_sha256"] != checksum
            or report["openclaw"] != "OpenClaw 2026.12.17 (db01929)" or report["node"] != "v24.24.0"
            or not re.fullmatch(r"3\.[0-9]{1,2}\.[0-9]{1,2}", report["python"])):
        raise ValueError
except (TypeError, ValueError, OSError, RecursionError, subprocess.SubprocessError):
    sys.exit("No verified reply from the isolated runtime.")
print(json.dumps(report, sort_keys=True))
LOCAL
