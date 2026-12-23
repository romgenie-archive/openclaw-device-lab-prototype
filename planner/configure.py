"""CompleteTech LLC · Write a new offline staging directory for one device."""
import argparse
import json
from pathlib import Path
import sys

# Running as an isolated script (-I) removes the checkout from sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from planner import build
from probe import inspect_device
from transport.protocol import decode, MAX_BYTES


def load(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular JSON file")
    with path.open("rb") as f:
        return decode(f.read(MAX_BYTES + 1))


def write_bundle(directory, result):
    directory.mkdir(mode=0o700, exist_ok=False)
    written = []
    try:
        for key, name in (("plan", "plan.json"), ("config", "openclaw.json")):
            if result[key] is None:
                continue
            dest = directory / name
            with dest.open("x", encoding="utf-8", newline="\n") as f:
                written.append(dest)
                json.dump(result[key], f, indent=2, sort_keys=True, allow_nan=False)
                f.write("\n")
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        directory.rmdir()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", required=True, type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--profile", type=Path)
    source.add_argument("--detect", action="store_true")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        profile = inspect_device() if args.detect else load(args.profile)
        result = build(profile, load(args.recipe))
        write_bundle(args.out, result)
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result["plan"], sort_keys=True))


if __name__ == "__main__":
    main()
