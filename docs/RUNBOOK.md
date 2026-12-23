# CompleteTech LLC · Run and verify Device Lab

**Innovation at Every Integration**

## 01 · Choose an operation

Start in the project root on a [prepared Linux controller](INSTALL.md). Use a private directory, a non-root account and a reviewed checkout. On Lighthouse, run `df -h /home` before long checks, retain at least 100 GB free and prefix each local check or run with `ct-ci run --`.

| Operation | Source of decisions | Network |
| --- | --- | --- |
| `check` | Validate the installed Gateway, profile and SSH target. No agent message. | Isolated loopback. |
| `replay` | OpenClaw executes a scripted provider's decisions with the fixed reference recipe. | Isolated loopback by default. |
| `bridge` | A fresh model receives the goal and tool results and chooses its own recipe. | The same disconnected lab exchanges narrow request files with an operator-provided model adapter. |
| Optional `--ssh-alias` | An operator, outside OpenClaw, selects one already trusted Linux machine. | An outside process may make one read-only observation and one temporary config check. See [SSH checks](REMOTE.md). |

Use `--target /absolute/path/to/profile.json` for a reviewed [eight-field observation](../probe/README.md) instead of the default fixture. The launcher rejects a simultaneous alias and profile. Never paste a login, a key, private case data or a host address into an agent message.

## 02 · Reproduce the default result

```bash
lab="$HOME/.local/share/openclaw-device-lab"
python3 -IB scripts/lab.py replay --lab "$lab"
```

The launcher prints `Private run` followed by the folder. The first fresh submission gets `OC-001`. Each later attempt, including a retry, gets a new number. Health checks use a separate sequence. The launcher allocates the folder before submitting, writes the operator text and keeps incomplete attempts. Preserve the folders so their numbers stay reserved. The low-level `--run` option lets a test select an explicit unused directory outside Git.

Set `run` to the printed path. The following digest applies only to the default unmodified fixture. For any other run, retain the digest printed at the end of that turn in a separate trusted record.

```bash
run="$lab/output/OC-001"
proof=ed9e7028f425fed5594bdb123faec5f6ed8772716e15dd2af5515cbdb28bd0c5
python3 -IB scripts/verify-run.py "$run" --sha256 "$proof"
python3 -IB scripts/report.py "$run" --sha256 "$proof" --out "$run/report.html"
```

The verifier regenerates the recipe outcomes, compares each configuration, checks the OpenShell event order and matches the staged plan receipt. Bridge runs also require the ordered tool requests and responses. Without `--sha256` the verifier checks internal consistency only. A digest cannot establish model identity or prove a device benchmark.

## 03 · Ask for a new recipe

Save one UTF-8 operator goal of 10 to 7,000 bytes in a private file outside Git. Describe the desired device mix, inventory safeguards, resource limits and allowed sandbox staging. Be clear about stopping before any installation. Do not include secrets. Start the bridge only when an independent responder is available.

```bash
python3 -IB scripts/lab.py bridge --lab "$lab" --message-file "$HOME/device-goal.txt"
```

The fresh `device-architect` session requests `gpt-6.3-astra` at `max` with no fallback. The project exposes an OpenAI-compatible loopback adapter. It does not include a hosted model account, an API key, a personal login or a persistent inference endpoint. In the recorded model runs, an independent Codex agent selected with that model and reasoning setting supplied the decisions outside the container. Starting the command alone will wait for a responder.

The adapter receives numbered files in the printed folder. The goal, exact tool schemas and completed results are available in `request-01.json` and subsequent requests. For each request the responder must atomically publish `response-01.json` and subsequent responses in turn. The only valid shapes are `{"name":"device_inventory","args":{}}` for a selected tool with its actual arguments or `{"reply":"…"}` for the final response. Every tool call goes back through OpenClaw. The controller checks order and exact arguments, enforces the resource envelope and refuses a changed digest. There is a 240-second responder deadline per request and an 820-second agent deadline. Stop on `STOP`. The Gateway and target never receive the operator's SSH identity. No paid service is needed for deterministic replay.

## 04 · Inspect outcomes and recover

The local server alias `device-local` in an exported configuration is a placeholder for a separately verified local inference endpoint at `127.0.0.1:8080/v1`. The chosen thread count and backend live in `plan.json`. They do not configure an engine by themselves. Only the rendered profile's schema is checked. No model is downloaded, no engine starts and no persistent services change.

Interrupt with Ctrl+C. Retain the numbered folder as incomplete if verification failed. A new run creates new keys, namespaces and an empty target. A controlled restart inside a successful run uses the same lab keys and the staged plan, observes a refused connection, then checks the original receipt without writing it again. There is no automatic retry on a physical computer. Neither a sandbox restart nor a saved receipt proves recovery from a failed physical boot.

## 05 · Check the components independently

```bash
python3 -B -m unittest probe.test_detect planner.test_planner controller.test_workflow controller.test_evidence controller.test_operator
bash security/tests.sh "$lab/deps/openshell"
bash transport/tests.sh "$lab/deps/ssh"
```

Keep the raw run private. For a demonstration use a synthetic replay and review the generated HTML before sharing. Never upload a run directory.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
