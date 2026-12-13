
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
