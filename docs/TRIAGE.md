# CompleteTech LLC · Issue triage

**Innovation at Every Integration**

[Open an issue](https://github.com/CompleteTech-Hackathon-Submissions/openclaw-device-lab/issues/new/choose) · [Browse all labels](https://github.com/CompleteTech-Hackathon-Submissions/openclaw-device-lab/labels) · [Label definitions and colors](../.github/labels.json) · [Report privately](../SECURITY.md)

## 01 · Start with one question

Which result would make you close the issue? Describe that result using a synthetic profile. Keep actual device details, logs and private report content off the issue.

| Example | Suggested labels | Closing check |
| --- | --- | --- |
| A low-memory input still stages a plan | `type:bug` · `area:planner` · `evidence:replay` | Three tool calls, no configuration for the target and no staging receipt. |
| A policy check counts a timeout as a denied write | `type:bug` · `area:openshell` · `evidence:integrity` | Verify the explicit HTTP 403, ordered policy events and zero writes at the origin. |
| A Windows fixture reports too little RAM | `type:research` · `platform:windows` · `area:inventory` | A minimal fixture distinguishes missing memory from exhausted memory. |
| Report filters lose keyboard focus | `type:accessibility` · `area:reports` | Keyboard users can switch filters, open a result and return to the same control. |

## 02 · Narrow the queue

The three forms apply a type and `status:needs-triage`. Update the status as work advances. Choose components, platform and backend only when they affect the decision.

| Group | Scope |
| --- | --- |
| `type:` | Bug, feature, documentation, maintenance, security hardening, research, question or accessibility |
| `status:` | Needs triage, ready, blocked, needs review or deferred |
| `priority:` | P0 for an immediate blocker, P1 for a major blocker, P2 for planned work or P3 for lower-impact work |
| `area:` | Gateway, plugin, model bridge, inventory, planner, config, OpenShell, sandbox, SSH, reconnect, remote check, install, reports or CI |
| `platform:` and `backend:` | Linux, macOS or Windows, with CPU, CUDA, Metal or ROCm when known |
| `evidence:` | Scripted replay, model decision, physical device check, evidence integrity or privacy |
| `challenge:` | Workshop Wonders, North Pole Security, demo or DEV post |
| `resolution:` | Duplicate, invalid or declined items. Link the original decision when relevant. |

`good first issue`, `help wanted` and `dependencies` retain their familiar GitHub meanings. A platform label describes the reported case. It does not certify device support.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
