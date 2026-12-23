#!/usr/bin/env python3
"""CompleteTech LLC · Launch a clean, isolated Device Lab on Linux."""

import argparse
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("mode", choices=("check", "bridge", "replay"))
    arg.add_argument("--lab", type=Path, required=True, help="private installation directory")
    source = arg.add_mutually_exclusive_group()
    source.add_argument("--target", type=Path, default=BASE / "examples/target.json")
    source.add_argument(
        "--ssh-alias", help="operator-approved Linux host for a read-only probe and isolated validation"
    )
    arg.add_argument(
        "--run", type=Path, required=True, help="new private output directory outside the repository"
    )
    arg.add_argument("--message-file", type=Path, help="new operator request, bridge only")
    opts = arg.parse_args()
    lab, run = opts.lab.resolve(), opts.run.resolve()
    if os.geteuid() == 0 or run.is_relative_to(BASE) or lab.is_relative_to(BASE):
        arg.error("Use a non-root account and private folders outside the checkout")
    if (opts.mode == "bridge") != bool(opts.message_file):
        arg.error("Only bridge mode accepts and requires --message-file")
    os.umask(0o077)
    run.mkdir(mode=0o700, parents=True, exist_ok=False)
    # Mount only sanitized inputs. Neither SSH identity nor a human home is inherited.
    sys.path.insert(0, str(BASE))
    from controller.operator import inspect, supervise
    from transport.protocol import decode, encode, inventory

    profile = inspect(opts.ssh_alias) if opts.ssh_alias else inventory(decode(opts.target.read_bytes()))
    (run / "target.json").write_bytes(encode(profile))
    if opts.message_file:
        request = opts.message_file.read_bytes()
        if not 10 <= len(request) <= 7000 or b"\0" in request:
            arg.error("Use a short plain UTF-8 message")
        request.decode("utf-8")
        (run / "operator.txt").write_bytes(request)
    args = [
        "bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--cap-drop",
        "ALL",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/bin",
        "/bin",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--tmpfs",
        "/tmp",
        "--ro-bind",
        "/etc/passwd",
        "/etc/passwd",
        "--ro-bind",
        "/etc/group",
        "/etc/group",
        "--ro-bind",
        str(BASE / "security/hosts"),
        "/etc/hosts",
    ]
    for name in ("controller", "plugin", "planner", "probe", "security", "transport", "examples"):
        args += ["--ro-bind", str(BASE / name), "/app/" + name]
    for rel, mount in (
        ("runtime", "/opt/runtime"),
        ("deps/ssh", "/venv"),
        ("deps/openshell", "/openshell"),
    ):
        args += ["--ro-bind", str(lab / rel), mount]
    args += [
        "--bind",
        str(run),
        "/result",
        "--chdir",
        "/app",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "LC_ALL",
        "C.UTF-8",
        "--",
        "/usr/bin/python3",
        "-B",
        "-m",
        "controller.run",
        opts.mode,
    ]
    if opts.ssh_alias:
        args.append("remote")
    return supervise(args, run, profile, opts.ssh_alias)


if __name__ == "__main__":
    sys.exit(main())
