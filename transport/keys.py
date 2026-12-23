"""Provision ephemeral host and client keys in separate private directories."""
import argparse
from pathlib import Path
import subprocess

from .protocol import port


def create(out: Path, ssh_port: int):
    ssh_port = port(ssh_port)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if out.is_symlink() or out.stat().st_mode & 0o077:
        raise ValueError("Use a private key root with mode 0700")
    client, server = out / "client", out / "server"
    for directory in (client, server):
        directory.mkdir(mode=0o700)
    for name in (client / "identity", server / "host"):
        subprocess.run(
            ["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "",
             "-C", "device-lab", "-f", str(name)],
            stdin=subprocess.DEVNULL, check=True, timeout=10,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        )
    (client / "identity.pub").replace(server / "client.pub")
    host = server / "host.pub"
    (client / "known_hosts").write_bytes(
        f"[127.0.0.1]:{ssh_port} ".encode("ascii") + host.read_bytes()
    )
    host.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--port", type=port, required=True)
    args = parser.parse_args()
    create(args.out, args.port)
