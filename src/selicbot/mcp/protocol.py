
"""Lightweight JSON-RPC 2.0 protocol for MCP."""

import json
from enum import IntEnum
from typing import Any


JSONRPC_VERSION = "2.0"


class ErrorCode(IntEnum):
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603


class ProtocolError(Exception):
    """Represents a JSON-RPC protocol error."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
    ):
        super().__init__(message)
        self.code = code
        self.message = message


def create_request(
    request_id: int | str,
    method: str,
    params: dict | None = None,
) -> dict:
    """Create a JSON-RPC request."""

    message = {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "method": method,
    }

    if params is not None:
        message["params"] = params

    return message


def create_notification(
    method: str,
    params: dict | None = None,
) -> dict:
    """Create a JSON-RPC notification."""

    message = {
        "jsonrpc": JSONRPC_VERSION,
        "method": method,
    }

    if params is not None:
        message["params"] = params

    return message


def create_response(
    request_id: int | str,
    result: Any,
) -> dict:
    """Create a successful JSON-RPC response."""

    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "result": result,
    }


def create_error(
    request_id: int | str | None,
    code: ErrorCode,
    message: str,
) -> dict:
    """Create a JSON-RPC error response."""

    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "error": {
            "code": int(code),
            "message": message,
        },
    }


def is_notification(message: dict) -> bool:
    """Check whether a message is a notification."""

    return "method" in message and "id" not in message


def encode_message(message: dict) -> str:
    """Serialize a message to JSON."""

    return json.dumps(
        message,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    )


def decode_message(raw_message: str) -> dict:
    """Deserialize and validate a JSON-RPC envelope."""

    try:
        message = json.loads(raw_message)

    except (json.JSONDecodeError, ValueError) as error:
        raise ProtocolError(
            ErrorCode.PARSE_ERROR,
            "Invalid JSON",
        ) from error

    if not isinstance(message, dict):
        raise ProtocolError(
            ErrorCode.INVALID_REQUEST,
            "Message must be a JSON object",
        )

    if message.get("jsonrpc") != JSONRPC_VERSION:
        raise ProtocolError(
            ErrorCode.INVALID_REQUEST,
            "Invalid JSON-RPC version",
        )

    return message


def validate_request(message: dict) -> None:
    """Validate a request or notification."""

    if message.get("jsonrpc") != JSONRPC_VERSION:
        raise ProtocolError(
            ErrorCode.INVALID_REQUEST,
            "Invalid JSON-RPC version",
        )

    if not isinstance(message.get("method"), str):
        raise ProtocolError(
            ErrorCode.INVALID_REQUEST,
            "Invalid or missing method",
        )

    if "id" in message:
        request_id = message["id"]

        if type(request_id) not in (int, str):
            raise ProtocolError(
                ErrorCode.INVALID_REQUEST,
                "Invalid request ID",
            )

    if "params" in message:
        if not isinstance(message["params"], dict):
            raise ProtocolError(
                ErrorCode.INVALID_PARAMS,
                "Parameters must be an object",
            )

    if "result" in message or "error" in message:
        raise ProtocolError(
            ErrorCode.INVALID_REQUEST,
            "Invalid request fields",
        )
