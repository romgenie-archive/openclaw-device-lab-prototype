# CompleteTech LLC · Read-only capability probe

**Innovation at Every Integration**

Run from the project root with Python 3.10 or newer. The CLI prints one JSON object. The module also exports `from probe import inspect_device`.

```sh
python3 -IB probe/detect.py
python3 -B -m unittest probe.test_detect
```

Use `ct-ci run --` before each command on Lighthouse. The probe uses only the Python standard library. It opens no network connections, executes no external commands and reads no credentials.

| Field | Meaning |
| --- | --- |
| `os` | Linux, macOS and Windows report `linux`, `macos` and `windows`. Other platforms report `unknown`. |
| `arch` | `x86_64`, `arm64` or `unknown`. |
| `form` | `laptop`, `desktop`, `server` or `unknown`. Linux reports the chassis class when visible. Windows uses the platform role. macOS keeps this field unknown. |
| `cores` | Logical worker count. On Linux it includes process affinity and visible cgroup v2 CPU quotas. Fractional CPU shares round down to at least one worker. |
| `ram_mib` | Total physical RAM in MiB, bounded by visible Linux cgroup memory limits. |
| `free_mib` | Available host memory in MiB. Linux uses the smaller of available RAM and remaining cgroup headroom. Windows uses available physical memory. macOS counts free pages conservatively. Zero indicates exhaustion. |
| `accelerator`, `vram_mib` | Always `unknown`, `null` for this passive probe. It never loads a GPU runtime or infers accelerator support from a vendor, architecture or shared memory size. |

Missing numeric evidence is `null`. An unreadable or unsupported cgroup hierarchy suppresses Linux CPU and memory totals. A container needs `/proc` and read-only visibility of its cgroup v2 hierarchy to provide these fields. Hidden ancestor limits and future memory pressure cannot be inferred. All readings are snapshots. A resource recommendation still needs independent admission at execution time.

The test suite uses synthetic operating system calls and counter values. It exercises nested limits, unknown devices and missing telemetry without claiming native Windows or macOS execution.
