#!/usr/bin/env python3
"""CompleteTech LLC · Build one offline HTML report from a verified run."""

import argparse
import os
import runpy
import sys
from html import escape
from pathlib import Path
from string import Template

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
LABELS = {
    "ssh-target": "SSH target",
    "windows-workstation": "Windows workstation",
    "apple-laptop": "Apple laptop",
    "amd-desktop": "AMD desktop",
    "arm-server": "ARM server",
    "small-gpu": "Small GPU",
    "light-laptop": "Lightweight laptop",
    "unknown-device": "Unknown device",
}
BACKENDS = {"cpu": "CPU", "cuda": "CUDA", "metal": "Metal", "rocm": "ROCm", "none": "—"}


def row(tag, case, recipe):
    status = case["decision"]
    context = case["context_tokens"]
    backend = BACKENDS[case["backend"]]
    if status == "prepare":
        unit = "thread" if case["threads"] == 1 else "threads"
        fields = f"{backend} · {context:,} tokens · {case['threads']} {unit}"
        detail = "Check the model weights, cache, runtime memory and actual backend before loading."
        if backend == "CPU":
            detail = "The recipe selects CPU when no eligible accelerator is verified. " + detail
        elif backend == "Metal":
            detail = "Metal shares the host memory budget. " + detail
    else:
        fields = "No configuration"
        detail = escape(case["reason"].rstrip(".")) + "."
    label = LABELS[tag]
    source = "Target profile" if tag == "ssh-target" else "Example"
    return f"""<details class="case" data-state="{status}">
<summary><span>{label}</span><span class="status">{status.title()}</span>
<span class="spec">{fields}</span>
<meter aria-label="Planned context for {label}" min="0" max="{recipe["context_high"]}" value="{context}"></meter>
</summary><p><b>{source}.</b> {detail}</p></details>"""


def render(report, data):
    calls = data["calls"]
    build = calls[2]
    recipe = build["args"]
    cases = build["result"]["cases"]
    if cases.keys() != LABELS.keys():
        raise ValueError("Review new profiles before rendering")
    counts = {s: sum(c["decision"] == s for c in cases.values()) for s in ("prepare", "defer", "inspect")}
    checked = calls[-1]["result"].get("ssh_validation")
    remote = (
        "The operator’s SSH check validated the exact configuration in a temporary profile. "
        "The live profile stayed untouched."
        if checked
        else "This run contains no remote configuration validation."
    )
    if report["receipt"]:
        title = "The plan survived a disconnect."
        stage = (
            "The lab SSH service stopped. The first connection failed as expected. "
            "After restart, the plan and its receipt matched. No changes were reapplied. "
            "Only the sandbox service restarted."
        )
    else:
        title = "Staging stopped at the capacity check."
        stage = "The SSH target was ineligible. The lab skipped staging and the service restart."
        if cases["ssh-target"]["decision"] == "inspect":
            title = "The target needs inspection."
    bridge = report["mode"] == "bridge"
    mode = "Model bridge" if bridge else "Scripted replay"
    model = (
        "The adapter requested GPT-6.3 Astra at Max effort. The record cannot independently prove provider identity."
        if bridge
        else "A fixed response sequence exercised the Gateway and its tools. No fresh model decision was required."
    )
    return Template((DOCS / "report-template.html").read_text(encoding="utf-8")).substitute(
        mode=mode,
        model=model,
        title=title,
        stage=stage,
        remote=remote,
        count=len(cases),
        calls=report["calls"],
        configs=report["unique_configs"],
        **counts,
        rows="\n".join(row(tag, cases[tag], recipe) for tag in LABELS),
        reserve=f"{recipe['reserve_mib']:,}",
        minimum=f"{recipe['min_free_mib']:,}",
        upper=f"{recipe['context_high']:,}",
        architecture=(DOCS / "architecture.svg").read_text(encoding="utf-8"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--sha256", required=True, help="Separately retained Gateway digest")
    parser.add_argument("--out", type=Path, required=True, help="New .html file")
    args = parser.parse_args()
    if args.out.suffix.lower() != ".html":
        parser.error("Choose a new HTML file.")
    verifier = runpy.run_path(str(HERE / "verify-run.py"))
    try:
        with verifier["folder"](args.run) as fd:
            report = verifier["check_run"](fd, args.sha256)
            data = verifier["load"](fd, "evidence.json")
            verifier["same"](verifier["sha"](data), report["sha256"])
            page = render(report, data)
    except (OSError, ValueError, TypeError, KeyError, IndexError, RecursionError):
        sys.exit("Unverified run or unsupported report data. No report written.")
    os.umask(0o077)
    with args.out.open("x", encoding="utf-8", newline="\n") as output:
        output.write(page)
    print("Verified report written. Review before sharing.")


if __name__ == "__main__":
    main()
