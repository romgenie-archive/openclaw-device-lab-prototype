# CompleteTech LLC · Security reporting

**Innovation at Every Integration**

## Report privately

Stop the affected run. Contact a repository maintainer through an established private channel. The [CompleteTech website](https://www.complete.tech) can help you request a private contact if you do not already have one.

Include the revision, the affected component, what access you expected, what happened and whether a synthetic example reproduces it. Leave out hostnames, account identities, SSH material, prompts, responses, credentials and run folders. Keep disclosure details out of issues and pull requests, including those labeled `type:security`.

## Know which check failed

| Boundary | Expected behavior | When to stop |
| --- | --- | --- |
| Inventory | [NVIDIA OpenShell](security/policy.yaml) permits the catalog read. | The fixed write reaches the origin, or the two inventory digests differ. |
| Agent | [The plugin](plugin/index.mjs) exposes five operations. | A request contains an unrecognized argument, destination or command. |
| Sandbox | [The SSH target](transport/server.py) accepts inventory, stage and status operations. | The host key, original plan or stored receipt changes. |
| Optional remote check | [The operator](controller/operator.py) rebuilds the approved configuration before validating it. | The request, digest, CLI identity or loaded path differs. |
| Evidence | [The verifier](scripts/verify-run.py) compares the run against a separately retained digest. | An event is missing, reordered or inconsistent with the plan. |

Keep the original evidence private. A new run gets a new number. Use the [synthetic replay](docs/RUNBOOK.md) for routine debugging.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
