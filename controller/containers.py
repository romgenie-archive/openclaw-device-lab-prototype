"""Sibling rootless Linux containers. Only their private loopback is shared."""

import json
import secrets
import select
import socket
import subprocess
import time
from pathlib import Path

from transport import keys
from transport.client import Client

from .profile import config

RESULT = Path("/result")
ROOT = Path("/tmp/device")
PORT = 22222


def mount(*pairs):
    return [value for src, dst in pairs for value in ("--ro-bind", str(src), str(dst))]


def base():
    return [
        "bwrap",
        "--unshare-all",
        "--share-net",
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
        *mount(("/etc/passwd", "/etc/passwd"), ("/etc/group", "/etc/group"), ("/etc/hosts", "/etc/hosts")),
    ]


def stop(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=6)


class Target:
    def __init__(self):
        self.proc = None
        keys.create(ROOT / "keys", PORT)
        self.client = Client(ROOT / "keys/client", PORT)
        self.state = ROOT / "target"
        self.state.mkdir(mode=0o700)

    def start(self):
        args = base() + mount(
            ("/venv", "/venv"),
            ("/app/transport", "/app/transport"),
            (ROOT / "keys/server", "/identity"),
            (RESULT / "target.json", "/inventory.json"),
        )
        args += [
            "--bind",
            str(self.state),
            "/data",
            "--chdir",
            "/app",
            "--",
            "/venv/bin/python",
            "-B",
            "-m",
            "transport.server",
            "--port",
            str(PORT),
            "--keys",
            "/identity",
            "--inventory",
            "/inventory.json",
            "--state",
            "/data",
        ]
        self.proc = subprocess.Popen(
            args,
            env={"HOME": "/tmp", "PATH": "/usr/bin:/bin"},
            stdout=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
        )
        if (
            not select.select([self.proc.stdout], [], [], 12)[0]
            or self.proc.stdout.readline().strip() != b"READY"
        ):
            stop(self.proc)
            raise RuntimeError("isolated SSH service did not start")

    def close(self):
        stop(self.proc)

    def reconnect(self):
        self.close()
        try:
            self.client.status()
        except ConnectionError:
            pass
        else:
            raise RuntimeError("Expected the target to be offline")
        self.start()
        return self.client.status()


class Gateway:
    def __init__(self, replay=False):
        self.proc = None
        self.path = ROOT / "profile"
        self.path.mkdir(mode=0o700, parents=True)
        for sub in ("state", "home", "workspace", "cwd"):
            (self.path / sub).mkdir(mode=0o700)
        (self.path / "openclaw.json").write_text(json.dumps(config(replay)))
        self.secrets = {
            k: secrets.token_hex(32)
            for k in ["LAB_TOOL_TICKET", "LAB_MODEL_TICKET", "OPENCLAW_GATEWAY_TOKEN"]
        }
        self.command = base() + mount(("/opt/runtime", "/opt/runtime"), ("/app/plugin", "/app/plugin"))
        self.command += [
            "--bind",
            str(self.path),
            "/profile",
            "--chdir",
            "/profile/cwd",
            "--",
            "/opt/runtime/bin/node",
            "/opt/runtime/node_modules/openclaw/dist/entry.js",
            "--profile",
            "device-lab",
        ]

    def env(self, which="openclaw.json"):
        return {
            "HOME": "/profile/home",
            "PATH": "/opt/runtime/bin:/usr/bin:/bin",
            "XDG_CONFIG_HOME": "/profile/home/.config",
            "XDG_DATA_HOME": "/profile/home/.local/share",
            "XDG_CACHE_HOME": "/profile/home/.cache",
            "XDG_STATE_HOME": "/profile/home/.local/state",
            "OPENCLAW_PROFILE": "device-lab",
            "OPENCLAW_STATE_DIR": "/profile/state" if which == "openclaw.json" else "/tmp/validation",
            "OPENCLAW_CONFIG_PATH": "/profile/" + which,
            "TMPDIR": "/tmp",
            "LC_ALL": "C.UTF-8",
            "OPENCLAW_NO_RESPAWN": "1",
            "OPENCLAW_DISABLE_BONJOUR": "1",
            **self.secrets,
        }

    def cli(self, *args, timeout=50, which="openclaw.json"):
        done = subprocess.run(
            self.command + list(args),
            capture_output=True,
            timeout=timeout,
            env=self.env(which),
            stdin=subprocess.DEVNULL,
            text=True,
        )
        if done.returncode:
            error = (done.stderr or done.stdout)[:560]
            for key in self.secrets.values():
                error = error.replace(key, "[omitted]")
            raise RuntimeError("OpenClaw " + args[0] + " failed: " + error)
        return done.stdout.strip()

    def rpc(self, method, **params):
        return json.loads(
            self.cli(
                "gateway",
                "call",
                method,
                "--url",
                "ws://127.0.0.1:19243",
                "--token",
                self.secrets["OPENCLAW_GATEWAY_TOKEN"],
                "--json",
                "--params",
                json.dumps(params),
                "--timeout",
                "30000",
            )
        )

    def start(self):
        with (ROOT / "gateway.log").open("wb") as logs:
            self.proc = subprocess.Popen(
                self.command + ["gateway", "run", "--port", "19243", "--bind", "loopback"],
                env=self.env(),
                stdout=logs,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
            )
        for _ in range(400):
            if self.proc.poll() is not None:
                raise RuntimeError("Gateway exited during startup")
            try:
                with socket.create_connection(("127.0.0.1", 19243), timeout=0.25):
                    break
            except OSError:
                time.sleep(0.1)
        status = self.rpc("status")
        if status["runtimeVersion"] != "2026.12.17" or status["failedPlugins"] or status["degradedPlugins"]:
            raise RuntimeError("Unhealthy or wrong OpenClaw runtime")
        return status["runtimeVersion"]

    def close(self):
        stop(self.proc)
