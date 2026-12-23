# CompleteTech LLC · Reconnecting over SSH

**Innovation at Every Integration**

A controller and a separate target share an isolated loopback network. The controller holds a new client identity and the pinned public host key. The target holds a new host identity, the allowed public client key, an eight-field inventory and a private scratch directory. Neither side needs a human SSH profile. The target runs without root.

## 01 · Check the transport

These commands use a disposable Python environment on Lighthouse. They require Python 3.11 or newer at `/usr/bin/python3`, OpenSSH client tools, Bubblewrap and `uv`. Only dependency preparation needs package access.

```bash
(
    set -eu
    tmp="$(mktemp -d)"
    trap 'rm -rf -- "$tmp"' EXIT
    ct-ci run -- uv venv --python /usr/bin/python3 "$tmp/venv"
    ct-ci run -- uv pip install --python "$tmp/venv/bin/python" -r transport/requirements.txt
    ct-ci run -- bash transport/tests.sh "$tmp/venv"
)
```

The tests run in an unprivileged namespace with loopback only. They check unknown commands, client authentication, host pinning, invalid records, changed records, restart and recovery. They use disposable keys and an invented inventory. No external machine is contacted.

## 02 · Understand the container boundary

The lab launcher provisions a fresh pair of key directories with `python3 -m transport.keys --out DIR --port N`. Use an empty private root with mode `0700`. Mount only `DIR/client` on the controller and only `DIR/server` on the target. Do not copy either directory into an image or Git. Keep the same keys and private target state through a simulated restart. Discard both identities when ending the lab.

Inside the target namespace, the entry point is `python3 -m transport.server --port N --keys SERVER_KEYS --inventory PROFILE_FILE --state STATE_DIR`. It accepts only the generated client key, username `device-lab` and these three operations.

| Wire request | Python client | Meaning |
| --- | --- | --- |
| `device-inventory` | `inventory()` | Return only OS, architecture, form factor, cores, memory, accelerator and VRAM. No device identifiers. |
| `stage-plan` | `stage(plan)` | Persist one JSON decision as data. Return its SHA-256 digest after readback. |
| `plan-status` | `status()` | Return the exact stored plan and digest, or two nulls if no plan exists. |

The server binds `127.0.0.1` by default. A future isolated container network may supply a specific private IPv4 bind address. The current client always connects to loopback. No shell, PTY, password, agent, port forwarding or file transfer is required or supported. A staged decision is a private non-executable file. No action installs a model, changes the OS or starts a privileged job.

## 03 · Recover the receipt

Each `Client(key_dir, port)` method opens its own SSH connection. After a lost reply, reconnect with `status()` and compare the observed digest against `transport.protocol.digest(plan)`. A matching plan has already been staged. A conflicting plan is refused. If storage is corrupt or the host key differs, stop. A matching unkeyed digest proves byte consistency with the expected plan. It does not authorize execution or authenticate a machine beyond the lab host-key pin.

This rehearsal verifies a service restart with retained state. It provides no evidence of physical reboot recovery.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
