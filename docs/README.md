# CompleteTech LLC · Device Lab guides

**Innovation at Every Integration**

[![OpenClaw Device Lab. Five tools, NVIDIA OpenShell and SSH.](images/card.svg)](../README.md)

## 01 · Choose a starting point

| I want to… | Open | Check the result |
| --- | --- | --- |
| Decide which settings to test | [Portable planner](../planner/README.md) | Read the capacity estimate and the reason for each setting. |
| Try the complete workflow | [Install](INSTALL.md) → [Run a replay](RUNBOOK.md) | Verify the numbered run against the [reference digest](RUNS.md). |
| See what OpenClaw actually does | [Five tool calls](DIAGRAM.md) → [Mermaid source](architecture.mmd) | Compare the two reads and the receipt after SSH reconnects. |
| Understand a refusal | [OpenShell policy](../security/policy.yaml) → [SSH controls](../transport/README.md) | Distinguish a denied inventory write from an SSH failure. |
| Check a physical Linux machine | [Remote validation](REMOTE.md) | Keep login details with the operator. The lab restarts only its own SSH service. |

## 02 · Follow one decision

Start with the [sample laptop](../examples/target.json). Follow it from the [inventory](../probe/README.md) through the [reference recipe](../examples/recipe.json) to the [verified replay](images/replay.png). Then use the [low-memory example](RUNS.md) and check that the agent stops before staging.

## 03 · Maintain the lab

[Support](../SUPPORT.md) · [Private reporting](../SECURITY.md) · [Issue triage](TRIAGE.md) · [Contribute](../CONTRIBUTING.md) · [Change log](../CHANGELOG.md)

[Challenge notes and credits](CHALLENGE.md) · [Artwork and provenance](ARTWORK.md)

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
