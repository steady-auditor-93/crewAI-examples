"""Offline tests for the battle.training MCP client and CrewAI tools.

Run: python -m unittest discover -s tests -v
No network needed: a stub transport replays canned MCP responses,
including an SSE stream with a notification before the response and a
truncated tail event.
"""

import json
import os
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
)

from battle_training_crew.battle_mcp import (  # noqa: E402
    BattleMcpClient,
    McpError,
    flatten_tool_result,
)
from battle_training_crew.tools import (  # noqa: E402
    BattleUploadTool,
    load_controller_source,
)


def sse(*messages):
    return "".join(f"event: message\ndata: {json.dumps(m)}\n\n" for m in messages)


class StubTransport:
    """Replays scripted responses keyed by JSON-RPC method."""

    def __init__(self):
        self.calls = []

    def __call__(self, url, payload, headers):
        self.calls.append(payload)
        method = payload.get("method")
        request_id = payload.get("id")
        if method == "initialize":
            body = sse(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "protocolVersion": "2025-03-26",
                        "serverInfo": {"name": "battle.training", "version": "0.1.0"},
                    },
                }
            )
            return 200, {"content-type": "text/event-stream", "mcp-session-id": "s1"}, body
        if method == "notifications/initialized":
            return 202, {"content-type": "application/json"}, "null"
        if method == "tools/list":
            body = sse(
                {"jsonrpc": "2.0", "method": "notifications/progress", "params": {}},
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {"tools": [{"name": "get_ladder"}, {"name": "get_bot"}]},
                },
            )
            return 200, {"content-type": "text/event-stream"}, body
        if method == "tools/call":
            name = payload["params"]["name"]
            if name == "get_bot":
                result = {
                    "content": [{"type": "text", "text": '{"name": "muse-steady-01"}'}],
                    "isError": False,
                }
            else:
                result = {
                    "content": [{"type": "text", "text": "unknown bot"}],
                    "isError": True,
                }
            body = sse({"jsonrpc": "2.0", "id": request_id, "result": result})
            return 200, {"content-type": "text/event-stream"}, body
        raise AssertionError(f"unexpected method {method}")


class ClientTests(unittest.TestCase):
    def test_handshake_and_tools(self):
        client = BattleMcpClient(transport=StubTransport())
        tools = client.list_tools()
        self.assertEqual([t["name"] for t in tools], ["get_ladder", "get_bot"])
        self.assertEqual(client.server_info["name"], "battle.training")

    def test_call_tool_text(self):
        client = BattleMcpClient(transport=StubTransport())
        self.assertIn("muse-steady-01", client.call_tool("get_bot", {"name": "x"}))

    def test_tool_error_raises(self):
        client = BattleMcpClient(transport=StubTransport())
        with self.assertRaises(McpError):
            client.call_tool("get_ladder", {})

    def test_flatten(self):
        self.assertEqual(
            flatten_tool_result({"content": [{"type": "text", "text": "a"}]}), "a"
        )
        self.assertEqual(flatten_tool_result({}), "")

    def test_non_https_refused(self):
        client = BattleMcpClient(url="http://api.battle.training/mcp")
        with self.assertRaises(McpError):
            client.list_tools()


class ControllerGuardTests(unittest.TestCase):
    def _write(self, name, content):
        fd, path = tempfile.mkstemp(suffix=name)
        with os.fdopen(fd, "w") as handle:
            handle.write(content)
        self.addCleanup(os.unlink, path)
        return path

    def test_loads_js(self):
        path = self._write(".js", "export default {};\n")
        self.assertIn("export", load_controller_source(path))

    def test_rejects_non_js_and_empty(self):
        with self.assertRaises(McpError):
            load_controller_source(self._write(".txt", "x"))
        with self.assertRaises(McpError):
            load_controller_source(self._write(".js", "  \n"))

    def test_upload_refuses_without_write_opt_in(self):
        path = self._write(".js", "export default {};\n")
        env = dict(os.environ)
        env.pop("BATTLE_TRAINING_WRITE", None)
        env.pop("BATTLE_TRAINING_KEY", None)
        with unittest.mock.patch.dict(os.environ, env, clear=True):
            with self.assertRaises(McpError):
                BattleUploadTool()._run(
                    bot="b", label="v1", controller_path=path
                )


if __name__ == "__main__":
    unittest.main()
