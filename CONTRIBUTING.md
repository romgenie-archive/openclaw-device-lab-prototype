# CompleteTech LLC · Contributing to OpenClaw Device Lab

**Innovation at Every Integration**

A useful change gives an operator a decision they can reproduce and a clear reason to trust it. Start with a synthetic profile from [the examples](examples/) and show the smallest case that needs a different result.

## 01 · Choose the right test

| Change | Check both sides of the decision |
| --- | --- |
| Probe or planner | Compare a profile at a memory threshold with one just below it. Keep unavailable measurements unknown. |
| Gateway or plugin | Verify the order, arguments and results of tool calls. Reject a missing call or changed argument. |
| OpenShell policy | Confirm the two reads agree, the test write receives HTTP 403 and the origin records zero writes. |
| SSH transport | Verify the original receipt after a sandbox service restart. Check that an ineligible target never reaches staging. |
| Evidence or HTML report | Verify the original digest, reject a changed record and inspect the result for private data. |

## 02 · Run the checks

Use the [triage guide](docs/TRIAGE.md) to connect a reproducible example to the affected component.

Use a topic branch. From the repository root, run the portable checks with Python 3.11 or newer. On Lighthouse, prefix local checks with `ct-ci run --` and check `df -h /home` before long jobs. Keep at least 100 GB free.

```bash
python3 -B -m unittest probe.test_detect planner.test_planner \
  controller.test_workflow controller.test_evidence controller.test_operator
node --check plugin/index.mjs
```

For integration changes, use a [prepared Linux controller](docs/INSTALL.md) and a synthetic target. These checks use a private lab and require no physical SSH login.

```bash
lab="$HOME/.local/share/openclaw-device-lab"
bash security/tests.sh "$lab/deps/openshell"
bash transport/tests.sh "$lab/deps/ssh"
python3 -IB scripts/lab.py replay --lab "$lab"
```

Follow the [runbook](docs/RUNBOOK.md) to verify the printed digest. Compare with the [reference results](docs/RUNS.md) only when the inputs match. If a change intentionally alters a reference result, explain why and provide the new synthetic test.

## 03 · Send a focused pull request

Review the staged diff, sign the commit and describe the operator-visible change. Include the test revision, outcomes, omitted checks and the expected behavior when evidence is missing. Distinguish a simulated profile, a validated configuration and a measured workload.

Keep run directories, credentials, prompts, transcripts, machine identifiers and real device records outside Git. For sensitive findings, follow [the private reporting guidance](SECURITY.md).

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
