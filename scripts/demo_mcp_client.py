
"""Demonstrate the lightweight MCP client."""

import json
import logging
import sys

from selicbot.mcp.client import MCPClient


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    command = [
        sys.executable,
        "-m",
        "selicbot.mcp",
        "--http",
        "urllib",
    ]

    client = MCPClient(command)

    print("Starting MCP client...")

    with client:

        print(
            f"\nServer PID: {client.pid}"
        )

        print(
            f"Client state: {client.state.name}"
        )

        print(
            f"Protocol version: "
            f"{client.protocol_version}"
        )

        print("\nServer information:")

        print(
            json.dumps(
                client.server_info,
                indent=4,
            )
        )

        print("\nServer capabilities:")

        print(
            json.dumps(
                client.capabilities,
                indent=4,
            )
        )

        print("\nTesting communication:")

        for index in range(3):
            result = client.ping()

            print(
                f"Ping {index + 1}: "
                f"{'OK' if result else 'FAILED'}"
            )

    print("\nSession closed.")

    print(
        f"Client state: {client.state.name}"
    )

    print(
        f"Client ready: {client.is_ready()}"
    )

    print(
        f"Server PID: {client.pid}"
    )


if __name__ == "__main__":
    main()
