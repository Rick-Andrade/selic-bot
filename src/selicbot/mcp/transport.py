
"""Lightweight stdio transport for MCP."""

import sys

from typing import BinaryIO

from selicbot.mcp.protocol import (
    encode_message,
    decode_message,
)


class StdioTransport:
    """Exchange JSON-RPC messages through binary streams."""

    def __init__(
        self,
        input_stream: BinaryIO | None = None,
        output_stream: BinaryIO | None = None,
    ):
        self._input = (
            input_stream
            if input_stream is not None
            else sys.stdin.buffer
        )

        self._output = (
            output_stream
            if output_stream is not None
            else sys.stdout.buffer
        )

    def send(self, message: dict) -> None:
        """Serialize and send a JSON-RPC message."""

        encoded = encode_message(message)

        payload = (encoded + "\n").encode("utf-8")

        self._output.write(payload)
        self._output.flush()

    def receive(self) -> dict | None:
        """Receive and decode the next JSON-RPC message."""

        raw_message = self._input.readline()

        if raw_message == b"":
            return None

        decoded = raw_message.decode("utf-8")

        return decode_message(decoded)
