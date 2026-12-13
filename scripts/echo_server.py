
"""Temporary server for testing the MCP transport."""

from selicbot.mcp.transport import StdioTransport
from selicbot.mcp.protocol import (
    create_response,
    is_notification,
)


def main():
    transport = StdioTransport()

    while True:
        message = transport.receive()

        if message is None:
            break

        if is_notification(message):
            continue

        response = create_response(
            request_id=message["id"],
            result={
                "echo": message,
            },
        )

        transport.send(response)


if __name__ == "__main__":
    main()
