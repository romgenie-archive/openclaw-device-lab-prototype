# CompleteTech LLC · Read-only SSH checks

**Innovation at Every Integration**

Use these optional operator commands to inspect one Linux computer you administer and check a generated OpenClaw configuration there. Keep control of the SSH login. The agent has no access to this alias, your SSH keys or a general remote shell.

## 01 · Confirm prerequisites

Choose a non-root account and an existing trusted SSH alias. Verify the host key independently and enroll it in your SSH client before the first check. Use a direct connection with no login hooks that write to the target. The commands require noninteractive authentication, strict host key checking, Bubblewrap and permission to create unprivileged Linux namespaces. Never put a password or token on the command line.

For validation, the target needs system installations of Python 3, Node 24.24.0 and OpenClaw 2026.12.17 (`db01929`). All three commands must resolve under `/nix/store` on NixOS or under `/usr` on a conventional Linux installation. The script leaves missing dependencies alone. Use a private directory outside the checkout for output. Prefix checks with `ct-ci run --` on Lighthouse.

## 02 · Ask the Gateway to include the remote check

For an end-to-end rehearsal with one approved SSH alias, run the command below. Use a new private directory for each run. The script accepts either an alias or a profile file. Choose a host you administer and check its trust record first.

```bash
lab="$HOME/.local/share/openclaw-device-lab"
python3 -IB scripts/lab.py replay --lab "$lab" --run "$lab/output/remote-001" --ssh-alias "$host"
python3 -IB scripts/verify-run.py "$lab/output/remote-001"
```

The operator process probes that one machine. Its alias and login stay outside both containers. Once the isolated SSH service has reconnected and confirmed its original receipt, the final tool can request a CLI check on the real computer. The operator process rebuilds the profile from the initial observation and recipe, compares both digests and sends only a recognized configuration to a temporary, disconnected profile on the preselected machine. A failed check stops the turn. A deferred device never reaches the second connection.

The same option works with the private model bridge. The result appears under `ssh_validation` in the final tool result. For a purely local run omit the option. To check the individual steps manually instead, use sections 03 and 04.

## 03 · Inspect and prepare manually

From the project root, set `host` to your existing alias, `out` to a new private directory and `recipe` to a reviewed Device Lab recipe. The probe returns eight fields. Unknown hardware remains unknown. A staging decision is a capacity estimate.

```bash
set -euo pipefail
umask 077
host=lab-laptop
out="$HOME/device-check-01"
recipe=examples/recipe.json
mkdir -m 700 "$out"
bash scripts/inspect-over-ssh.sh "$host" > "$out/inventory.json"
python3 -IB planner/configure.py --profile "$out/inventory.json" \
  --recipe "$recipe" --out "$out/staging"
```

For `inspect` or `defer`, review `staging/plan.json` and stop. Only `prepare` produces a configuration. Review the plan before proceeding.

## 04 · Compare the two checksums

```bash
config="$out/staging/openclaw.json"
bash scripts/validate-over-ssh.sh --check-input "$config"
bash scripts/validate-over-ssh.sh "$host" "$config"
```

The first check runs locally and requires an exact match to one of the three generated templates. It rejects extra fields, duplicate keys, unsupported context sizes and final-path symlinks. The checksum covers canonical JSON, so indentation has no effect. The second command repeats the check and streams only the approved configuration over SSH.

The remote validator creates a new mount, process and network namespace. It exposes read-only system runtimes, private temporary storage and loopback. It sets a disposable home, XDG directories, state path, profile and gateway token. It runs version checks and `openclaw --profile device-lab config validate --json`. A successful reply includes `valid: true`, the observed versions and the same `config_sha256`. The validator requires an exact config path, no warnings and unchanged bytes.

The temporary profile disappears when the process exits. Ordinary SSH server audit records may persist. The check leaves the installed profile, services and boot settings alone. It provides configuration evidence only. It cannot prove model fit, accelerator dispatch, performance or reboot recovery. On failure, check the SSH trust record, system versions and namespace prerequisites. Keep host checks separate from the demonstration that restarts the sandbox SSH service.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
