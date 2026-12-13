
"""Lightweight MCP server for embedded systems."""

import json
import logging

from enum import Enum

from selicbot import __version__

from selicbot.mcp.protocol import (
    ErrorCode,
    ProtocolError,
    create_response,
    create_error,
    validate_request,
    is_notification,
)

from selicbot.mcp.transport import StdioTransport

from selicbot.mcp.tool_registry import (
    ToolRegistry,
    ToolNotFoundError,
    InvalidToolArgumentsError,
)


PROTOCOL_VERSION = "2025-11-25"

logger = logging.getLogger(__name__)


class ServerState(Enum):
    CREATED = "created"
    INITIALIZING = "initializing"
    READY = "ready"


class MCPServer:
    """Manage MCP sessions and execute registered tools."""

    def __init__(
        self,
        registry: ToolRegistry,
        transport: StdioTransport | None = None,
        name: str = "selicbot-mcp",
        version: str = __version__,
    ):
        self._registry = registry

        self._transport = (
            transport
            if transport is not None
            else StdioTransport()
        )

        self._name = name
        self._version = version
        self._state = ServerState.CREATED

    @property
    def state(self) -> ServerState:
        return self._state

    def run(self) -> None:
        """Run the server until the input stream closes."""

        while True:
            try:
                message = self._transport.receive()

            except (ProtocolError, UnicodeDecodeError) as error:
                code = (
                    error.code
                    if isinstance(error, ProtocolError)
                    else ErrorCode.PARSE_ERROR
                )

                self._transport.send(
                    create_error(
                        None,
                        code,
                        "Invalid incoming message",
                    )
                )
                continue

            if message is None:
                break

            response = self.handle_message(message)

            if response is not None:
                self._transport.send(response)

    def handle_message(
        self,
        message: dict,
    ) -> dict | None:
        """Validate and route an incoming MCP message."""

        request_id = message.get("id")

        if type(request_id) not in (int, str):
            request_id = None

        try:
            validate_request(message)

        except ProtocolError as error:
            if is_notification(message):
                return None

            return create_error(
                request_id,
                error.code,
                error.message,
            )

        if is_notification(message):
            self._handle_notification(message)
            return None

        try:
            result = self._dispatch(
                message["method"],
                message.get("params", {}),
            )

            return create_response(
                request_id,
                result,
            )

        except ProtocolError as error:
            return create_error(
                request_id,
                error.code,
                error.message,
            )

        except Exception:
            logger.exception("Unexpected server error")

            return create_error(
                request_id,
                ErrorCode.INTERNAL_ERROR,
                "Internal server error",
            )

    def _dispatch(
        self,
        method: str,
        params: dict,
    ) -> dict:
        """Route requests to their corresponding handlers."""

        if method == "initialize":
            return self._initialize(params)

        if method == "ping":
            return {}

        if method not in ("tools/list", "tools/call"):
            raise ProtocolError(
                ErrorCode.METHOD_NOT_FOUND,
                f"Method not found: {method}",
            )

        if self._state != ServerState.READY:
            raise ProtocolError(
                ErrorCode.INVALID_REQUEST,
                "Server is not initialized",
            )

        if method == "tools/list":
            return self._list_tools()

        return self._call_tool(params)

    def _initialize(self, params: dict) -> dict:
        """Negotiate protocol version and server capabilities."""

        if self._state != ServerState.CREATED:
            raise ProtocolError(
                ErrorCode.INVALID_REQUEST,
                "Server has already been initialized",
            )

        requested_version = params.get("protocolVersion")
        capabilities = params.get("capabilities")
        client_info = params.get("clientInfo")

        if not isinstance(requested_version, str):
            raise ProtocolError(
                ErrorCode.INVALID_PARAMS,
                "Missing or invalid protocolVersion",
            )

        if not isinstance(capabilities, dict):
            raise ProtocolError(
                ErrorCode.INVALID_PARAMS,
                "Invalid client capabilities",
            )

        if (
            not isinstance(client_info, dict)
            or not isinstance(client_info.get("name"), str)
            or not isinstance(client_info.get("version"), str)
        ):
            raise ProtocolError(
                ErrorCode.INVALID_PARAMS,
                "Invalid clientInfo",
            )

        self._state = ServerState.INITIALIZING

        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {
                    "listChanged": False,
                },
            },
            "serverInfo": {
                "name": self._name,
                "version": self._version,
            },
        }

    def _handle_notification(
        self,
        message: dict,
    ) -> None:
        """Handle notifications without returning a response."""

        method = message["method"]

        if method == "notifications/initialized":
            if self._state == ServerState.INITIALIZING:
                self._state = ServerState.READY

    def _list_tools(self) -> dict:
        """Return all registered tools."""

        return {
            "tools": self._registry.list_tools(),
        }

    def _call_tool(self, params: dict) -> dict:
        """Validate and execute an MCP tool."""

        name = params.get("name")
        arguments = params.get("arguments", {})

        if not isinstance(name, str) or not name:
            raise ProtocolError(
                ErrorCode.INVALID_PARAMS,
                "Invalid tool name",
            )

        if not isinstance(arguments, dict):
            raise ProtocolError(
                ErrorCode.INVALID_PARAMS,
                "Tool arguments must be an object",
            )

        try:
            self._registry.get_tool(name)

        except ToolNotFoundError as error:
            raise ProtocolError(
                ErrorCode.INVALID_PARAMS,
                f"Unknown tool: {name}",
            ) from error

        try:
            result = self._registry.call(
                name,
                arguments,
            )

            text = (
                result
                if isinstance(result, str)
                else json.dumps(
                    result,
                    ensure_ascii=False,
                    allow_nan=False,
                )
            )

            return {
                "content": [
                    {
                        "type": "text",
                        "text": text,
                    },
                ],
                "isError": False,
            }

        except InvalidToolArgumentsError as error:
            return self._tool_error(str(error))

        except Exception:
            logger.exception("Tool execution failed")

            return self._tool_error(
                "Tool execution failed",
            )

    @staticmethod
    def _tool_error(message: str) -> dict:
        """Build an MCP tool execution error."""

        return {
            "content": [
                {
                    "type": "text",
                    "text": message,
                },
            ],
            "isError": True,
        }
