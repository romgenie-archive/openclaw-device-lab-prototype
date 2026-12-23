import json
import os
import socket
import sys

from .containers import RESULT, Gateway, Target

if os.geteuid() == 0 or socket.if_nameindex() != [(1, "lo")]:
    raise RuntimeError("Private loopback required")
oc = Gateway(replay=sys.argv[1] == "replay")
target = Target()
try:
    print(oc.cli("--version"), flush=True)
    print(oc.cli("config", "validate"), flush=True)
    target.start()
    profile = target.client.inventory()
    if profile != json.loads((RESULT / "target.json").read_bytes()):
        raise RuntimeError("Unexpected target identity")
    print("SSH inventory verified", flush=True)
    print("Healthy Gateway", oc.start(), flush=True)
    if sys.argv[1] != "check":
        from .workflow import run

        run(oc, target, profile, sys.argv[1], remote=sys.argv[2:] == ["remote"])
finally:
    oc.close()
    target.close()
