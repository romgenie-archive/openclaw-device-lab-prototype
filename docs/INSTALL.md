# CompleteTech LLC · Install Device Lab

**Innovation at Every Integration**

Install a private controller once, then run each session with a fresh profile. The controller runs on Linux x86-64. The portable [probe](../probe/README.md) and planner accept additional device types. A Windows or macOS example in a test does not verify a native installation there.

## 01 · Check the controller

Use a non-root account on a glibc host with a merged `/usr`, unprivileged user namespaces and nested Bubblewrap support. The launcher expects CPython 3.11 or newer at `/usr/bin/python3`, Bubblewrap, OpenSSL and the OpenSSH client including `ssh-keygen` under `/usr/bin`. The installer also needs Bash, GNU coreutils, `uv`, npm, curl and tar. Use a reviewed checkout and an empty destination outside Git whose parent directory you control.

Only installation needs public downloads. These commands use a personal directory for this lab. From the repository root, run the examples as written on a conventional Linux host. On Lighthouse, check `df -h /home` first, keep at least 100 GB free and prefix each build or verification command with `ct-ci run --`.

## 02 · Install the controller

Supply the official [Node 24.24.0 Linux x64 release](https://nodejs.org/dist/v24.24.0/) and its npm CLI. If you already have the matching binary, skip the archive download and point `--node` at that executable. The installer checks the executable digest before running it.

```bash
(
    set -eu
    umask 077
    mkdir -p "$HOME/.local/share"
    lab="$HOME/.local/share/openclaw-device-lab"
    scratch="$(mktemp -d)"
    trap 'rm -rf -- "$scratch"' EXIT
    (
        cd "$scratch"
        curl -qfsSL --max-time 180 -o node.tar.xz \
            https://nodejs.org/dist/v24.24.0/node-v24.24.0-linux-x64.tar.xz
        echo 'e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17  node.tar.xz' | sha256sum -c -
        tar --no-same-owner -xJf node.tar.xz
    )
    bash scripts/install-lab.sh --lab "$lab" \
        --node "$scratch/node-v24.24.0-linux-x64/bin/node"
)
```

The archive hash comes from [Node’s checksum list](https://nodejs.org/dist/v24.24.0/SHASUMS256.txt). Archive extraction requires XZ. For a separately provisioned npm CLI, add `--npm /absolute/path/to/npm-cli.js`. The release includes npm beside Node. Keep each installation in its original location so the virtual environment can resolve its interpreter.

| Component | Install and verification |
| --- | --- |
| OpenClaw 2026.12.17 | Verify [runtime manifests](../runtime/), run `npm ci --ignore-scripts` in a private home and check the installed package version. The lockfile binds public packages to their integrity digests. |
| NVIDIA OpenShell 0.1.13 | [Fetch](../security/fetch.sh) the [release supervisor](https://github.com/NVIDIA/OpenShell/releases/tag/v0.1.13) and matching policy. Verify archive and file digests. Use `--openshell /absolute/path/to/inputs` to supply previously verified `openshell-supervisor` and `sandbox-policy.rego` instead. |
| SSH target | Create an isolated virtual environment with `uv`. Require [pinned wheel hashes](../transport/requirements.txt) and check installed dependencies. |
| Controller | Launch an isolated Gateway and SSH target. Validate the config, inventory and Gateway status. This check makes no model request. |

An existing destination is refused. On failure the installer removes its incomplete new installation. No external account, SSH password or human OpenClaw profile is required.

## 03 · Repeat the isolated checks

Use new output paths for every invocation. The first two suites check the actual OpenShell proxy and [SSH transport](../transport/README.md). The final command checks the native Gateway. The scripts use loopback in disconnected namespaces.

```bash
lab="$HOME/.local/share/openclaw-device-lab"
bash security/tests.sh "$lab/deps/openshell"
bash transport/tests.sh "$lab/deps/ssh"
python3 -IB scripts/lab.py check --lab "$lab" --run "$lab/output/check-001"
```

If namespace creation is refused, use a host that allows unprivileged containers. Do not grant root or weaken the isolation to force a result. A passing Gateway check does not demonstrate inference, device compatibility or a physical reboot.

## 04 · Replace or retire the lab

For an upgrade, install into a new private path and repeat the checks. Point `--lab` back at the earlier verified directory if a check fails. Stop the running session and retain any private receipts you need before deleting only the dedicated lab directory. The installer does not create a system service or edit shell profiles.

[www.complete.tech](https://www.complete.tech) · @CompleteTechLLC · 1-844-TECH-WIN

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
