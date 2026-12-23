# CompleteTech LLC · OpenClaw Device Lab

**Innovation at Every Integration**

A device administrator needs to know which setup fits a computer before installing anything. Device Lab starts with a small inventory, keeps the evidence separate from the agent and records an inspectable setup plan.

The [capability probe](probe/README.md) reads only eight fields. It leaves unavailable information unknown. The [runtime manifest](runtime/package.json) pins OpenClaw 2026.12.17 and Node 24.24.0 separately from any existing user installation.

## First check

Run the probe on a computer you administer. It does not upload results. The tests use mock platform data.

```sh
python3 -IB probe/detect.py
python3 -B -m unittest probe.test_detect
```

On Lighthouse, prefix local checks with `ct-ci run --`.

[Change history](CHANGELOG.md)

[www.complete.tech](https://www.complete.tech) · @CompleteTechLLC · 1-844-TECH-WIN

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
