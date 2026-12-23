# CompleteTech LLC · OpenClaw Device Lab support

**Innovation at Every Integration**

Before retrying, keep the original run folder private and identify the first check that failed. The [numbered run record](docs/RUNS.md) shows what the default sandbox should produce.

## 01 · Find the next check

| Symptom | Next step |
| --- | --- |
| The controller will not start | Check the [Linux prerequisites](docs/INSTALL.md), especially unprivileged Bubblewrap support and the pinned Node version. Leave host security settings intact. |
| The planner returns `inspect` | Check the [eight input fields](probe/README.md) for missing or inconsistent values. Unknown acceleration alone can still allow a CPU plan. |
| The planner returns `defer` | Compare free memory after the reserve with the [recipe](examples/recipe.json). Check the minimum context size as well. |
| A bridge session waits for a reply | Check that the external responder is available. For a repeatable run without model access, use the [scripted replay](docs/RUNBOOK.md). |
| The test write returns HTTP 403 | This is expected. Confirm both reads returned identical data and the origin recorded zero writes. A timeout alone cannot establish a policy denial. |
| A receipt or digest differs | Stop. Compare the fixture and recipe against the original inputs and [verify the saved evidence](docs/RUNBOOK.md). Keep the original record unchanged. |
| Physical SSH validation fails | Review the [trusted alias and runtime requirements](docs/REMOTE.md). Keep the sandbox restart separate from any physical device operation. |

## 02 · Report a reproducible problem

Search [existing issues](https://github.com/CompleteTech-Hackathon-Submissions/openclaw-device-lab/issues) first. Use the [issue forms](https://github.com/CompleteTech-Hackathon-Submissions/openclaw-device-lab/issues/new/choose) to report a bug, investigate compatibility or propose an improvement. Include the software revision, a synthetic example, the first failed step and the expected result.

Keep device names, addresses, personal information, account details, credentials, prompts, logs and run folders out of issues and attachments.

## 03 · Handle sensitive findings

Follow the [security reporting guide](SECURITY.md). If you suspect a vulnerability or an exposed credential, stop the affected workflow and contact a repository maintainer through an established private channel. Share a brief description of the affected component and impact. Leave out the credential itself. Keep exploit details out of issues and pull requests.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
