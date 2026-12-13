
"""Lightweight synchronous MCP client."""

import logging

from copy import deepcopy
from enum import Enum, auto

from selicbot import __version__

from selicbot.mcp.process_manager import ProcessManager
from selicbot.mcp.transport import StdioTransport

from selicbot.mcp.protocol import (
    create_request,
    create_notification,
    extract_response_result,
    RemoteRPCError,
)

from selicbot.mcp.exceptions import (
    ClientStateError,
    ClientInitializationError,
    UnsupportedProtocolVersionError,
    ClientCommunicationError,
)


logger = logging.getLogger(__name__)


SUPPORTED_PROTOCOL_VERSIONS = (
    "2025-11-25",
)

DEFAULT_PROTOCOL_VERSION = (
    SUPPORTED_PROTOCOL_VERSIONS[0]
)


class ClientState(Enum):
    CREATED = auto()
    STARTING = auto()
    INITIALIZING = auto()
    READY = auto()
    FAILED = auto()
    CLOSED = auto()


class MCPClient:
    """Manage a synchronous MCP client session."""

    def __init__(
        self,
        command: list[str],
        name: str = "selicbot-client",
        version: str = __version__,
        shutdown_timeout: float = 3.0,
    ):
        self._name = name
        self._version = version

        self._state = ClientState.CREATED

        self._process_manager = ProcessManager(
            command=command,
            shutdown_timeout=shutdown_timeout,
        )

        self._transport: StdioTransport | None = None

        self._request_id = 0

        self._protocol_version: str | None = None
        self._server_info: dict = {}
        self._capabilities: dict = {}

    @property
    def state(self) -> ClientState:
        """Return the current client state."""

        return self._state

    @property
    def protocol_version(self) -> str | None:
        """Return the negotiated protocol version."""

        return self._protocol_version

    @property
    def server_info(self) -> dict:
        """Return information about the server."""

        return deepcopy(self._server_info)

    @property
    def capabilities(self) -> dict:
        """Return server capabilities."""

        return deepcopy(self._capabilities)

    @property
    def pid(self) -> int | None:
        """Return the server subprocess PID."""

        return self._process_manager.pid

    def is_ready(self) -> bool:
        """Check whether the MCP session is ready."""

        return (
            self._state is ClientState.READY
            and self._process_manager.is_running()
        )

    def _set_state(
        self,
        state: ClientState,
    ) -> None:
        """Update the client lifecycle state."""

        logger.debug(
            "Client state: %s -> %s",
            self._state.name,
            state.name,
        )

        self._state = state

    def _next_request_id(self) -> int:
        """Generate a unique request ID within the session."""

        self._request_id += 1

        return self._request_id

    def _require_ready(self) -> None:
        """Ensure that the session is operational."""

        if not self.is_ready():
            raise ClientStateError(
                f"Client is not ready: {self._state.name}"
            )

    def _require_transport(self) -> StdioTransport:
        """Return the active transport."""

        if self._transport is None:
            raise ClientStateError(
                "Transport is not available"
            )

        return self._transport

    def _clear_session(self) -> None:
        """Clear local session metadata."""

        self._transport = None
        self._protocol_version = None
        self._server_info = {}
        self._capabilities = {}
        self._request_id = 0

    def _abort_session(self) -> None:
        """Mark a failed session and release its process."""

        self._set_state(ClientState.FAILED)

        try:
            self._process_manager.stop()

        except Exception:
            logger.exception(
                "Failed to stop MCP subprocess"
            )

        finally:
            self._clear_session()

    def _send_request(
        self,
        method: str,
        params: dict | None = None,
    ) -> dict:
        """Send a request and validate its response."""

        transport = self._require_transport()

        request_id = self._next_request_id()

        request = create_request(
            request_id=request_id,
            method=method,
            params=params,
        )

        try:
            transport.send(request)

            response = transport.receive()

            if response is None:
                raise ClientCommunicationError(
                    "Server closed the communication stream"
                )

            return extract_response_result(
                response,
                expected_id=request_id,
            )

        except RemoteRPCError:
            # A valid RPC error does not invalidate
            # the communication session.
            raise

        except Exception as error:
            self._abort_session()

            if isinstance(
                error,
                ClientCommunicationError,
            ):
                raise

            raise ClientCommunicationError(
                f"Request failed: {method}"
            ) from error

    def _send_notification(
        self,
        method: str,
        params: dict | None = None,
    ) -> None:
        """Send a notification without waiting for a response."""

        transport = self._require_transport()

        notification = create_notification(
            method=method,
            params=params,
        )

        try:
            transport.send(notification)

        except Exception as error:
            self._abort_session()

            raise ClientCommunicationError(
                f"Notification failed: {method}"
            ) from error

    def _validate_initialize_result(
        self,
        result: dict,
    ) -> None:
        """Validate and store handshake metadata."""

        protocol_version = result.get(
            "protocolVersion"
        )

        if protocol_version not in (
            SUPPORTED_PROTOCOL_VERSIONS
        ):
            raise UnsupportedProtocolVersionError(
                f"Unsupported protocol version: "
                f"{protocol_version}"
            )

        capabilities = result.get(
            "capabilities"
        )

        if not isinstance(capabilities, dict):
            raise ClientInitializationError(
                "Invalid server capabilities"
            )

        server_info = result.get(
            "serverInfo"
        )

        if not isinstance(server_info, dict):
            raise ClientInitializationError(
                "Invalid server information"
            )

        if not isinstance(
            server_info.get("name"),
            str,
        ):
            raise ClientInitializationError(
                "Invalid server name"
            )

        if not isinstance(
            server_info.get("version"),
            str,
        ):
            raise ClientInitializationError(
                "Invalid server version"
            )

        self._protocol_version = protocol_version

        self._server_info = deepcopy(
            server_info
        )

        self._capabilities = deepcopy(
            capabilities
        )

    def _initialize(self) -> None:
        """Perform the MCP initialization handshake."""

        result = self._send_request(
            method="initialize",
            params={
                "protocolVersion": (
                    DEFAULT_PROTOCOL_VERSION
                ),
                "capabilities": {},
                "clientInfo": {
                    "name": self._name,
                    "version": self._version,
                },
            },
        )

        self._validate_initialize_result(
            result
        )

        self._send_notification(
            "notifications/initialized"
        )

    def connect(self) -> None:
        """Start the server and initialize the MCP session."""

        if self._state not in (
            ClientState.CREATED,
            ClientState.CLOSED,
        ):
            raise ClientStateError(
                f"Cannot connect in state: "
                f"{self._state.name}"
            )

        self._clear_session()

        self._set_state(
            ClientState.STARTING
        )

        try:
            self._process_manager.start()

            self._transport = (
                self._process_manager.get_transport()
            )

            self._set_state(
                ClientState.INITIALIZING
            )

            self._initialize()

            self._set_state(
                ClientState.READY
            )

            logger.info(
                "Connected to MCP server: %s",
                self._server_info["name"],
            )

        except BaseException:
            if self._state is not ClientState.FAILED:
                self._abort_session()

            raise

    def ping(self) -> bool:
        """Check whether the server responds to requests."""

        self._require_ready()

        self._send_request(
            method="ping"
        )

        return True

    def close(self) -> None:
        """Close the MCP session and release resources."""

        try:
            self._process_manager.stop()

        except Exception:
            self._set_state(
                ClientState.FAILED
            )
            raise

        else:
            self._clear_session()

            self._set_state(
                ClientState.CLOSED
            )

    def __enter__(self):
        self.connect()
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        self.close()
        return False
