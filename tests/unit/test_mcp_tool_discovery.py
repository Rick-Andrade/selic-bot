
"""Unit tests for MCP client tool discovery."""

import sys
import unittest

from unittest.mock import Mock, patch

from selicbot.mcp.client import (
    MCPClient,
    DEFAULT_PROTOCOL_VERSION,
)

from selicbot.mcp.protocol import (
    create_response,
    create_error,
    RemoteRPCError,
)

from selicbot.mcp.exceptions import (
    ClientStateError,
    ToolDiscoveryError,
    UnsupportedCapabilityError,
    ClientToolNotFoundError,
)


def create_tool(name):
    return {
        "name": name,
        "description": f"Description of {name}",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    }


def initialize_result():
    return {
        "protocolVersion": DEFAULT_PROTOCOL_VERSION,
        "capabilities": {
            "tools": {
                "listChanged": False,
            }
        },
        "serverInfo": {
            "name": "test-server",
            "version": "1.0.0",
        },
    }


class TestMCPToolDiscovery(unittest.TestCase):

    def setUp(self):
        self.process_manager = Mock()
        self.transport = Mock()

        self.process_manager.is_running.return_value = True

        self.process_manager.get_transport.return_value = (
            self.transport
        )

        self.transport.receive.return_value = (
            create_response(
                1,
                initialize_result(),
            )
        )

        with patch(
            "selicbot.mcp.client.ProcessManager",
            return_value=self.process_manager,
        ):
            self.client = MCPClient(
                command=[
                    sys.executable,
                    "-m",
                    "selicbot.mcp",
                ]
            )

        self.addCleanup(self.client.close)

        self.tool_a = create_tool("tool_a")
        self.tool_b = create_tool("tool_b")

    def connect_client(self):
        self.client.connect()

        self.transport.reset_mock()

    def set_tools_response(
        self,
        tools,
        request_id=2,
    ):
        self.transport.receive.return_value = (
            create_response(
                request_id,
                {"tools": tools},
            )
        )

    def test_list_tools_success(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
            self.tool_b,
        ])

        tools = self.client.list_tools()

        self.assertEqual(
            tools,
            [self.tool_a, self.tool_b],
        )

        request = (
            self.transport.send.call_args.args[0]
        )

        self.assertEqual(
            request["method"],
            "tools/list",
        )

        self.assertEqual(request["id"], 2)

    def test_list_tools_before_connect(self):
        with self.assertRaises(ClientStateError):
            self.client.list_tools()

    def test_unsupported_tools_capability(self):
        result = initialize_result()
        result["capabilities"] = {}

        self.transport.receive.return_value = (
            create_response(1, result)
        )

        self.connect_client()

        with self.assertRaises(
            UnsupportedCapabilityError
        ):
            self.client.list_tools()

        self.transport.send.assert_not_called()

    def test_empty_catalog(self):
        self.connect_client()

        self.set_tools_response([])

        self.assertEqual(
            self.client.list_tools(),
            [],
        )

    def test_catalog_is_cached(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
        ])

        self.client.list_tools()

        self.client.list_tools()

        self.transport.send.assert_called_once()

    def test_empty_catalog_is_cached(self):
        self.connect_client()

        self.set_tools_response([])

        self.client.list_tools()
        self.client.list_tools()

        self.transport.send.assert_called_once()

    def test_refresh_catalog(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
        ])

        self.client.list_tools()

        self.set_tools_response(
            [self.tool_b],
            request_id=3,
        )

        tools = self.client.list_tools(
            refresh=True
        )

        self.assertEqual(
            tools,
            [self.tool_b],
        )

        self.assertEqual(
            self.transport.send.call_count,
            2,
        )

    def test_tools_property(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
        ])

        self.client.list_tools()

        self.assertEqual(
            self.client.tools,
            [self.tool_a],
        )

    def test_has_tool(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
        ])

        self.assertTrue(
            self.client.has_tool("tool_a")
        )

        self.assertFalse(
            self.client.has_tool("tool_b")
        )

        self.transport.send.assert_called_once()

    def test_get_tool(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
        ])

        self.assertEqual(
            self.client.get_tool("tool_a"),
            self.tool_a,
        )

    def test_get_unknown_tool(self):
        self.connect_client()

        self.set_tools_response([])

        with self.assertRaises(
            ClientToolNotFoundError
        ):
            self.client.get_tool("unknown")

    def test_missing_tools_field(self):
        self.connect_client()

        self.transport.receive.return_value = (
            create_response(2, {})
        )

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.client.list_tools()

    def test_invalid_tools_field(self):
        self.connect_client()

        self.set_tools_response({})

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.client.list_tools()

    def test_invalid_tool_definition(self):
        self.connect_client()

        self.set_tools_response([
            {"name": "invalid"},
        ])

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.client.list_tools()

    def test_remote_error(self):
        self.connect_client()

        self.transport.receive.return_value = (
            create_error(
                2,
                -32601,
                "Method not found",
            )
        )

        with self.assertRaises(RemoteRPCError):
            self.client.list_tools()

        self.assertTrue(
            self.client.is_ready()
        )

    def test_pagination(self):
        self.connect_client()

        responses = {
            2: {
                "tools": [self.tool_a],
                "nextCursor": "page-2",
            },
            3: {
                "tools": [self.tool_b],
            },
        }

        def simulate_response():
            request = (
                self.transport.send.call_args.args[0]
            )

            request_id = request["id"]

            return create_response(
                request_id,
                responses[request_id],
            )

        self.transport.receive.side_effect = (
            simulate_response
        )

        tools = self.client.list_tools()

        self.assertEqual(
            tools,
            [self.tool_a, self.tool_b],
        )

        second_request = (
            self.transport.send.call_args_list[1].args[0]
        )

        self.assertEqual(
            second_request["params"]["cursor"],
            "page-2",
        )

        self.assertEqual(
            self.transport.send.call_count,
            2,
        )

    def test_repeated_pagination_cursor(self):
        self.connect_client()

        def simulate_response():
            request = (
                self.transport.send.call_args.args[0]
            )

            return create_response(
                request["id"],
                {
                    "tools": [],
                    "nextCursor": "repeated",
                },
            )

        self.transport.receive.side_effect = (
            simulate_response
        )

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.client.list_tools()

    def test_invalid_cursor(self):
        self.connect_client()

        self.transport.receive.return_value = (
            create_response(
                2,
                {
                    "tools": [],
                    "nextCursor": 123,
                },
            )
        )

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.client.list_tools()

    def test_pagination_limit(self):
        self.connect_client()

        def simulate_response():
            request = (
                self.transport.send.call_args.args[0]
            )

            return create_response(
                request["id"],
                {
                    "tools": [],
                    "nextCursor": str(request["id"]),
                },
            )

        self.transport.receive.side_effect = (
            simulate_response
        )

        with patch(
            "selicbot.mcp.client.MAX_TOOL_PAGES",
            2,
        ):
            with self.assertRaises(
                ToolDiscoveryError
            ):
                self.client.list_tools()

        self.assertEqual(
            self.transport.send.call_count,
            2,
        )

    def test_tool_count_limit(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
            self.tool_b,
        ])

        with patch(
            "selicbot.mcp.client.MAX_DISCOVERED_TOOLS",
            1,
        ):
            with self.assertRaises(
                ToolDiscoveryError
            ):
                self.client.list_tools()

    def test_duplicate_tools_across_pages(self):
        self.connect_client()

        def simulate_response():
            request = (
                self.transport.send.call_args.args[0]
            )

            result = {
                "tools": [self.tool_a],
            }

            if request["id"] == 2:
                result["nextCursor"] = "page-2"

            return create_response(
                request["id"],
                result,
            )

        self.transport.receive.side_effect = (
            simulate_response
        )

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.client.list_tools()

    def test_failed_refresh_preserves_catalog(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
        ])

        self.client.list_tools()

        self.set_tools_response(
            [{"name": "invalid"}],
            request_id=3,
        )

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.client.list_tools(refresh=True)

        self.assertEqual(
            self.client.tools,
            [self.tool_a],
        )

    def test_close_clears_catalog(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
        ])

        self.client.list_tools()

        self.client.close()

        self.assertEqual(
            self.client.tools,
            [],
        )

    def test_reconnect_discovers_new_catalog(self):
        self.connect_client()

        self.set_tools_response([
            self.tool_a,
        ])

        self.client.list_tools()
        self.client.close()

        self.transport.receive.return_value = (
            create_response(
                1,
                initialize_result(),
            )
        )

        self.client.connect()

        self.set_tools_response([
            self.tool_b,
        ])

        self.assertEqual(
            self.client.list_tools(),
            [self.tool_b],
        )


if __name__ == "__main__":
    unittest.main()
