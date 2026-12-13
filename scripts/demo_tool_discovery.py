
"""Demonstrate MCP tool discovery."""

import json
import logging
import sys

from selicbot.mcp.client import MCPClient


def main():
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(levelname)s: %(message)s",
    )

    command = [
        sys.executable,
        "-m",
        "selicbot.mcp",
        "--http",
        "urllib",
    ]

    with MCPClient(command) as client:

        print("\nConnected to MCP server")

        print(
            f"Server: {client.server_info['name']}"
        )

        print(
            f"Protocol: {client.protocol_version}"
        )

        print("\nDiscovering available tools...")

        tools = client.list_tools()

        print(f"\nDiscovered {len(tools)} tools")

        for index, tool in enumerate(tools, start=1):

            print("\n" + "=" * 50)

            print(
                f"Tool {index}: {tool['name']}"
            )

            print(
                "Description: "
                f"{tool.get('description', '')}"
            )

            print("\nInput schema:")

            print(
                json.dumps(
                    tool["inputSchema"],
                    indent=4,
                )
            )

        print("\n" + "=" * 50)

        print("\nTesting tool lookup:")

        for name in (
            "get_current_selic",
            "get_selic_history",
            "unknown_tool",
        ):
            print(
                f"{name}: "
                f"{client.has_tool(name)}"
            )

        print("\nReading cached catalog...")

        cached_tools = client.list_tools()

        print(
            f"Cached tools: {len(cached_tools)}"
        )

        print("\nRefreshing catalog...")

        refreshed_tools = client.list_tools(
            refresh=True
        )

        print(
            f"Refreshed tools: {len(refreshed_tools)}"
        )

    print("\nSession closed.")

    print(
        f"Cached tools after close: "
        f"{len(client.tools)}"
    )


if __name__ == "__main__":
    main()
