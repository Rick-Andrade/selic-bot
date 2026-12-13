
"""Exceptions for the lightweight MCP client."""


class MCPClientError(Exception):
    """Base exception for MCP client operations."""


class ProcessManagerError(MCPClientError):
    """Base exception for process management errors."""


class ProcessStartError(ProcessManagerError):
    """Raised when a subprocess cannot be started."""


class ProcessNotRunningError(ProcessManagerError):
    """Raised when the subprocess is not running."""


class ProcessAlreadyRunningError(ProcessManagerError):
    """Raised when the subprocess is already running."""


class ProcessStopError(ProcessManagerError):
    """Raised when a subprocess cannot be stopped."""


class ClientStateError(MCPClientError):
    """Raised when an operation is invalid for the current state."""


class ClientInitializationError(MCPClientError):
    """Raised when the MCP handshake fails."""


class UnsupportedProtocolVersionError(ClientInitializationError):
    """Raised when the server selects an unsupported protocol version."""


class ClientCommunicationError(MCPClientError):
    """Raised when communication with the MCP server fails."""


class ToolDiscoveryError(MCPClientError):
    """Raised when tool discovery fails."""


class UnsupportedCapabilityError(MCPClientError):
    """Raised when a server capability is unavailable."""


class ClientToolNotFoundError(MCPClientError):
    """Raised when a tool is not present in the catalog."""