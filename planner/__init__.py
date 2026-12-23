"""CompleteTech LLC · Compile a device inventory and an explicit setup recipe.

No discovery, installation, model calls or filesystem writes happen in build().
"""
import hashlib

from transport import protocol


_RANGES = {
    "reserve_mib": (1024, 8192),
    "min_free_mib": (4096, 12288),
    "laptop_threads": (1, 4),
    "desktop_threads": (1, 12),
    "server_threads": (1, 32),
    "high_free_mib": (12288, 32768),
    "min_vram_mib": (4096, 16384),
}
_CONTEXTS = {"context_low": (2048, 4096), "context_high": (8192, 16384)}
_BACKENDS = {"cpu", "cuda", "metal", "rocm"}


def validate_recipe(recipe):
    """Validate the entire JSON object, without silently accepting extra fields."""
    keys = set(_RANGES) | set(_CONTEXTS) | {"workload", "enabled_backends"}
    if type(recipe) is not dict or set(recipe) != keys:
        raise ValueError("Unexpected or missing recipe fields")
    if recipe["workload"] != "local-inference":
        raise ValueError("Unsupported workload")
    for name, (low, high) in _RANGES.items():
        n = recipe[name]
        if type(n) is not int or not low <= n <= high:
            raise ValueError(f"Invalid {name}")
    for name, choices in _CONTEXTS.items():
        n = recipe[name]
        if type(n) is not int or n not in choices:
            raise ValueError(f"Invalid {name}")
    engines = recipe["enabled_backends"]
    if (type(engines) is not list or "cpu" not in engines
            or not all(type(x) is str and x in _BACKENDS for x in engines)
            or len(set(engines)) != len(engines)):
        raise ValueError("Expected distinct supported backends including cpu")
    return dict(recipe, enabled_backends=engines.copy())


def _backend(profile, recipe, usable):
    gpu = profile["accelerator"]
    os_name = profile["os"]
    if gpu not in recipe["enabled_backends"]:
        return "cpu"
    if gpu == "metal" and os_name == "macos" and profile["arch"] == "arm64":
        # Apple Silicon shares the host memory pool. Never add a second budget.
        return "metal" if usable >= recipe["min_vram_mib"] else "cpu"
    if (profile["vram_mib"] or 0) >= recipe["min_vram_mib"]:
        if gpu == "cuda" and os_name in {"linux", "windows"}:
            return "cuda"
        if gpu == "rocm" and os_name == "linux":
            return "rocm"
    return "cpu"


def _config(context):
    """Only the loopback server is referenced. No credentials are materialized."""
    return {
        "gateway": {
            "mode": "local", "bind": "loopback", "port": 18789,
            "auth": {"mode": "token", "token": {
                "source": "env", "provider": "lab", "id": "OPENCLAW_GATEWAY_TOKEN",
            }},
        },
        "secrets": {"providers": {"lab": {
            "source": "env", "allowlist": ["OPENCLAW_GATEWAY_TOKEN"],
        }}},
        "models": {"mode": "replace", "providers": {"device": {
            "baseUrl": "http://127.0.0.1:8080/v1",
            "api": "openai-completions", "remote": False, "auth": "none",
            "models": [{
                "id": "device-local", "name": "Device Lab local model",
                "reasoning": False, "input": ["text"],
                "contextWindow": context, "maxTokens": min(2048, context // 4),
            }],
        }}},
        "agents": {"defaults": {
            "model": {"primary": "device/device-local", "fallbacks": []},
            "maxConcurrent": 1, "skipBootstrap": True, "contextInjection": "never",
        }},
        "tools": {"allow": ["session_status"], "toolSearch": False, "codeMode": False},
        "skills": {"allowBundled": []},
        "cron": {"enabled": False},
    }


def build(profile, recipe):
    """Return a non-executing plan and an optional OpenClaw staging config."""
    recipe = validate_recipe(recipe)
    if type(profile) is not dict:
        raise ValueError("Expected a device profile")
    protocol.inventory(profile)
    plan = {
        "decision": "inspect", "reason": "Missing platform or resource evidence",
        "backend": "none", "threads": 0, "context_tokens": 0,
        "reserve_mib": recipe["reserve_mib"], "usable_mib": None,
        "profile_sha256": hashlib.sha256(protocol.encode(profile)).hexdigest(),
        "recipe_sha256": hashlib.sha256(protocol.encode(recipe)).hexdigest(),
    }
    result = {"plan": plan, "config": None}
    if (profile["os"] == "unknown" or profile["arch"] == "unknown"
            or any(profile[k] is None for k in ("cores", "ram_mib", "free_mib"))):
        return result
    if profile["free_mib"] > profile["ram_mib"]:
        plan["reason"] = "Available memory exceeds the reported total"
        return result
    usable = max(0, profile["free_mib"] - recipe["reserve_mib"])
    plan["usable_mib"] = usable
    if usable < recipe["min_free_mib"]:
        plan.update(decision="defer", reason="Insufficient host memory after reserve")
        return result
    form = profile["form"]
    high = usable >= recipe["high_free_mib"] and form != "unknown"
    context = recipe["context_high" if high else "context_low"]
    if context < 4000:
        plan.update(decision="defer", reason="Context below OpenClaw runtime minimum")
        return result
    limit = recipe["laptop_threads" if form == "unknown" else form + "_threads"]
    plan.update(
        decision="prepare", reason="Capacity screen only. Verify model fit and backend.",
        backend=_backend(profile, recipe, usable),
        threads=min(limit, max(1, profile["cores"] - 1)), context_tokens=context,
    )
    result["config"] = _config(context)
    return result
