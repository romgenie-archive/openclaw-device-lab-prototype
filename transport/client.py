"""One pinned OpenSSH connection per operation. No agent, DNS or user profile."""
from pathlib import Path
import subprocess

from . import protocol as p


class Client:
    def __init__(self, key_dir: Path, port: int):
        self.key_dir = Path(key_dir).resolve(strict=True)
        self.port = p.port(port)

    def _request(self, operation, data=b""):
        if operation not in {p.READ, p.STAGE, p.STATUS}:
            raise ValueError("Unknown operation")
        argv = [
            "/usr/bin/ssh", "-F", "/dev/null", "-T", "-a", "-x", "-4",
            "-oBatchMode=yes", "-oIdentitiesOnly=yes", "-oIdentityAgent=none",
            "-oStrictHostKeyChecking=yes", "-oUserKnownHostsFile=./known_hosts",
            "-oGlobalKnownHostsFile=/dev/null", "-oUpdateHostKeys=no",
            "-oPreferredAuthentications=publickey", "-oClearAllForwardings=yes",
            "-oConnectTimeout=3", "-p", str(self.port), "-i", "./identity",
            f"{p.USER}@127.0.0.1", operation,
        ]
        reply = subprocess.run(argv, input=data, capture_output=True, timeout=10,
                               cwd=self.key_dir, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        if reply.returncode:
            if reply.returncode == 255:
                raise ConnectionError("Device Lab SSH connection unavailable or untrusted")
            raise ValueError("Device Lab operation refused")
        return p.decode(reply.stdout, p.MAX_BYTES + 256)

    def inventory(self):
        return p.inventory(self._request(p.READ))

    def stage(self, plan):
        data = p.plan_bytes(plan)
        result = self._request(p.STAGE, data)
        if result != {"sha256": p.digest(plan)}:
            raise ValueError("Plan receipt mismatch")
        return result["sha256"]

    def status(self):
        result = self._request(p.STATUS)
        if set(result) != {"plan", "sha256"}:
            raise ValueError("Unexpected status fields")
        expected = None if result["plan"] is None else p.digest(result["plan"])
        if result["sha256"] != expected:
            raise ValueError("Plan readback mismatch")
        return result
