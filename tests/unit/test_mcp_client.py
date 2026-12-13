
"""Unit tests for the MCP client lifecycle."""

import sys
import unittest

from unittest.mock import Mock, patch

from selicbot.mcp.client import (
    MCPClient,
    ClientState,
    DEFAULT_PROTOCOL_VERSION,
)

from selicbot.mcp.protocol import (
    create_response,
    create_error,
    RemoteRPCError,
)

from selicbot.mcp.exceptions import (
    ClientStateError,
    ClientInitializationError,
    UnsupportedProtocolVersionError,
    ClientCommunicationError,
    ProcessStartError,
)


def initialize_result():
    """Return a valid MCP initialization result."""

    return {
        "protocolVersion": DEFAULT_PROTOCOL_VERSION,
        "capabilities": {
            "tools": {
                "listChanged": False,
            }
        },
        "serverInfo": {
            "name": "test-mcp-server",
            "version": "1.0.0",
        },
    }


class TestMCPClient(unittest.TestCase):

    def setUp(self):
        self.process_manager = Mock()
        self.transport = Mock()

        self.process_manager.is_running.return_value = True

        self.process_manager.get_transport.return_value = (
            self.transport
        )

        self.process_manager.pid = 12345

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

    def test_initial_state(self):
        self.assertEqual(
            self.client.state,
            ClientState.CREATED,
        )

        self.assertFalse(
            self.client.is_ready()
        )

    def test_connect_success(self):
        self.client.connect()

        self.assertEqual(
            self.client.state,
            ClientState.READY,
        )

        self.assertTrue(
            self.client.is_ready()
        )

        self.process_manager.start.assert_called_once()

    def test_initialize_request(self):
        self.client.connect()

        request = (
            self.transport.send.call_args_list[0].args[0]
        )

        self.assertEqual(
            request["method"],
            "initialize",
        )

        self.assertEqual(
            request["id"],
            1,
        )

        self.assertEqual(
            request["params"]["protocolVersion"],
            DEFAULT_PROTOCOL_VERSION,
        )

        self.assertEqual(
            request["params"]["capabilities"],
            {},
        )

        self.assertEqual(
            request["params"]["clientInfo"]["name"],
            "selicbot-client",
        )

    def test_initialized_notification(self):
        self.client.connect()

        notification = (
            self.transport.send.call_args_list[1].args[0]
        )

        self.assertEqual(
            notification["method"],
            "notifications/initialized",
        )

        self.assertNotIn(
            "id",
            notification,
        )

        self.transport.receive.assert_called_once()

    def test_protocol_version(self):
        self.client.connect()

        self.assertEqual(
            self.client.protocol_version,
            DEFAULT_PROTOCOL_VERSION,
        )

    def test_server_info(self):
        self.client.connect()

        self.assertEqual(
            self.client.server_info["name"],
            "test-mcp-server",
        )

        self.assertEqual(
            self.client.server_info["version"],
            "1.0.0",
        )

    def test_capabilities(self):
        self.client.connect()

        self.assertIn(
            "tools",
            self.client.capabilities,
        )

    def test_server_info_is_copied(self):
        self.client.connect()

        info = self.client.server_info

        info["name"] = "modified"

        self.assertEqual(
            self.client.server_info["name"],
            "test-mcp-server",
        )

    def test_capabilities_are_copied(self):
        self.client.connect()

        capabilities = self.client.capabilities

        capabilities["tools"]["listChanged"] = True

        self.assertFalse(
            self.client.capabilities["tools"]["listChanged"]
        )

    def test_server_pid(self):
        self.client.connect()

        self.assertEqual(
            self.client.pid,
            12345,
        )

    def test_connect_twice(self):
        self.client.connect()

        with self.assertRaises(ClientStateError):
            self.client.connect()

    def test_close(self):
        self.client.connect()
        self.client.close()

        self.assertEqual(
            self.client.state,
            ClientState.CLOSED,
        )

        self.assertFalse(
            self.client.is_ready()
        )

        self.process_manager.stop.assert_called_once()

    def test_close_clears_session(self):
        self.client.connect()
        self.client.close()

        self.assertEqual(
            self.client.server_info,
            {},
        )

        self.assertEqual(
            self.client.capabilities,
            {},
        )

        self.assertIsNone(
            self.client.protocol_version
        )

    def test_close_without_connect(self):
        self.client.close()

        self.assertEqual(
            self.client.state,
            ClientState.CLOSED,
        )

    def test_reconnect(self):
        self.client.connect()
        self.client.close()

        self.transport.reset_mock()

        self.client.connect()

        request = (
            self.transport.send.call_args_list[0].args[0]
        )

        self.assertEqual(
            request["id"],
            1,
        )

        self.assertTrue(
            self.client.is_ready()
        )

    def test_context_manager(self):
        with self.client as client:
            self.assertTrue(
                client.is_ready()
            )

        self.assertEqual(
            self.client.state,
            ClientState.CLOSED,
        )

    def test_context_manager_exception(self):
        with self.assertRaises(RuntimeError):
            with self.client:
                raise RuntimeError(
                    "Simulated application error"
                )

        self.assertEqual(
            self.client.state,
            ClientState.CLOSED,
        )

        self.process_manager.stop.assert_called_once()

    def test_unsupported_protocol_version(self):
        result = initialize_result()

        result["protocolVersion"] = "unsupported"

        self.transport.receive.return_value = (
            create_response(1, result)
        )

        with self.assertRaises(
            UnsupportedProtocolVersionError
        ):
            self.client.connect()

        self.assertEqual(
            self.client.state,
            ClientState.FAILED,
        )

        self.process_manager.stop.assert_called_once()

    def test_invalid_capabilities(self):
        result = initialize_result()

        result["capabilities"] = []

        self.transport.receive.return_value = (
            create_response(1, result)
        )

        with self.assertRaises(
            ClientInitializationError
        ):
            self.client.connect()

    def test_invalid_server_info(self):
        result = initialize_result()

        result["serverInfo"] = None

        self.transport.receive.return_value = (
            create_response(1, result)
        )

        with self.assertRaises(
            ClientInitializationError
        ):
            self.client.connect()

    def test_missing_server_name(self):
        result = initialize_result()

        del result["serverInfo"]["name"]

        self.transport.receive.return_value = (
            create_response(1, result)
        )

        with self.assertRaises(
            ClientInitializationError
        ):
            self.client.connect()

    def test_missing_server_version(self):
        result = initialize_result()

        del result["serverInfo"]["version"]

        self.transport.receive.return_value = (
            create_response(1, result)
        )

        with self.assertRaises(
            ClientInitializationError
        ):
            self.client.connect()

    def test_process_start_failure(self):
        self.process_manager.start.side_effect = (
            ProcessStartError("Cannot start process")
        )

        with self.assertRaises(ProcessStartError):
            self.client.connect()

        self.assertEqual(
            self.client.state,
            ClientState.FAILED,
        )

    def test_server_disconnect_during_initialize(self):
        self.transport.receive.return_value = None

        with self.assertRaises(
            ClientCommunicationError
        ):
            self.client.connect()

        self.assertEqual(
            self.client.state,
            ClientState.FAILED,
        )

    def test_initialize_response_id_mismatch(self):
        self.transport.receive.return_value = (
            create_response(
                99,
                initialize_result(),
            )
        )

        with self.assertRaises(
            ClientCommunicationError
        ):
            self.client.connect()

        self.assertEqual(
            self.client.state,
            ClientState.FAILED,
        )

    def test_ping_success(self):
        self.client.connect()

        self.transport.receive.return_value = (
            create_response(2, {})
        )

        self.assertTrue(
            self.client.ping()
        )

        request = (
            self.transport.send.call_args.args[0]
        )

        self.assertEqual(
            request["method"],
            "ping",
        )

        self.assertEqual(
            request["id"],
            2,
        )

    def test_ping_before_connect(self):
        with self.assertRaises(ClientStateError):
            self.client.ping()

    def test_ping_after_close(self):
        self.client.connect()
        self.client.close()

        with self.assertRaises(ClientStateError):
            self.client.ping()

    def test_sequential_request_ids(self):
        self.client.connect()

        for expected_id in (2, 3, 4):
            with self.subTest(
                request_id=expected_id
            ):
                self.transport.receive.return_value = (
                    create_response(expected_id, {})
                )

                self.client.ping()

                request = (
                    self.transport.send.call_args.args[0]
                )

                self.assertEqual(
                    request["id"],
                    expected_id,
                )

    def test_remote_error_preserves_session(self):
        self.client.connect()

        self.transport.receive.return_value = (
            create_error(
                2,
                -32601,
                "Method not found",
            )
        )

        with self.assertRaises(RemoteRPCError):
            self.client.ping()

        self.assertTrue(
            self.client.is_ready()
        )

        self.transport.receive.return_value = (
            create_response(3, {})
        )

        self.assertTrue(
            self.client.ping()
        )

    def test_ping_communication_failure(self):
        self.client.connect()

        self.transport.receive.return_value = None

        with self.assertRaises(
            ClientCommunicationError
        ):
            self.client.ping()

        self.assertEqual(
            self.client.state,
            ClientState.FAILED,
        )

    def test_server_process_stopped(self):
        self.client.connect()

        self.process_manager.is_running.return_value = (
            False
        )

        self.assertFalse(
            self.client.is_ready()
        )

    def test_notification_failure(self):
        def simulate_send(message):
            if message["method"] == (
                "notifications/initialized"
            ):
                raise BrokenPipeError(
                    "Server disconnected"
                )

        self.transport.send.side_effect = simulate_send

        with self.assertRaises(
            ClientCommunicationError
        ):
            self.client.connect()

        self.assertEqual(
            self.client.state,
            ClientState.FAILED,
        )

        self.process_manager.stop.assert_called_once()

    def test_connect_after_failure_requires_close(self):
        self.transport.receive.return_value = None

        with self.assertRaises(
            ClientCommunicationError
        ):
            self.client.connect()

        with self.assertRaises(ClientStateError):
            self.client.connect()

        self.client.close()

        self.transport.receive.return_value = (
            create_response(
                1,
                initialize_result(),
            )
        )

        self.client.connect()

        self.assertTrue(
            self.client.is_ready()
        )


if __name__ == "__main__":
    unittest.main()
