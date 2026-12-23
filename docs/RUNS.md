# CompleteTech LLC · Numbered run record

**Innovation at Every Integration**

These summaries cover the new Device Lab only. Each submission has a unique number, including failed and repeated messages. The earlier project used `OC-001` through `OC-005`. Exact operator messages, responses and private device observations stay outside Git. User requests 43–46 set the scope for this work.

## 01 · Submitted to OpenClaw on 23 December 2026 UTC

| Number | Decision source | Work and evidence |
| --- | --- | --- |
| OC-006 | Astra Max | Two verified calls. Inventory read and denial check passed. Validation stopped on conflicting state ownership before staging. Keep the failed attempt. |
| OC-007 | Astra Max | Fresh state for candidate validation. The agent authored the [reference recipe](../examples/recipe.json), invoked all five tools and confirmed the SSH receipt after restart. A separate operator check validated the generated config on Linux. |
| OC-008 | Scripted | First full default replay. Five native calls, two distinct configurations, verified receipt. |
| OC-009 | Astra Max | A new model session received the result of the optional physical SSH validation within the fifth tool call. The agent proposed four laptop threads. The reference recipe retains three. Neither count has a measured performance advantage. |
| OC-010 | Scripted | The separate replay provider identity reproduced the default digest. |
| OC-011 | Scripted | With the lightweight laptop as the SSH target, three calls led to deferral. No configuration for that target, no stage, no restart and no receipt. |
| OC-012 | Scripted | Automatic numbering and an independent check reproduced the original default digest. |

All completed turns matched their original canonical evidence digests. A digest comparison establishes consistency with a retained record. It cannot independently attest who supplied a model response. The two complete model sessions used fresh OpenAI GPT-6.3 Astra workers at Max effort via a local file adapter to Codex. No model decision was required for a scripted replay.

## 02 · Reproduce the checks

The deterministic [default target](../examples/target.json) has 15,872 MiB free. The [reference recipe](../examples/recipe.json) reserves 3,072 MiB and leaves 12,800 MiB for capacity screening. It selects a CPU trial, three threads and a 4,096-token context. The separate measured Linux laptop observation had enough available host RAM for an estimated 8,192-token profile. The CLI on that laptop accepted the configuration. An accelerator, model load and throughput remain unverified.

| Default replay evidence | Expected result |
| --- | --- |
| Native agent calls | 5, with ordered results checked against Gateway history |
| OpenShell decisions | Allowed GET, denied PUT with HTTP 403, allowed GET. Same content digest and zero origin writes. |
| Profile outcomes | 6 prepare, 1 defer, 1 inspect |
| Distinct configuration checks | 2 |
| Plan receipt | `0c0b4b5eeeb87aa8155b4d7ab98440e0b14ac31f3a9ce8995ac7cf157b970d91` |
| Evidence SHA-256 | `ed9e7028f425fed5594bdb123faec5f6ed8772716e15dd2af5515cbdb28bd0c5` |

Use [the runbook](RUNBOOK.md) for the default replay. To exercise the deferred case on the same prepared controller, set `lab` as in that guide. Use a fresh directory.

```bash
umask 077
python3 -IB -c 'import json,sys; print(json.dumps(json.load(sys.stdin)["light-laptop"]))' \
  < examples/devices.json > "$lab/low-memory-example.json"
python3 -IB scripts/lab.py replay --lab "$lab" --target "$lab/low-memory-example.json"
```

Verify using the printed folder and `5a3d16417bcece56a756d22f68ba422bb910944473ad61b80497ef576b331ada`. The low-memory case should never request remote validation.

## 03 · What to measure next

Hold the model revision, inference engine, context, CPU affinity, test tasks and background load fixed. Compare the two proposed laptop thread caps in paired trials on an independently authorized device. Count verified successful tasks per minute, latency and memory. Keep the current choice if the evidence is inconclusive. A rendered configuration alone cannot select a performance winner.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
