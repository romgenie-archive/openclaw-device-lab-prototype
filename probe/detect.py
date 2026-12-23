"""CompleteTech LLC · Report resource ceilings without loading a GPU runtime."""
import ctypes as c
import json
import os
from pathlib import Path
import sys

MIB = 1 << 20
CGROUP = Path("/sys/fs/cgroup")


def _text(path):
    try:
        return Path(path).read_text(encoding="ascii").strip()
    except (OSError, UnicodeError, ValueError):
        return None


def _number(value):
    try:
        number = int(value)
        return number if number >= 0 else None
    except (TypeError, ValueError):
        return None


def _minimum(*values):
    return min((n for n in values if n is not None), default=None)


def _linux_form():
    kind = _number(_text("/sys/class/dmi/id/chassis_type"))
    if kind in (8, 9, 10, 14, 31, 32):
        return "laptop"
    if kind in (3, 4, 6, 7, 13, 15, 35):
        return "desktop"
    if kind in (17, 23, 25, 28):
        return "server"
    return "unknown"


def _linux():
    """Clamp host observations by affinity and every visible cgroup v2 limit."""
    counters = {}
    for line in (_text("/proc/meminfo") or "").splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[0] in ("MemTotal:", "MemAvailable:") and fields[2] == "kB":
            kib = _number(fields[1])
            if kib is not None:
                counters[fields[0]] = kib * 1024
    ram = counters.get("MemTotal:")
    available = counters.get("MemAvailable:")
    cores = os.cpu_count()
    try:
        cores = _minimum(cores, len(os.sched_getaffinity(0)))
    except (AttributeError, OSError):
        pass

    # Join path components only below the fixed cgroup hierarchy. A namespace
    # can expose a delegated cgroup as its root, hiding host ancestors.
    membership = _text("/proc/self/cgroup") or ""
    line = next((s for s in membership.splitlines() if s.startswith("0::/")), None)
    if line is None or _text(CGROUP / "cgroup.controllers") is None:
        # Do not expose host totals as effective limits inside an opaque container.
        return _linux_form(), None, None, None
    parts = Path(line[3:]).parts[1:]
    if ".." in parts:
        return _linux_form(), None, None, None
    group = CGROUP
    for part in ("", *parts):
        group = group / part
        if _text(group / "cgroup.controllers") is None:
            return _linux_form(), None, None, None
        quota = (_text(group / "cpu.max") or "").split()
        if quota and quota[0] != "max":
            if len(quota) != 2 or not _number(quota[0]) or not _number(quota[1]):
                cores = None
            elif cores is not None:
                # Round fractional CPU time down. One worker is the minimum.
                cores = min(cores, max(1, int(quota[0]) // int(quota[1])))
        cap = _text(group / "memory.max")
        if cap is not None and cap != "max":
            limit = _number(cap)
            current = _number(_text(group / "memory.current"))
            if limit is None:
                return _linux_form(), cores, None, None
            if ram is not None:
                ram = min(ram, limit)
            if current is None:
                available = None
            elif available is not None:
                available = min(available, max(0, limit - current))
    return _linux_form(), cores, ram, available


def _darwin():
    """Use scalar sysctl values and the VM free-page count, never swap."""
    system = c.CDLL(None)

    def counter(name, kind):
        value = kind()
        size = c.c_size_t(c.sizeof(value))
        if system.sysctlbyname(name, c.byref(value), c.byref(size), None, 0) == 0:
            return value.value
        return None

    arch = "arm64" if counter(b"hw.optional.arm64", c.c_uint32) else os.uname().machine
    total = counter(b"hw.memsize", c.c_uint64)
    stats = (c.c_uint32 * 256)()
    count = c.c_uint32(len(stats))
    available = None
    # HOST_VM_INFO64 = 4. Its leading field is free_count.
    if system.host_statistics64(system.mach_host_self(), 4, stats, c.byref(count)) == 0 and count.value:
        page = counter(b"hw.pagesize", c.c_uint64)
        if page:
            available = stats[0] * page
    return arch, "unknown", os.cpu_count(), total, available


def _windows():
    """Use GetNativeSystemInfo and GlobalMemoryStatusEx without invoking a shell."""
    kernel = c.windll.kernel32
    info = (c.c_uint16 * 64)()
    kernel.GetNativeSystemInfo(c.byref(info))
    arch = {9: "x86_64", 12: "arm64"}.get(info[0], "unknown")
    # MEMORYSTATUSEX contains two DWORDs and seven ULONGLONG counters.
    class Memory(c.Structure):
        _fields_ = [("length", c.c_uint32), ("load", c.c_uint32), ("sizes", c.c_uint64 * 7)]

    status = Memory()
    status.length = c.sizeof(status)
    total, available = None, None
    if kernel.GlobalMemoryStatusEx(c.byref(status)):
        total, available = status.sizes[0], status.sizes[1]
    try:
        role = c.windll.powrprof.PowerDeterminePlatformRoleEx(2)
    except (OSError, AttributeError):
        role = 0
    form = {1: "desktop", 2: "laptop", 3: "desktop", 4: "server", 5: "server", 7: "server"}
    return arch, form.get(role, "unknown"), os.cpu_count(), total, available


def inspect_device():
    """Return exactly eight public fields. Unknown is never accelerator evidence."""
    name = {"linux": "linux", "darwin": "macos", "win32": "windows"}.get(sys.platform, "unknown")
    arch, form, cores, total, available = "unknown", "unknown", None, None, None
    try:
        if name == "linux":
            arch = os.uname().machine
            form, cores, total, available = _linux()
        elif name == "windows":
            arch, form, cores, total, available = _windows()
        elif name == "macos":
            arch, form, cores, total, available = _darwin()
    except (OSError, AttributeError, ValueError):
        pass

    def mib(value):
        return value // MIB if value is not None and value >= 0 else None

    aliases = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}
    if total is not None and available is not None:
        available = min(available, total)
    return {"os": name, "arch": aliases.get(arch.lower(), "unknown"), "form": form,
            "cores": cores if cores and cores > 0 else None, "ram_mib": mib(total),
            "free_mib": mib(available), "accelerator": "unknown", "vram_mib": None}


if __name__ == "__main__":
    print(json.dumps(inspect_device(), sort_keys=True, separators=(",", ":")))
