<!-- showcase:banner:start -->
<p align="center">
  <img src="docs/images/banner.png" alt="openclaw-device-lab by CompleteTech LLC" width="100%">
</p>
<!-- showcase:banner:end -->

<!-- showcase:nav:start -->
**CompleteTech Hackathon Submissions** · [All repositories](https://github.com/CompleteTech-Hackathon-Submissions) · [Docs](docs/) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · Internal
<!-- showcase:nav:end -->

<div align="center">

# OpenClaw Device Lab

<!-- showcase:badges:start -->
![Language Python](docs/images/badges/language-python.svg)
![Type Plugin](docs/images/badges/type-plugin.svg)
<!-- showcase:badges:end -->

<!-- showcase:tagline:start -->
<!-- showcase:tagline:generated sha256=fdd166b8aba4e6b12c473f60691e59d1cba7e9d6423999f151b775b24433d596 -->
**Build OpenClaw device profiles from inventory protected by NVIDIA OpenShell and verify staged plans over SSH.**
<!-- showcase:tagline:end -->

</div>

---

> [!IMPORTANT]
> Internal CompleteTech LLC repository. Not for distribution.

## About

**SSH drops just after OpenClaw stages a plan. Should it send the plan again?** Device Lab reconnects, checks the original receipt and shows the operator exactly what survived. A second write could hide a failed first attempt.

The CompleteTech LLC lab uses five OpenClaw tools and a mock inventory. [NVIDIA OpenShell](security/policy.yaml) permits a read, blocks a test write with HTTP 403 and permits a second read. The controller checks that both reads agree and that the server received **zero writes**.

[![Scripted replay of eight profiles. Six can prepare, one defers and one needs inspection. OpenShell blocked the write and the original plan survived the SSH service restart.](docs/images/replay.png)](docs/RUNS.md)

[Read the evidence](docs/RUNS.md) · [Follow the five calls](docs/DIAGRAM.md) · [See the project credits](docs/CHALLENGE.md)

## Install

- **Try the planner** with Python 3.11 or newer and the [sample profile](examples/target.json). No model account, SSH login or GPU is required.
- **Run the complete workflow** on a Linux x86-64 controller. Follow the [installation guide](docs/INSTALL.md) for OpenClaw, the OpenShell proxy and the disposable SSH target. Keep all run folders outside the checkout.

Run examples from the repository root. On Lighthouse, check free space first and prefix checks and runs with `ct-ci run --`.

## Quick Start

### 01 · Make a plan

```bash
umask 077
python3 -IB planner/configure.py --recipe examples/recipe.json \
  --profile examples/target.json --out "$HOME/device-lab-example-01"
```

Read `plan.json` in the new folder. The sample laptop has **15,872 MiB** free. After reserving **3,072 MiB**, the planner proposes a CPU trial with **three threads** and **4,096 tokens**. To try a local [passive probe](probe/README.md), replace `--profile examples/target.json` with `--detect` and choose a fresh output folder. Accelerator support stays unknown until verified.

### 02 · Replay the sandbox

On the prepared controller, run the scripted provider with the [recipe](examples/recipe.json) from the first complete model turn. The Gateway, OpenShell policy check and SSH connections all run locally. Replay requires no external model call.

```bash
lab="$HOME/.local/share/openclaw-device-lab"
python3 -IB scripts/lab.py replay --lab "$lab"
```

### 03 · Verify the result

Keep the printed digest separately. Use the [runbook](docs/RUNBOOK.md) to check the numbered folder, generate the interactive report or request a new recipe from a model. The unmodified default replay should reproduce this evidence SHA-256.

```text
ed9e7028f425fed5594bdb123faec5f6ed8772716e15dd2af5515cbdb28bd0c5
```

## Usage

| Decision | Example from the eight profiles | Operator action |
| --- | --- | --- |
| **Prepare** · 6 | The default laptop clears the reserve. | Review the loopback-only `openclaw.json`. Test backend, weights, KV cache and workspace before deployment. |
| **Defer** · 1 | The lightweight laptop has only 2,560 MiB free. | Free memory or choose a smaller workload. As an SSH target, it stops before staging. |
| **Inspect** · 1 | The unknown device lacks platform and memory data. | Collect a fresh observation. The planner withholds a configuration. |

The planner accepts Linux, Windows and macOS profiles on x86-64 or ARM64. Native validation was observed on Linux. Windows, macOS and accelerator choices were exercised with fixtures. CPU, CUDA, ROCm and Metal are candidates for testing. A capacity estimate cannot establish that a model fits.

An operator can opt into [read-only SSH validation](docs/REMOTE.md) on a real Linux computer. Only the sandbox SSH service restarts. The lab performs no target installation, model inference, privileged tuning or physical reboot.

## Workflow Diagram

[![OpenClaw reads a guarded catalog, checks a denial, builds a profile, stages a plan and verifies the original receipt after reconnecting.](docs/architecture.svg)](docs/DIAGRAM.md)

[Accessible walkthrough](docs/DIAGRAM.md) · [Mermaid source](docs/architecture.mmd) · [Plugin](plugin/index.mjs) · [SSH protocol](transport/README.md)

## Development

[Contribute](CONTRIBUTING.md) · [Review CI](https://github.com/CompleteTech-Hackathon-Submissions/openclaw-device-lab/actions/workflows/check.yml) · [Triage issues](docs/TRIAGE.md) · [Troubleshoot](SUPPORT.md) · [Review changes](CHANGELOG.md)

Start with a synthetic profile and a result another operator can reproduce. Keep prompts, device records, credentials and private run folders outside Git. [Report sensitive findings privately](SECURITY.md).

[www.complete.tech](https://www.complete.tech) · @CompleteTechLLC · 1-844-TECH-WIN

## License

Proprietary. All rights reserved. Third-party software retains its own [licenses and credits](docs/CHALLENGE.md).

<!-- showcase:credit:start -->
<!-- generated-by: github-showcase-skill v=1.0.0 std=ct-std-v1 -->
<p align="center"><sub>README styled with <a href="https://github.com/CompleteTech-Skills/github-showcase-skill">github-showcase-skill</a> by CompleteTech LLC · <a href="https://github.com/CompleteTech-Skills/github-showcase-skill#quick-start">Get the skill</a></sub></p>
<!-- showcase:credit:end -->

<!-- showcase:footer:start -->
<p align="center">
  <a href="https://www.complete.tech">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/CompleteTech-Skills/github-showcase-skill/main/assets/brand/logo-dark.png">
      <img src="https://raw.githubusercontent.com/CompleteTech-Skills/github-showcase-skill/main/assets/brand/logo.png" alt="CompleteTech LLC" width="200">
    </picture>
  </a>
  <br>
  Built by <a href="https://www.complete.tech">CompleteTech LLC</a> · Innovation at Every Integration
</p>
<!-- showcase:footer:end -->
