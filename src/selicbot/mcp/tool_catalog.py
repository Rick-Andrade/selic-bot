
"""Client-side catalog of discovered MCP tools."""

from copy import deepcopy

from selicbot.mcp.exceptions import (
    ToolDiscoveryError,
    ClientToolNotFoundError,
)


class ToolCatalog:
    """Store and validate remote MCP tool definitions."""

    def __init__(self):
        self._tools: dict[str, dict] = {}

    def __len__(self) -> int:
        return len(self._tools)

    @staticmethod
    def _validate_tool(tool: dict) -> None:
        """Validate a remote tool definition."""

        if not isinstance(tool, dict):
            raise ToolDiscoveryError(
                "Tool definition must be an object"
            )

        name = tool.get("name")

        if (
            not isinstance(name, str)
            or not name.strip()
        ):
            raise ToolDiscoveryError(
                "Invalid or missing tool name"
            )

        if "description" in tool:
            if not isinstance(
                tool["description"],
                str,
            ):
                raise ToolDiscoveryError(
                    f"Invalid description for tool: {name}"
                )

        schema = tool.get("inputSchema")

        if not isinstance(schema, dict):
            raise ToolDiscoveryError(
                f"Invalid input schema for tool: {name}"
            )

        if schema.get("type") != "object":
            raise ToolDiscoveryError(
                f"Input schema must describe an object: {name}"
            )

    def replace(self, tools: list[dict]) -> None:
        """Atomically replace the complete catalog."""

        if not isinstance(tools, list):
            raise ToolDiscoveryError(
                "Tool catalog must be a list"
            )

        new_tools = {}

        for tool in tools:

            self._validate_tool(tool)

            name = tool["name"]

            if name in new_tools:
                raise ToolDiscoveryError(
                    f"Duplicate tool name: {name}"
                )

            new_tools[name] = deepcopy(tool)

        self._tools = new_tools

    def list_tools(self) -> list[dict]:
        """Return a copy of the current catalog."""

        return deepcopy(
            list(self._tools.values())
        )

    def has_tool(self, name: str) -> bool:
        """Check whether a tool exists."""

        return name in self._tools

    def get_tool(self, name: str) -> dict:
        """Retrieve a tool definition."""

        if not self.has_tool(name):
            raise ClientToolNotFoundError(
                f"Tool not found: {name}"
            )

        return deepcopy(
            self._tools[name]
        )

    def clear(self) -> None:
        """Remove all discovered tools."""

        self._tools.clear()
