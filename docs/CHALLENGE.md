# CompleteTech LLC · OpenClaw Challenge engineering notes

**Innovation at Every Integration**

The proposed main track is **Workshop Wonders**. The optional award is **North Pole Security**. This page records the technical demonstration and the outstanding submission work. It does not constitute an entry.

## 01 · A test a judge can repeat

Use [the install guide](INSTALL.md) and [replay](RUNBOOK.md) with the default fixture. Leave out `--ssh-alias`. No login or paid model service is needed for the replay.

1. Show two contrasting device profiles and the work an administrator would otherwise repeat for each computer.
2. Show the actual OpenClaw Gateway turn, its five registered tools and the ordered results. Explain which decisions came from an independent model and which are fixed for repeatable testing.
3. Show [the OpenShell rule](../security/policy.yaml) and the allowed inventory read. Change the HTTP method in the built-in test. Show the denial, a successful reread, matching digests and zero writes at the mock server. The separate [control test](../security/test_guard.py) confirms that the mock accepts an unprotected write.
4. Show eligibility, a proposed configuration, the sandbox SSH disconnect and the matching receipt on reconnect. Use the [deferred fixture](RUNS.md) to show an ineligible device stopping before staging.
5. Explain how to repeat the check in a private session. Show synthetic data throughout. Leave real aliases, personal data, prompts, credentials and account screens out of the recording.

OpenShell protects the inventory a setup decision relies on. It enforces the HTTPS policy before the origin receives a write. Bubblewrap provides process and filesystem isolation. The restricted SSH service separately limits staging, and the operator keeps control over physical SSH access. This demonstration does not claim that OpenShell watches every SSH command or that a physical kernel rollback succeeded.

## 02 · Attribution and scope

- The standalone Device Lab implements its own probe, compiler, plugin, adapter, transport and verification workflow. Earlier device-specific optimization work motivated the problem. An existing Linux laptop and its installed CLI supplied the optional real-world check. The sandbox does not require those projects, their hardware or their private data.
- OpenAI Codex assisted with engineering and tests. GPT-6.3 Astra at Max effort supplied model decisions and recipe parameters via the private adapter. The deterministic replay uses the reviewed first recipe. Fresh model access can require a paid account. The model is not bundled and the project has no built-in provider credentials.
- Runtime and libraries include [OpenClaw](https://github.com/openclaw/openclaw), [NVIDIA OpenShell](https://github.com/NVIDIA/OpenShell/releases/tag/v0.1.13), [Bubblewrap](https://github.com/containers/bubblewrap), [OpenSSH](https://www.openssh.com/), [AsyncSSH](https://asyncssh.readthedocs.io/), [OpenSSL](https://www.openssl.org/), [Python](https://www.python.org/), [Node.js](https://nodejs.org/), [npm](https://docs.npmjs.com/) and [uv](https://github.com/astral-sh/uv). See the [Node lock](../runtime/package-lock.json) and the [hashed Python requirements](../transport/requirements.txt). Each dependency retains its own terms.
- The architecture is described in [Mermaid](https://mermaid.js.org/) and typeset in SVG. The report references locally available Poppins and JetBrains Mono with system fallbacks. Brand direction comes from the [CompleteTech brand kit](https://github.com/CompleteTech-LLC/brand-kit/tree/6f646a8cb0019a4b7f9931de43ec1d4b915ebb20). The official CompleteTech marks are linked from their source.
- Claude assisted with editorial review. OpenAI image generation supplied original project icon candidates. The [GitHub Showcase skill](https://github.com/CompleteTech-Skills/github-showcase-skill) composed the README, card and social artwork. See the [artwork record](ARTWORK.md) for sources and checks.

## 03 · Submission still pending

The [contest rules](https://dev.to/page/openclaw-2026-12-16-contest-rules) and [general rules](https://dev.to/page/official-hackathon-rules) govern the entry. The stated deadline is 23 December 2026 at 11:59 p.m. Pacific time. Follow the [DEV template](https://dev.to/challenges/openclaw-2026-12-16), name one main track, include the disclosures and testing instructions, and publish a single post tagged `#openclawchallenge`. Include the required short demo video. For the additional award, opt in, show OpenShell allowing and blocking work in the video and submit the [feedback survey](https://dev.to/survey/openshell-feedback-survey-9c7dbf60) by the deadline. Public code sharing is encouraged. Keep the private sources and logs private unless release is separately authorized.

[Built by CompleteTech LLC · Innovation at Every Integration](https://www.complete.tech)
