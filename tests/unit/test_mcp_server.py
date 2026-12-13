
import io
import json
import unittest

from selicbot.mcp.protocol import (
    ErrorCode,
    create_request,
    create_notification,
    encode_message,
)

from selicbot.mcp.server import (
    MCPServer,
    ServerState,
    PROTOCOL_VERSION,
)

from selicbot.mcp.transport import StdioTransport
from selicbot.mcp.tool_registry import ToolRegistry


def add(a: int, b: int) -> int:
    return a + b


def failing_tool():
    raise RuntimeError("Simulated failure")


class TestMCPServer(unittest.TestCase):

    def setUp(self):
        self.registry = ToolRegistry()

        self.registry.register(
            name="add",
            description="Add two integers",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
            handler=add,
        )

        self.input_stream = io.BytesIO()
        self.output_stream = io.BytesIO()

        self.transport = StdioTransport(
            input_stream=self.input_stream,
            output_stream=self.output_stream,
        )

        self.server = MCPServer(
            registry=self.registry,
            transport=self.transport,
        )

    def _initialize_request(self):
        return create_request(
            request_id=1,
            method="initialize",
            params={
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {
                    "name": "test-client",
                    "version": "1.0.0",
                },
            },
        )

    def _initialize_server(self):
        self.server.handle_message(
            self._initialize_request()
        )

        self.server.handle_message(
            create_notification(
                "notifications/initialized"
            )
        )

    def test_initial_state(self):
        self.assertEqual(
            self.server.state,
            ServerState.CREATED,
        )

    def test_initialize(self):
        response = self.server.handle_message(
            self._initialize_request()
        )

        self.assertEqual(
            response["result"]["protocolVersion"],
            PROTOCOL_VERSION,
        )

        self.assertIn(
            "tools",
            response["result"]["capabilities"],
        )

        self.assertEqual(
            self.server.state,
            ServerState.INITIALIZING,
        )

    def test_initialized_notification(self):
        self.server.handle_message(
            self._initialize_request()
        )

        response = self.server.handle_message(
            create_notification(
                "notifications/initialized"
            )
        )

        self.assertIsNone(response)

        self.assertEqual(
            self.server.state,
            ServerState.READY,
        )

    def test_initialize_twice(self):
        self._initialize_server()

        response = self.server.handle_message(
            self._initialize_request()
        )

        self.assertIn("error", response)

    def test_invalid_initialize_params(self):
        response = self.server.handle_message(
            create_request(1, "initialize", {})
        )

        self.assertEqual(
            response["error"]["code"],
            ErrorCode.INVALID_PARAMS,
        )

        self.assertEqual(
            self.server.state,
            ServerState.CREATED,
        )

    def test_protocol_version_negotiation(self):
        request = self._initialize_request()

        request["params"]["protocolVersion"] = (
            "unsupported-version"
        )

        response = self.server.handle_message(request)

        self.assertEqual(
            response["result"]["protocolVersion"],
            PROTOCOL_VERSION,
        )

    def test_ping(self):
        response = self.server.handle_message(
            create_request(1, "ping")
        )

        self.assertEqual(
            response["result"],
            {},
        )

    def test_list_tools_before_initialization(self):
        response = self.server.handle_message(
            create_request(2, "tools/list")
        )

        self.assertIn("error", response)

    def test_list_tools(self):
        self._initialize_server()

        response = self.server.handle_message(
            create_request(2, "tools/list")
        )

        tools = response["result"]["tools"]

        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0]["name"], "add")

    def test_call_tool(self):
        self._initialize_server()

        response = self.server.handle_message(
            create_request(
                3,
                "tools/call",
                {
                    "name": "add",
                    "arguments": {
                        "a": 10,
                        "b": 20,
                    },
                },
            )
        )

        result = response["result"]

        self.assertFalse(result["isError"])

        self.assertEqual(
            result["content"][0]["text"],
            "30",
        )

    def test_call_unknown_tool(self):
        self._initialize_server()

        response = self.server.handle_message(
            create_request(
                3,
                "tools/call",
                {"name": "unknown"},
            )
        )

        self.assertEqual(
            response["error"]["code"],
            ErrorCode.INVALID_PARAMS,
        )

    def test_call_tool_invalid_arguments(self):
        self._initialize_server()

        response = self.server.handle_message(
            create_request(
                3,
                "tools/call",
                {
                    "name": "add",
                    "arguments": {
                        "a": "invalid",
                        "b": 20,
                    },
                },
            )
        )

        self.assertTrue(
            response["result"]["isError"]
        )

    def test_invalid_tool_arguments_object(self):
        self._initialize_server()

        response = self.server.handle_message(
            create_request(
                3,
                "tools/call",
                {
                    "name": "add",
                    "arguments": [],
                },
            )
        )

        self.assertEqual(
            response["error"]["code"],
            ErrorCode.INVALID_PARAMS,
        )

    def test_tool_execution_failure(self):
        self.registry.register(
            name="failing_tool",
            description="Simulate a failure",
            input_schema={
                "type": "object",
                "properties": {},
            },
            handler=failing_tool,
        )

        self._initialize_server()

        with self.assertLogs(
            "selicbot.mcp.server",
            level="ERROR",
        ):
            response = self.server.handle_message(
                create_request(
                    3,
                    "tools/call",
                    {"name": "failing_tool"},
                )
            )

        self.assertTrue(
            response["result"]["isError"]
        )

    def test_unknown_method(self):
        self._initialize_server()

        response = self.server.handle_message(
            create_request(4, "unknown/method")
        )

        self.assertEqual(
            response["error"]["code"],
            ErrorCode.METHOD_NOT_FOUND,
        )

    def test_unknown_notification(self):
        response = self.server.handle_message(
            create_notification(
                "notifications/unknown"
            )
        )

        self.assertIsNone(response)

    def test_initialized_notification_too_early(self):
        self.server.handle_message(
            create_notification(
                "notifications/initialized"
            )
        )

        self.assertEqual(
            self.server.state,
            ServerState.CREATED,
        )

    def test_run_complete_session(self):
        messages = [
            self._initialize_request(),
            create_notification(
                "notifications/initialized"
            ),
            create_request(2, "tools/list"),
            create_request(
                3,
                "tools/call",
                {
                    "name": "add",
                    "arguments": {
                        "a": 10,
                        "b": 20,
                    },
                },
            ),
        ]

        for message in messages:
            self.input_stream.write(
                (encode_message(message) + "\n")
                .encode("utf-8")
            )

        self.input_stream.seek(0)

        self.server.run()

        responses = [
            json.loads(line)
            for line in
            self.output_stream.getvalue().splitlines()
        ]

        self.assertEqual(len(responses), 3)

        self.assertEqual(
            responses[2]["result"]["content"][0]["text"],
            "30",
        )

    def test_run_recovers_from_invalid_json(self):
        self.input_stream.write(b"invalid json\n")

        request = create_request(1, "ping")

        self.input_stream.write(
            (encode_message(request) + "\n")
            .encode("utf-8")
        )

        self.input_stream.seek(0)

        self.server.run()

        responses = [
            json.loads(line)
            for line in
            self.output_stream.getvalue().splitlines()
        ]

        self.assertEqual(len(responses), 2)

        self.assertEqual(
            responses[0]["error"]["code"],
            ErrorCode.PARSE_ERROR,
        )

        self.assertEqual(
            responses[1]["result"],
            {},
        )


if __name__ == "__main__":
    unittest.main()
