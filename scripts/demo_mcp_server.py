
"""Demo MCP server with simulated economic tools."""

import logging
import sys

from selicbot.mcp.server import MCPServer
from selicbot.mcp.tool_registry import ToolRegistry


def get_current_selic() -> dict:
    """Return simulated Selic data."""

    return {
        "rate": 12.5,
        "unit": "% per year",
        "source": "Mock data",
    }


def main():
    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stderr,
    )

    registry = ToolRegistry()

    registry.register(
        name="get_current_selic",
        description="Retrieve a simulated Selic target rate",
        input_schema={
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        handler=get_current_selic,
    )

    server = MCPServer(
        registry=registry,
    )

    server.run()


if __name__ == "__main__":
    main()
