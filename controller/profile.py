"""A sealed model route with five tools. The broker supplies only process-lifetime credentials."""

import json
from pathlib import Path

MODEL = "gpt-6.3-astra"
REPLAY_MODEL = "scripted-device-replay"
EFFORT = "max"
ROLE = "device-architect"
TOOLS = json.loads((Path(__file__).resolve().parents[1] / "plugin/openclaw.plugin.json").read_bytes())[
    "contracts"
]["tools"]


def config(replay=False):
    custom = "lab-replay" if replay else "lab-astra"
    model = REPLAY_MODEL if replay else MODEL
    return {
        "gateway": {
            "mode": "local",
            "bind": "loopback",
            "port": 19243,
            "auth": {
                "mode": "token",
                "token": {"source": "env", "provider": "env", "id": "OPENCLAW_GATEWAY_TOKEN"},
            },
        },
        "secrets": {
            "providers": {
                "env": {"source": "env", "allowlist": ["OPENCLAW_GATEWAY_TOKEN", "LAB_MODEL_TICKET"]}
            }
        },
        "models": {
            "mode": "replace",
            "providers": {
                custom: {
                    "baseUrl": "http://127.0.0.1:19244/v1",
                    "api": "openai-completions",
                    "apiKey": {"source": "env", "provider": "env", "id": "LAB_MODEL_TICKET"},
                    "timeoutSeconds": 360,
                    "models": [
                        {
                            "id": model,
                            "name": "Scripted replay" if replay else "GPT-6.3 Astra via Device Lab adapter",
                            "reasoning": True,
                            "contextWindow": 65536,
                            "maxTokens": 4096,
                            "compat": {
                                "supportsReasoningEffort": True,
                                "supportedReasoningEfforts": ["max"],
                                "defaultThinkingLevel": "max",
                                "thinkingLevels": ["max"],
                                "supportsDeveloperRole": False,
                                "supportsStore": False,
                                "supportsTools": True,
                                "supportsStrictMode": False,
                            },
                        }
                    ],
                }
            },
        },
        "agents": {
            "ownership": "explicit",
            "defaults": {
                "systemAgent": {"agentId": ROLE},
                "workspace": "/profile/workspace",
                "model": {"primary": custom + "/" + model, "fallbacks": []},
                "skipBootstrap": True,
                "contextInjection": "never",
                "skills": [],
                "thinkingDefault": EFFORT,
                "timeoutSeconds": 840,
                "startupContext": {"enabled": False},
            },
            "entries": {
                ROLE: {
                    "name": "Device Architect",
                    "workspace": "/profile/workspace",
                    "skills": [],
                    "newSessionPermissionMode": "read-only",
                }
            },
        },
        "skills": {"allowBundled": [], "load": {"watch": False}},
        "tools": {"allow": TOOLS, "toolSearch": False, "codeMode": False},
        "plugins": {
            "enabled": True,
            "allow": ["device-lab"],
            "load": {"paths": ["/app/plugin"]},
            "slots": {"memory": "none"},
            "entries": {"device-lab": {"enabled": True}},
        },
    }
