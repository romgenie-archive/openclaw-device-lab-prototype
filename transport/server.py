"""Device Lab target. SSH requests only inspect capabilities or stage inert data."""
import argparse
import asyncio
import ipaddress
import os
from pathlib import Path
import tempfile

import asyncssh

from . import protocol as p


def bind_address(value):
    addr = ipaddress.IPv4Address(value)
    if addr.is_loopback or any(addr in ipaddress.IPv4Network(cidr) for cidr in
                               ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        return str(addr)
    raise ValueError("Expected loopback or a private container address")


class Target:
    def __init__(self, inventory, state):
        self.inventory = p.inventory(inventory)
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        if state.is_symlink() or state.stat().st_mode & 0o077:
            raise ValueError("Use dedicated private storage with mode 0700")
        self.path = state / "plan.json"

    def read(self):
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return None
        with os.fdopen(fd, "rb") as f:
            record = p.decode(f.read(p.MAX_BYTES + 257), p.MAX_BYTES + 256)
        if set(record) != {"plan", "sha256"} or p.digest(record["plan"]) != record["sha256"]:
            raise ValueError("Invalid stored receipt")
        return record

    def stage(self, plan):
        digest = p.digest(plan)
        # Atomic, create-only publication. Retrying after a lost reply cannot replace a plan.
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as tmp:
            try:
                tmp.write(p.encode({"sha256": digest, "plan": plan}))
                tmp.flush()
                os.fsync(tmp.fileno())
                try:
                    os.link(tmp.name, self.path)
                except FileExistsError:
                    pass
            finally:
                os.unlink(tmp.name)
        fd = os.open(self.path.parent, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        if self.read() != {"sha256": digest, "plan": plan}:
            raise ValueError("Another plan already exists")
        return {"sha256": digest}

    def request(self, command, data):
        if command == p.READ and not data:
            return self.inventory
        if command == p.STATUS and not data:
            return self.read() or {"plan": None, "sha256": None}
        if command == p.STAGE:
            return self.stage(p.decode(data))
        raise ValueError("Unknown request")

    async def handle(self, process):
        try:
            if process.command not in {p.READ, p.STATUS, p.STAGE} or process.subsystem:
                raise ValueError("Unsupported operation")
            data = await asyncio.wait_for(_read_body(process.stdin), timeout=5)
            result = self.request(process.command, data)
        except (ValueError, OSError, TimeoutError, RecursionError, asyncssh.Error):
            process.stderr.write(b"request refused\n")
            process.exit(1)
            return
        process.stdout.write(p.encode(result))
        process.exit(0)


async def _read_body(stream):
    data = bytearray()
    while True:
        piece = await stream.read(p.MAX_BYTES + 1 - len(data))
        if not piece:
            return bytes(data)
        data.extend(piece)
        if len(data) > p.MAX_BYTES:
            raise ValueError("Oversize request")


async def run(args):
    if os.geteuid() == 0:
        raise PermissionError("Start the lab as a non-root user")
    target = Target(p.decode(args.inventory.read_bytes()), args.state)
    client_key = asyncssh.read_public_key(args.keys / "client.pub")

    class LabServer(asyncssh.SSHServer):
        def public_key_auth_supported(self):
            return True

        def validate_public_key(self, username, key):
            return username == p.USER and key == client_key

    listener = await asyncssh.create_server(
        LabServer, args.bind, args.port, config=None, server_host_keys=[args.keys / "host"],
        public_key_auth=True, password_auth=False, kbdint_auth=False,
        host_based_auth=False, gss_auth=False, gss_kex=False,
        allow_pty=False, x11_forwarding=False, agent_forwarding=False, allow_scp=False,
        sftp_factory=None, process_factory=target.handle, encoding=None,
        login_timeout=5, max_sessions=1, max_auth_tries=2, server_version="DeviceLab",
    )
    async with listener:
        print("READY", flush=True)
        await listener.wait_closed()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keys", required=True, type=Path)
    parser.add_argument("--inventory", required=True, type=Path)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--port", required=True, type=p.port)
    parser.add_argument("--bind", default="127.0.0.1", type=bind_address)
    asyncio.run(run(parser.parse_args()))
