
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


class ResponseValidationError(Exception):
    """Raised when a JSON-RPC response is invalid."""


class RemoteRPCError(Exception):
    """Represents an error returned by a remote RPC endpoint."""

    def __init__(
        self,
        code: int,
        message: str,
        data: Any = None,
        request_id: int | str | None = None,
    ):
        super().__init__(
            f"Remote RPC error {code}: {message}"
        )

        self.code = code
        self.message = message
        self.data = data
        self.request_id = request_id


def is_response(message: dict) -> bool:
    """Check whether a message resembles a response."""

    return (
        isinstance(message, dict)
        and "method" not in message
        and (
            "result" in message
            or "error" in message
        )
    )


def validate_response(message: dict) -> None:
    """Validate a JSON-RPC response for the MCP client."""

    if not isinstance(message, dict):
        raise ResponseValidationError(
            "Response must be an object"
        )

    if message.get("jsonrpc") != JSONRPC_VERSION:
        raise ResponseValidationError(
            "Invalid JSON-RPC version"
        )

    if "method" in message or "params" in message:
        raise ResponseValidationError(
            "Unexpected request fields in response"
        )

    has_result = "result" in message
    has_error = "error" in message

    if has_result == has_error:
        raise ResponseValidationError(
            "Response must contain either result or error"
        )

    request_id = message.get("id")

    if has_result:
        if type(request_id) not in (int, str):
            raise ResponseValidationError(
                "Invalid or missing response ID"
            )

        if not isinstance(message["result"], dict):
            raise ResponseValidationError(
                "MCP result must be an object"
            )

    if has_error:
        if (
            request_id is not None
            and type(request_id) not in (int, str)
        ):
            raise ResponseValidationError(
                "Invalid error response ID"
            )

        error = message["error"]

        if not isinstance(error, dict):
            raise ResponseValidationError(
                "Error must be an object"
            )

        if type(error.get("code")) is not int:
            raise ResponseValidationError(
                "Invalid or missing error code"
            )

        if not isinstance(error.get("message"), str):
            raise ResponseValidationError(
                "Invalid or missing error message"
            )


def validate_response_id(
    message: dict,
    expected_id: int | str,
) -> None:
    """Verify that a response matches its request."""

    if type(expected_id) not in (int, str):
        raise ValueError("Invalid expected request ID")

    received_id = message.get("id")

    if (
        type(received_id) is not type(expected_id)
        or received_id != expected_id
    ):
        raise ResponseValidationError(
            f"Response ID mismatch: "
            f"expected {expected_id!r}, "
            f"received {received_id!r}"
        )


def extract_response_result(
    message: dict,
    expected_id: int | str,
) -> dict:
    """Validate a response and return its result."""

    validate_response(message)

    validate_response_id(
        message,
        expected_id,
    )

    if "error" in message:
        error = message["error"]

        raise RemoteRPCError(
            code=error["code"],
            message=error["message"],
            data=error.get("data"),
            request_id=message["id"],
        )

    return message["result"]
