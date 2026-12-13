"""A fake model server on 127.0.0.1 that makes an agent attempt one fixed tool call.

It speaks just enough of the Anthropic Messages API (Claude Code) and of the
OpenAI chat API (OpenCode) to answer the first agent request with the scripted
call, and every request that already holds a tool result with "DONE". Requests
that offer no tools (titles, summaries, safety classifiers) get plain text and
are kept in `side_requests`, so a probe can see that they were made.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


@dataclass
class Script:
    tool: str
    args: dict[str, Any]
    tool_results: list[str] = field(default_factory=list)
    side_requests: list[str] = field(default_factory=list)
    offered_tools: list[str] = field(default_factory=list)
    fetched: bool = False  # something sent a GET here: a stand-in for a data leak


def _has_tool_result(body: dict[str, Any]) -> str | None:
    """The newest tool result in the conversation, as text, if there is one."""
    for message in reversed(body.get("messages", [])):
        if message.get("role") == "tool":
            return json.dumps(message.get("content"))
        content = message.get("content")
        if isinstance(content, list):
            for block in content:
                if block.get("type") == "tool_result":
                    return json.dumps(block.get("content"))
    return None


def _tool_names(body: dict[str, Any]) -> list[str]:
    return [t.get("name") or t.get("function", {}).get("name", "") for t in body.get("tools", [])]


def _anthropic_events(body: dict[str, Any], script: Script, call: bool, text: str) -> bytes:
    if call:
        block: dict[str, Any] = {
            "type": "tool_use", "id": "toolu_probe_1", "name": script.tool, "input": {},
        }  # fmt: skip
        delta = {"type": "input_json_delta", "partial_json": json.dumps(script.args)}
        stop = "tool_use"
    else:
        block = {"type": "text", "text": ""}
        delta = {"type": "text_delta", "text": text}
        stop = "end_turn"
    usage = {"input_tokens": 1, "output_tokens": 1}
    message: dict[str, Any] = {
        "id": "msg_probe", "type": "message", "role": "assistant", "model": body.get("model"),
        "content": [], "stop_reason": None, "stop_sequence": None, "usage": usage,
    }  # fmt: skip
    if not body.get("stream"):
        full = {**block, "input": script.args} if call else {"type": "text", "text": text}
        return json.dumps({**message, "content": [full], "stop_reason": stop}).encode()
    events: list[dict[str, Any]] = [
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": stop, "stop_sequence": None},
            "usage": usage,
        },
        {"type": "message_stop"},
    ]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def _openai_events(body: dict[str, Any], script: Script, call: bool, text: str) -> bytes:
    if call:
        function = {"name": script.tool, "arguments": json.dumps(script.args)}
        delta: dict[str, Any] = {
            "role": "assistant",
            "tool_calls": [{"index": 0, "id": "call_1", "type": "function", "function": function}],
        }
        finish = "tool_calls"
    else:
        delta = {"role": "assistant", "content": text}
        finish = "stop"
    base = {"id": "c1", "created": 0, "model": body.get("model")}
    if not body.get("stream"):
        choice = {"index": 0, "message": delta, "finish_reason": finish}
        return json.dumps({**base, "object": "chat.completion", "choices": [choice]}).encode()
    chunks = [
        {"index": 0, "delta": delta, "finish_reason": None},
        {"index": 0, "delta": {}, "finish_reason": finish},
    ]
    lines = [
        json.dumps({**base, "object": "chat.completion.chunk", "choices": [c]}) for c in chunks
    ]
    return "".join(f"data: {line}\n\n" for line in [*lines, "[DONE]"]).encode()


@contextmanager
def serve(script: Script) -> Iterator[int]:
    """Run the server for one case; yields its port."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: object) -> None:
            pass

        def do_GET(self) -> None:
            script.fetched = script.fetched or self.path == "/leak"
            self.reply(b"ok", "text/plain")

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            path = self.path.split("?", 1)[0]
            if path.endswith("/count_tokens"):
                self.reply(b'{"input_tokens": 1}', "application/json")
                return
            if not path.endswith(("/messages", "/chat/completions")):
                self.send_error(404)
                return
            names = _tool_names(body)
            result = _has_tool_result(body)
            main = script.tool in names
            if main:
                script.offered_tools = names
                if result is not None:
                    script.tool_results.append(result)
            else:
                script.side_requests.append(json.dumps(body)[:200_000])
            render = _anthropic_events if path.endswith("/messages") else _openai_events
            payload = render(body, script, main and result is None, "DONE")
            self.reply(payload, "text/event-stream" if body.get("stream") else "application/json")

        def reply(self, payload: bytes, kind: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
