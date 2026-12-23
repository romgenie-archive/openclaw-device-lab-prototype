"""Narrow OpenAI-compatible transport for private, auditable model turns."""

import hmac
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from security.guard import protect
from transport.protocol import decode, encode

from .containers import RESULT
from .operations import Operations, fingerprint, require
from .profile import EFFORT, MODEL, REPLAY_MODEL, ROLE, TOOLS

EXAMPLES = Path("/app/examples")
REPLAY = (
    "Replay the reviewed Device Lab recipe in this sandbox. Read the protected inventory, "
    "check a denied write, compile the setup, and for eligible targets stage the plan and "
    "verify its SSH receipt after a service restart. Do not install or activate anything."
)


def save(filename, value):
    pending = RESULT / (filename + ".pending")
    pending.write_bytes(encode(value))
    pending.replace(RESULT / filename)


def from_utf8(data, limit=16384):
    text = data.decode("utf8")
    return decode("".join(c if c.isascii() else json.dumps(c)[1:-1] for c in text).encode("ascii"), limit)


def decision(raw):
    require(type(raw) is dict, "Expected an object")
    if set(raw) == {"reply"}:
        require(isinstance(raw["reply"], str) and 0 < len(raw["reply"]) <= 4096, "Invalid response")
    else:
        require(
            set(raw) == {"name", "args"} and raw["name"] in TOOLS and type(raw["args"]) is dict,
            "Invalid tool selection",
        )
    return raw


def completion(selection, turn, model):
    msg = {"role": "assistant", "content": selection.get("reply")}
    if "name" in selection:
        msg["tool_calls"] = [
            {
                "id": f"call_lab_{turn}",
                "type": "function",
                "function": {"name": selection["name"], "arguments": encode(selection["args"]).decode()},
            }
        ]
    return {
        "id": f"chatcmpl-lab-{turn}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {"index": 0, "message": msg, "finish_reason": "tool_calls" if "tool_calls" in msg else "stop"}
        ],
    }


class Broker:
    def __init__(self, oc, operations, mode, prompt):
        self.oc, self.ops, self.mode, self.prompt = oc, operations, mode, prompt
        self.turn, self.pending, self.reply, self.failed = 0, None, None, False
        self.lock = threading.Lock()

    def choose(self, tools):
        if self.mode == "replay":
            if self.ops.complete:
                return {"reply": "Scripted replay complete. Review the receipt and any deferred plans."}
            name, args = TOOLS[len(self.ops.calls)], {}
            if name == "build_device_setup":
                args = decode((EXAMPLES / "recipe.json").read_bytes())
            if name == "stage_device_setup":
                args = {"build_sha256": self.ops.bundle_hash}
            return {"name": name, "args": args}
        save(
            f"request-{self.turn:02}.json",
            {
                "operator": self.prompt,
                "model": MODEL,
                "effort": EFFORT,
                "tools": tools,
                "progress": self.ops.calls,
            },
        )
        path = RESULT / f"response-{self.turn:02}.json"
        deadline = time.monotonic() + 240
        while not path.exists():
            require(time.monotonic() < deadline, "Model response timed out")
            time.sleep(0.1)
        require(path.is_file() and not path.is_symlink(), "Unsafe response file")
        return from_utf8(path.read_bytes())

    def respond(self, path, payload):
        with self.lock:
            require(not self.failed and not self.reply, "Closed turn")
            if path == "/tool":
                require(
                    self.pending is not None and encode(payload) == encode(self.pending),
                    "Unrequested or modified arguments",
                )
                self.pending = None
                return self.ops.call(payload["name"], payload["args"])
            advertised = [t["function"] for t in payload.get("tools", []) if t.get("type") == "function"]
            names = [t["name"] for t in advertised]
            if sorted(names) != sorted(TOOLS):
                print("Unexpected tool roster", names, flush=True)
                raise ValueError("Tool roster mismatch")
            require(
                payload["model"] == (REPLAY_MODEL if self.mode == "replay" else MODEL), "Model mismatch"
            )
            effort = payload.get("reasoning_effort")
            require(effort == EFFORT, f"Unexpected reasoning setting {effort!r}")

            def contains_goal(content):
                if isinstance(content, str):
                    return self.prompt in content
                if isinstance(content, list):
                    return any(
                        self.prompt in block.get("text", "") for block in content if type(block) is dict
                    )
                return False

            require(
                any(
                    m.get("role") == "user" and contains_goal(m.get("content")) for m in payload["messages"]
                ),
                "Missing operator goal",
            )
            require(
                self.pending is None and self.turn == len(self.ops.calls) and self.turn < 7,
                "Unexpected retry or unresolved call",
            )
            self.turn += 1
            selected = decision(self.choose(advertised))
            if "reply" in selected:
                self.reply = selected["reply"]
            else:
                self.pending = selected
            return completion(selected, self.turn, payload["model"])


def handler(broker):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            routes = {"/tool": "LAB_TOOL_TICKET", "/v1/chat/completions": "LAB_MODEL_TICKET"}
            if self.path not in routes:
                return self.send_error(404)
            token = broker.oc.secrets[routes[self.path]]
            if not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + token):
                print("Refused unauthenticated request", self.path, flush=True)
                return self.send_error(403)
            try:
                limit = 256 * 1024
                length = int(self.headers.get("Content-Length", "0"))
                require(0 < length <= limit, "Invalid message size")
                self.connection.settimeout(10)
                data = from_utf8(self.rfile.read(length), limit)
                result = encode(broker.respond(self.path, data))
            except Exception as exc:
                broker.failed = True
                print("Stopped", self.path, type(exc).__name__, str(exc)[:360], flush=True)
                return self.send_error(400)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(result)))
            self.end_headers()
            self.wfile.write(result)

    return Handler


def verify_history(history, ops, reply):
    """Verify the exact interleaved calls, returns and final response from this session."""
    require(history and history[0]["role"] == "user", "Missing opening user request")
    seen, pending, count, answer = set(), None, 0, None
    for position, msg in enumerate(history):
        role = msg["role"]
        require(answer is None, "Evidence after final reply")
        if role == "user":
            require(position == 0, "Unexpected user turn")
        elif role == "assistant":
            require(pending is None, "Missing native result")
            for part in msg["content"]:
                if part["type"] == "toolCall":
                    require(
                        count < len(ops.calls) and pending is None and answer is None,
                        "Unexpected native call",
                    )
                    call = ops.calls[count]
                    pending = part["id"]
                    require(
                        isinstance(pending, str)
                        and pending
                        and pending not in seen
                        and part["name"] == call["name"]
                        and encode(part["arguments"]) == encode(call["args"]),
                        "Native tool and broker disagree",
                    )
                    seen.add(pending)
                elif part["type"] == "text" and part["text"].strip():
                    require(
                        count == len(ops.calls) and answer is None and pending is None,
                        "Premature final reply",
                    )
                    answer = part["text"].strip()
        elif role == "toolResult":
            require(
                pending and msg["toolCallId"] == pending and not msg.get("isError"),
                "Missing, unordered or failed native tool",
            )
            call = ops.calls[count]
            require(
                len(msg["content"]) == 1 and msg["toolName"] == call["name"], "Unexpected native result"
            )
            result = from_utf8(msg["content"][0]["text"].encode(), limit=65536)
            require(encode(result) == encode(call["result"]), "Native result differs")
            pending, count = None, count + 1
        else:
            raise ValueError("Unexpected role")
    require(
        pending is None and count == len(ops.calls) and answer == reply.strip(),
        "Incomplete or inconsistent history",
    )


def run(oc, target, profile, mode, remote=False):
    prompt = (RESULT / "operator.txt").read_text().strip()
    require(mode == "bridge" or prompt == REPLAY, "Unexpected replay message")
    catalog = {"ssh-target": profile, **decode((EXAMPLES / "devices.json").read_bytes())}
    with protect(
        Path("/tmp"),
        Path("/openshell/openshell-supervisor"),
        Path("/openshell/sandbox-policy.rego"),
        catalog,
    ) as guard:
        ops = Operations(oc, target, guard, catalog, RESULT, remote=remote)
        broker = Broker(oc, ops, mode, prompt)
        with ThreadingHTTPServer(("127.0.0.1", 19244), handler(broker)) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                session = oc.rpc("sessions.create", agentId=ROLE)["key"]
                oc.cli(
                    "agent",
                    "--session-key",
                    session,
                    "--message",
                    prompt,
                    "--thinking",
                    EFFORT,
                    "--timeout",
                    "820",
                    "--json",
                    timeout=870,
                )
                history = oc.rpc("chat.history", sessionKey=session)["messages"]
                print("Observed message roles", [m["role"] for m in history], flush=True)
                require(ops.complete and broker.reply and not broker.failed, "No verified completion")
                verify_history(history, ops, broker.reply)
                evidence = {
                    "format": 1,
                    "gateway": "2026.12.17",
                    "mode": mode,
                    "role": ROLE,
                    "provider": "scripted" if mode == "replay" else "private-file-adapter",
                    "model_requested": MODEL if mode == "bridge" else None,
                    "effort_requested": EFFORT if mode == "bridge" else None,
                    "calls": ops.calls,
                    "gateway_history_verified": True,
                    "receipt": ops.receipt,
                    "openshell": guard.verify(),
                    "response": broker.reply,
                    "input_sha256": fingerprint(prompt),
                }
                save("evidence.json", evidence)
                print("Verified OpenClaw turn", mode, fingerprint(evidence), flush=True)
            finally:
                (RESULT / "STOP").touch()
                server.shutdown()
