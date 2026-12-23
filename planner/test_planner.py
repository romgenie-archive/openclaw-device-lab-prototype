"""Fixture cases only. No model or OpenClaw process is started."""
import copy
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from planner import build, validate_recipe
from transport.protocol import encode, plan_bytes


# Synthetic test inputs are deliberately separate from any agent-authored recipe.
RECIPE = dict(workload="local-inference", reserve_mib=2048, min_free_mib=4096,
              laptop_threads=3, desktop_threads=8, server_threads=20,
              context_low=4096, context_high=8192, high_free_mib=12288,
              min_vram_mib=6144, enabled_backends=["cuda", "metal", "rocm", "cpu"])
PROFILE = dict(os="linux", arch="x86_64", form="desktop", cores=12, ram_mib=32768,
               free_mib=16384, accelerator="unknown", vram_mib=None)


class CompilerChecks(unittest.TestCase):
    def plan(self, **changes):
        result = build(dict(PROFILE, **changes), RECIPE)
        self.assertEqual(set(result), {"plan", "config"})
        plan = result["plan"]
        plan_bytes(plan)
        self.assertEqual(result["config"] is not None, plan["decision"] == "prepare")
        if result["config"] is None:
            self.assertEqual((plan["backend"], plan["threads"], plan["context_tokens"]),
                             ("none", 0, 0))
        return plan

    def test_no_mutation_reproducible(self):
        profile, recipe = copy.deepcopy(PROFILE), copy.deepcopy(RECIPE)
        first = build(profile, recipe)
        self.assertEqual((profile, recipe), (PROFILE, RECIPE))
        second = build(dict(reversed(list(profile.items()))), recipe)
        self.assertEqual(first, second)
        for name, obj in (("profile", profile), ("recipe", recipe)):
            self.assertEqual(first["plan"][name + "_sha256"],
                             hashlib.sha256(encode(obj)).hexdigest())

    def test_supported_combinations(self):
        for os_name, arch, form in itertools.product(
            ("linux", "macos", "windows"), ("arm64", "x86_64"),
            ("desktop", "laptop", "server", "unknown"),
        ):
            p = self.plan(os=os_name, arch=arch, form=form)
            self.assertEqual((p["decision"], p["backend"]), ("prepare", "cpu"))
            self.assertEqual(p["threads"], {"desktop": 8, "laptop": 3, "unknown": 3,
                                            "server": 11}[form])
            self.assertEqual(p["context_tokens"], 4096 if form == "unknown" else 8192)

    def test_unknowns_and_contradictions(self):
        for changes in ({"os": "unknown"}, {"arch": "unknown"}, {"cores": None},
                        {"free_mib": None}, {"ram_mib": None}, {"free_mib": 32769}):
            self.assertEqual(self.plan(**changes)["decision"], "inspect")
        for changes in ({"cores": True}, {"free_mib": -1}, {"ram_mib": 1.0},
                        {"vram_mib": False}, {"form": "vm"}, {"id": "secret"}):
            with self.assertRaises(ValueError):
                build(dict(PROFILE, **changes), RECIPE)

    def test_effective_limits(self):
        self.assertEqual(self.plan(cores=1)["threads"], 1)
        self.assertEqual(self.plan(cores=4)["threads"], 3)
        for free, decision, context in ((0, "defer", 0), (6143, "defer", 0),
                                        (6144, "prepare", 4096), (14335, "prepare", 4096),
                                        (14336, "prepare", 8192)):
            p = self.plan(free_mib=free)
            self.assertEqual((p["decision"], p["context_tokens"]), (decision, context))
            self.assertEqual(p["usable_mib"], max(free - 2048, 0))

    def test_low_context_cannot_start_session(self):
        r = build(dict(PROFILE, free_mib=8000), dict(RECIPE, context_low=2048))
        self.assertEqual((r["plan"]["decision"], r["config"]), ("defer", None))

    def test_gpu_requires_consistent_evidence(self):
        for os_name, arch, acc, vram, expected in (
            ("linux", "arm64", "cuda", 8192, "cuda"),
            ("windows", "x86_64", "cuda", 6144, "cuda"),
            ("windows", "x86_64", "cuda", 6143, "cpu"),
            ("linux", "x86_64", "cuda", None, "cpu"),
            ("linux", "x86_64", "rocm", 8192, "rocm"),
            ("macos", "arm64", "metal", None, "metal"),
            ("macos", "x86_64", "metal", 8192, "cpu"),
            ("macos", "arm64", "cuda", 16384, "cpu"),
            ("windows", "x86_64", "rocm", 8192, "cpu"),
            ("linux", "x86_64", "unknown", 16384, "cpu"),
        ):
            p = self.plan(os=os_name, arch=arch, accelerator=acc, vram_mib=vram)
            self.assertEqual(p["backend"], expected)
        p = self.plan(os="macos", arch="arm64", accelerator="metal", vram_mib=16384,
                      free_mib=7000)
        self.assertEqual((p["backend"], p["usable_mib"]), ("cpu", 4952))
        disabled = build(dict(PROFILE, accelerator="cuda", vram_mib=8192),
                         dict(RECIPE, enabled_backends=["cpu"]))
        self.assertEqual(disabled["plan"]["backend"], "cpu")

    def test_reject_bad_recipe(self):
        for key in RECIPE:
            bad = RECIPE.copy()
            del bad[key]
            with self.assertRaises(ValueError):
                validate_recipe(bad)
        for changes in ({"host": "example"}, {"laptop_threads": True}, {"desktop_threads": 13},
                        {"context_low": 4096.0}, {"server_threads": 33}, {"reserve_mib": 1023},
                        {"context_high": 1}, {"min_free_mib": 12289}, {"high_free_mib": 12287},
                        {"min_vram_mib": 0}, {"workload": "execute"}, {"enabled_backends": "cpu"},
                        {"enabled_backends": ["cpu", "cpu"]}, {"enabled_backends": ["cuda"]},
                        {"enabled_backends": ["cpu", {}]}, {"enabled_backends": ["cpu", "shell"]}):
            with self.assertRaises(ValueError):
                validate_recipe(dict(RECIPE, **changes))

    def test_secret_free_profile(self):
        cfg = build(PROFILE, RECIPE)["config"]
        self.assertEqual(cfg["gateway"]["bind"], "loopback")
        self.assertEqual(cfg["gateway"]["auth"]["token"],
                         dict(source="env", provider="lab", id="OPENCLAW_GATEWAY_TOKEN"))
        self.assertEqual(cfg["tools"]["allow"], ["session_status"])
        self.assertFalse(cfg["cron"]["enabled"])
        self.assertNotIn("channels", cfg)
        provider = cfg["models"]["providers"]["device"]
        self.assertEqual(provider["baseUrl"], "http://127.0.0.1:8080/v1")
        self.assertNotIn("apiKey", provider)
        self.assertEqual(provider["models"][0]["contextWindow"], 8192)
        self.assertEqual(cfg["agents"]["defaults"]["model"],
                         dict(primary="device/device-local", fallbacks=[]))


class ExportChecks(unittest.TestCase):
    def test_cli_outputs_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="device lab ") as directory:
            root = Path(directory)
            recipe, profile = root / "recipe.json", root / "profile.json"
            out = root / "staging"
            recipe.write_bytes(encode(RECIPE))
            profile.write_bytes(encode(PROFILE))
            argv = [sys.executable, "-IB", str(Path(__file__).with_name("configure.py").resolve()),
                    "--recipe", str(recipe), "--profile", str(profile), "--out", str(out)]

            def run():
                return subprocess.run(argv, cwd=root, capture_output=True, timeout=5)

            r = run()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout), json.loads((out / "plan.json").read_bytes()))
            cfg = (out / "openclaw.json").read_bytes()
            self.assertEqual(json.loads(cfg), build(PROFILE, RECIPE)["config"])
            self.assertNotEqual(run().returncode, 0)
            self.assertEqual(cfg, (out / "openclaw.json").read_bytes())
            argv[-1] = str(root / "inspect")
            profile.write_bytes(encode(dict(PROFILE, cores=None)))
            self.assertEqual(run().returncode, 0)
            self.assertEqual([f.name for f in Path(argv[-1]).iterdir()], ["plan.json"])
            argv[-1] = str(root / "bad")
            recipe.write_bytes(b'{"workload":"invalid",' + encode(RECIPE)[1:])
            self.assertNotEqual(run().returncode, 0)
            self.assertFalse(Path(argv[-1]).exists())


if __name__ == "__main__":
    unittest.main()
