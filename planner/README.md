# CompleteTech LLC · Prepare one device

**Innovation at Every Integration**

Device Lab takes a reviewed recipe and one eight-field [device profile](../probe/README.md). It produces a plan for review. An eligible device also gets a local OpenClaw configuration. This step never installs drivers, starts a service, downloads a model or changes a running profile.

## 01 · Export a new bundle

Use Python 3.11 or newer from the project root. Replace the example input paths with your saved recipe and profile. The output directory must be new. On Lighthouse, prefix local checks with `ct-ci run --`.

```sh
python3 -IB planner/configure.py --recipe recipe.json --profile profile.json --out staging
```

To take an inventory on a computer you administer, use the read-only probe in place of the profile file.

```sh
python3 -IB planner/configure.py --recipe recipe.json --detect --out detected-staging
```

The script writes `plan.json` and prints the same decision. It writes `openclaw.json` only for `prepare`. An existing destination, invalid profile or invalid recipe returns a nonzero status. A successful export may still recommend waiting. Check the decision before proceeding.

| Decision | Meaning | Next step |
| --- | --- | --- |
| `inspect` | OS, architecture, CPU or memory evidence is incomplete or contradictory | Obtain a consistent inventory |
| `defer` | RAM after reserve is insufficient or the proposed context is below OpenClaw’s 4,000-token runtime floor | Leave the current machine unchanged and review the constraint |
| `prepare` | The profile meets the recipe’s initial thresholds | Validate the configuration, verify the inference server and independently test actual model fit |

## 02 · Review the resource choices

The planner subtracts `reserve_mib` from available host RAM, flooring at zero. Both `min_free_mib` and `high_free_mib` apply to this remaining amount. At the higher threshold, known device types may use `context_high`. Unknown form factors use `laptop_threads` and `context_low`. The thread recommendation leaves one logical CPU free when more than one is available.

CPU is the fallback. CUDA is considered on Linux and Windows, ROCm on Linux and Metal on Apple Silicon. Discrete accelerators require explicit runtime evidence and at least `min_vram_mib` reported VRAM. Metal applies that minimum to the remaining shared memory without adding VRAM to RAM. The passive probe leaves GPU evidence unknown. Use only independently verified hardware values in imported profiles.

The generated configuration binds the Gateway to loopback, uses an environment reference for `OPENCLAW_GATEWAY_TOKEN`, and permits only the status tool. A separately provisioned OpenAI-compatible local server must expose `device-local` at `http://127.0.0.1:8080/v1`. The backend and thread count in the plan are recommendations for that server. No weights, credentials, channels or shell commands are embedded.

## 03 · Audit or reproduce

The plan includes SHA-256 digests of the canonical profile and recipe JSON. Only the flat plan is eligible for [SSH staging](../transport/README.md). This is a capacity screen. Device-specific model loading, latency, accuracy and resource peaks require independent measurement.

```sh
python3 -B -m unittest planner.test_planner
```

Tests use synthetic inputs, including missing evidence, memory boundaries and 24 platform combinations. They do not supply a default recipe for deployment.
