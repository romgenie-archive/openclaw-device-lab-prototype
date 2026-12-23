"""CompleteTech LLC · Public capability contract with synthetic platform readings."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from probe import detect, inspect_device

MIB = detect.MIB
FIELDS = {"os", "arch", "form", "cores", "ram_mib", "free_mib", "accelerator", "vram_mib"}


class DeviceChecks(unittest.TestCase):
    def linux(self, overrides=None):
        inputs = {
            "/proc/meminfo": "MemTotal: 16777216 kB\nMemAvailable: 12582912 kB\nSwapFree: 8388608 kB",
            "/proc/self/cgroup": "0::/fleet/client",
            "/sys/class/dmi/id/chassis_type": "10",
            "/sys/fs/cgroup/cgroup.controllers": "cpu memory",
            "/sys/fs/cgroup/fleet/cgroup.controllers": "cpu memory",
            "/sys/fs/cgroup/fleet/client/cgroup.controllers": "",
            "/sys/fs/cgroup/fleet/cpu.max": "350000 100000",
            "/sys/fs/cgroup/fleet/client/cpu.max": "max 100000",
            "/sys/fs/cgroup/fleet/memory.max": str(8192 * MIB),
            "/sys/fs/cgroup/fleet/memory.current": str(7000 * MIB),
            "/sys/fs/cgroup/fleet/client/memory.max": str(4096 * MIB),
            "/sys/fs/cgroup/fleet/client/memory.current": str(1000 * MIB),
        }
        inputs.update(overrides or {})
        with (
            patch.object(detect.sys, "platform", "linux"),
            patch.object(detect.os, "uname", return_value=SimpleNamespace(machine="aarch64"), create=True),
            patch.object(detect.os, "cpu_count", return_value=16),
            patch.object(detect.os, "sched_getaffinity", return_value={0, 1, 2, 3}, create=True),
            patch.object(detect, "_text", side_effect=lambda path: inputs.get(str(path))),
        ):
            return inspect_device()

    def test_nested_limits_and_exact_contract(self):
        self.assertEqual(self.linux(), {
            "os": "linux", "arch": "arm64", "form": "laptop", "cores": 3,
            "ram_mib": 4096, "free_mib": 1192, "accelerator": "unknown", "vram_mib": None,
        })

    def test_per_process_affinity_and_host_counts(self):
        profile = self.linux({"/proc/self/cgroup": "0::/", "/sys/class/dmi/id/chassis_type": "23"})
        self.assertEqual(profile["form"], "server")
        self.assertEqual(profile["cores"], 4)
        self.assertEqual(profile["ram_mib"], 16384)
        self.assertEqual(profile["free_mib"], 12288)

    def test_subcore_and_full_memory(self):
        profile = self.linux({
            "/sys/class/dmi/id/chassis_type": "3",
            "/sys/fs/cgroup/fleet/client/cpu.max": "50000 100000",
            "/sys/fs/cgroup/fleet/client/memory.current": str(5000 * MIB),
        })
        self.assertEqual(profile["form"], "desktop")
        self.assertEqual(profile["cores"], 1)
        self.assertEqual(profile["free_mib"], 0)

    def test_missing_counters_remain_unknown(self):
        profile = self.linux({
            "/sys/fs/cgroup/fleet/memory.current": None,
            "/sys/class/dmi/id/chassis_type": "not a chassis",
        })
        self.assertIsNone(profile["free_mib"])
        self.assertEqual(profile["form"], "unknown")
        self.assertIsNone(self.linux({"/proc/meminfo": "MemFree: 8 kB"})["free_mib"])

    def test_opaque_legacy_or_invalid_cgroup(self):
        for membership in (None, "2:memory:/user", "0::/../../bad", "0::/unseen"):
            profile = self.linux({"/proc/self/cgroup": membership})
            for field in ("cores", "ram_mib", "free_mib"):
                self.assertIsNone(profile[field])

    def test_macos_uses_native_free_pages(self):
        def counter(name, buf, *_):
            buf._obj.value = {b"hw.memsize": 16384 * MIB, b"hw.pagesize": 16384,
                              b"hw.optional.arm64": 1}[name]
            return 0

        def stats(port, flavor, buf, count):
            self.assertEqual(flavor, 4)
            buf[0] = 64000
            return 0

        lib = SimpleNamespace(sysctlbyname=counter, host_statistics64=stats, mach_host_self=lambda: 1)
        with patch.object(detect.sys, "platform", "darwin"), patch.object(detect.c, "CDLL", return_value=lib):
            profile = inspect_device()
        self.assertEqual((profile["os"], profile["arch"]), ("macos", "arm64"))
        self.assertEqual(profile["free_mib"], 1000)
        self.assertEqual(profile["ram_mib"], 16384)
        self.assertIsNone(profile["vram_mib"])
        self.assertEqual(profile["accelerator"], "unknown")

    def test_windows_platform_roles_and_memory(self):
        def fill(info):
            info._obj[0] = 9

        def memory(data):
            data._obj.sizes[0] = 32768 * MIB
            data._obj.sizes[1] = 19000 * MIB
            return 1

        kernel = SimpleNamespace(GetNativeSystemInfo=fill, GlobalMemoryStatusEx=memory)
        for role, form in ((1, "desktop"), (2, "laptop"), (4, "server"), (0, "unknown")):
            lib = SimpleNamespace(kernel32=kernel,
                                  powrprof=SimpleNamespace(PowerDeterminePlatformRoleEx=lambda _: role))
            with (
                patch.object(detect.sys, "platform", "win32"),
                patch.object(detect.c, "windll", lib, create=True),
            ):
                profile = inspect_device()
            self.assertEqual((profile["os"], profile["arch"], profile["form"]), ("windows", "x86_64", form))
            self.assertEqual((profile["ram_mib"], profile["free_mib"]), (32768, 19000))

    def test_unsupported_platform_fails_closed(self):
        with patch.object(detect.sys, "platform", "other"):
            profile = inspect_device()
        self.assertEqual(set(profile), FIELDS)
        self.assertEqual(set(profile.values()), {"unknown", None})

    def test_missing_native_library(self):
        with patch.object(detect.sys, "platform", "darwin"), patch.object(detect.c, "CDLL", side_effect=OSError):
            profile = inspect_device()
        self.assertEqual(profile["os"], "macos")
        self.assertIsNone(profile["ram_mib"])

    def test_unreadable_telemetry(self):
        with patch.object(Path, "read_text", side_effect=PermissionError):
            self.assertIsNone(detect._text("/proc/meminfo"))


if __name__ == "__main__":
    unittest.main()
