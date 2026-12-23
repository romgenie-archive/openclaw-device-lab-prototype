# CompleteTech LLC · OpenClaw Device Lab

**Innovation at Every Integration**

The lab answers a practical question before installation. Given a device profile, can OpenClaw prepare a configuration and verify that its plan survives a lost SSH connection?

[Open the full-size diagram](architecture.svg) · [Read the Mermaid sequence](architecture.mmd)

![The OpenClaw Gateway calls five tools to read a guarded catalog, check a denied write, compile profiles, stage a plan and verify its receipt after reconnecting.](architecture.svg)

## Two inputs

1. **Agent.** The [Gateway profile](../controller/profile.py) requests OpenAI GPT-6.3 Astra at Max effort through a local adapter. A [scripted replay](../controller/workflow.py) exercises the same tools without fresh model decisions.
2. **Device.** A [fixture](../examples/target.json) or an operator’s [read-only Linux SSH probe](../scripts/inspect-over-ssh.sh) supplies eight fields. The physical computer’s login stays outside OpenClaw. The lab starts a separate, disposable SSH target with those observations.

## Five calls on an eligible target

| Step | OpenClaw tool | Evidence the controller checks |
| --- | --- | --- |
| 01 | `device_inventory` | NVIDIA OpenShell allows `GET /v1/devices`. The returned catalog matches the expected input, including the SSH target. |
| 02 | `inventory_guard` | A fixed test `PUT` to the same endpoint receives HTTP 403. A second read yields the same digest. The OpenShell decisions and the mock server’s request log confirm that no write reached it. |
| 03 | `build_device_setup` | The compiler checks the recipe, decides whether to inspect, defer or prepare each device, and runs OpenClaw configuration validation on distinct eligible profiles. An ineligible SSH target stops here. |
| 04 | `stage_device_setup` | The controller checks the build digest, confirms the device inventory is unchanged and verifies the target is empty. The SSH target stores an inert plan and returns its SHA-256 digest. |
| 05 | `verify_reconnect` | The controller stops the lab SSH service, observes a failed connection, restarts the service and compares the stored plan, receipt and inventory. It sends no second staging request. |

With [optional SSH validation](REMOTE.md), the operator process can also return a checked CLI result for the exact generated configuration from the physical host. This separate connection uses an ephemeral profile. The service restart in step 05 is always confined to the sandbox.

The [OpenShell policy](../security/policy.yaml) governs the mock HTTPS catalog. The [SSH server](../transport/server.py) separately limits operations to inventory, plan staging and status. The [controller](../controller/operations.py) checks their results in order. A matching receipt proves the staged data survived that service restart. A physical reboot, installation and model performance each need their own evidence.

## Redraw the sequence

The SVG is a typeset edition of the Mermaid sequence. The table above supplies the same information for screen readers and narrow displays. To check an edit with Mermaid CLI 11.17.1, render a preview outside the project. On Lighthouse, prefix the command with `ct-ci run --`.

```sh
mmdc -i docs/architecture.mmd -o "$HOME/Device-Lab-preview.svg" -b '#0F172A'
```

Compare the five names and their order with the [plugin manifest](../plugin/openclaw.plugin.json) before updating both editions.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
