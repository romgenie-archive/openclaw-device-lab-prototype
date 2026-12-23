# CompleteTech LLC · OpenClaw Device Lab

**Innovation at Every Integration**

Which setup fits this computer, and can you trust the answer after a connection drops? Device Lab gives an administrator a proposed OpenClaw configuration, the reason for each choice and a receipt that can be checked after reconnecting.

OpenClaw calls five tools. It reads an inventory protected by NVIDIA OpenShell, tests a forbidden write, creates a setup recipe, stages an inert plan over SSH and verifies the original receipt after the isolated SSH service restarts. A machine with too little memory stops before staging. A real computer can opt into a temporary [read-only SSH validation](docs/REMOTE.md).

[Install](docs/INSTALL.md) · [Run a session](docs/RUNBOOK.md) · [Evidence](docs/RUNS.md) · [Diagram and Mermaid source](docs/DIAGRAM.md) · [Changes](CHANGELOG.md)

## 01 · Try the portable planner

From the repository root, use Python 3.11 or newer. Keep output outside the checkout. On Lighthouse, prefix checks and runs with `ct-ci run --`.

```bash
umask 077
python3 -IB planner/configure.py --recipe examples/recipe.json \
  --profile examples/target.json --out "$HOME/device-lab-example-01"
```

Open `plan.json` in the new folder. Replace `--profile examples/target.json` with `--detect` to probe the local computer. Use a fresh folder for each run. The [passive probe](probe/README.md) leaves accelerator support unknown. CPU, CUDA, ROCm and Metal in a plan are candidates for testing. Memory screening alone cannot prove that a model will fit.

## 02 · Run the full sandbox

After the [private install](docs/INSTALL.md), the following command needs no model account or external connection. It uses a scripted provider with the [recipe](examples/recipe.json) authored during the first complete model turn. The Gateway, OpenShell proxy, SSH connection, disconnect and reconnect all run.

```bash
lab="$HOME/.local/share/openclaw-device-lab"
python3 -IB scripts/lab.py replay --lab "$lab"
```

The launcher prints a numbered private output directory and a digest. The [runbook](docs/RUNBOOK.md) explains how to verify it, generate an interactive report or request a new recipe from a model. A check of the default fixture should reproduce `ed9e7028f425fed5594bdb123faec5f6ed8772716e15dd2af5515cbdb28bd0c5`.

## 03 · Interpret the result

| Result | What to do |
| --- | --- |
| `prepare` | Review the plan and the loopback-only `openclaw.json`. Verify backend, weights, KV cache and live workspace requirements before considering deployment. |
| `defer` | Free resources or choose a smaller workload, then collect a fresh observation. |
| `inspect` | Obtain missing or inconsistent platform and capacity evidence. No configuration is written. |

The isolated controller runs on Linux x86-64. The portable planner accepts Linux, Windows and macOS profiles on x86-64 or ARM64. Native validation was observed on Linux. Windows, macOS and accelerator selections were exercised with examples. The lab performs no system installation on a target, inference, privileged tuning or physical reboot.

[![Five tool calls from inspection to a verified SSH receipt](docs/architecture.svg)](docs/DIAGRAM.md)

[Challenge notes and credits](docs/CHALLENGE.md) · [OpenShell policy](security/policy.yaml) · [SSH protocol](transport/README.md)

[www.complete.tech](https://www.complete.tech) · @CompleteTechLLC · 1-844-TECH-WIN

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
