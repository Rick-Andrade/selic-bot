
"""SelicBot MCP server entry point."""

import argparse
import logging
import sys

from selicbot.infrastructure.http_client import (
    UrllibHttpClient,
    CurlHttpClient,
)

from selicbot.tools.bcb_client import BCBClient
from selicbot.tools.selic import SelicTools
from selicbot.mcp.server import MCPServer
from selicbot.mcp.tool_registry import ToolRegistry


def build_registry(http_backend: str) -> ToolRegistry:
    """Build the economic tool registry."""

    if http_backend == "curl":
        http_client = CurlHttpClient()

    elif http_backend == "urllib":
        http_client = UrllibHttpClient()

    else:
        raise ValueError("Unsupported HTTP backend")

    bcb_client = BCBClient(http_client)

    registry = ToolRegistry()

    selic_tools = SelicTools(bcb_client)
    selic_tools.register(registry)

    return registry


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SelicBot MCP Server"
    )

    parser.add_argument(
        "--http",
        choices=["urllib", "curl"],
        default="urllib",
        help="HTTP client implementation",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        stream=sys.stderr,
        format="%(levelname)s: %(message)s",
    )

    registry = build_registry(args.http)

    server = MCPServer(
        registry=registry,
        name="selicbot-mcp",
    )

    logging.info(
        "Starting SelicBot MCP Server with %s",
        args.http,
    )

    server.run()

    logging.info("SelicBot MCP Server stopped")


if __name__ == "__main__":
    main()
