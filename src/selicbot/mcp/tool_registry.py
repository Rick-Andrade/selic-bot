
"""Lightweight tool registry for MCP."""

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable


class ToolNotFoundError(Exception):
    """Raised when a requested tool does not exist."""


class ToolAlreadyExistsError(Exception):
    """Raised when a tool is already registered."""


class InvalidToolArgumentsError(Exception):
    """Raised when tool arguments are invalid."""


@dataclass(frozen=True)
class Tool:
    """Represents a registered MCP tool."""

    name: str
    description: str
    input_schema: dict
    handler: Callable[..., Any]

    def to_dict(self) -> dict:
        """Return the public MCP tool definition."""

        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": deepcopy(self.input_schema),
        }


class ToolRegistry:
    """Register, discover and execute MCP tools."""

    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(
        self,
        name: str,
        description: str,
        input_schema: dict,
        handler: Callable[..., Any],
    ) -> None:
        """Register a new tool."""

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Tool name cannot be empty")

        if name in self._tools:
            raise ToolAlreadyExistsError(name)

        if not callable(handler):
            raise TypeError("Tool handler must be callable")

        if (
            not isinstance(input_schema, dict)
            or input_schema.get("type") != "object"
        ):
            raise ValueError(
                "Tool input schema must be an object"
            )

        tool = Tool(
            name=name,
            description=description,
            input_schema=deepcopy(input_schema),
            handler=handler,
        )

        self._tools[name] = tool

    def list_tools(self) -> list[dict]:
        """Return all public tool definitions."""

        return [
            tool.to_dict()
            for tool in self._tools.values()
        ]

    def get_tool(self, name: str) -> Tool:
        """Retrieve a tool by its name."""

        if name not in self._tools:
            raise ToolNotFoundError(name)

        return self._tools[name]

    def has_tool(self, name: str) -> bool:
        """Check whether a tool is registered."""

        return name in self._tools

    def call(
        self,
        name: str,
        arguments: dict | None = None,
    ) -> Any:
        """Execute a registered tool."""

        tool = self.get_tool(name)

        if arguments is None:
            arguments = {}

        self._validate_arguments(
            tool.input_schema,
            arguments,
        )

        return tool.handler(**arguments)

    def _validate_arguments(
        self,
        schema: dict,
        arguments: dict,
    ) -> None:
        """Validate basic tool input constraints."""

        if not isinstance(arguments, dict):
            raise InvalidToolArgumentsError(
                "Arguments must be an object"
            )

        properties = schema.get("properties", {})
        required = schema.get("required", [])

        for name in required:
            if name not in arguments:
                raise InvalidToolArgumentsError(
                    f"Missing required argument: {name}"
                )

        if schema.get("additionalProperties") is False:
            for name in arguments:
                if name not in properties:
                    raise InvalidToolArgumentsError(
                        f"Unexpected argument: {name}"
                    )

        for name, value in arguments.items():
            if name not in properties:
                continue

            expected_type = properties[name].get("type")

            if not self._matches_type(
                value,
                expected_type,
            ):
                raise InvalidToolArgumentsError(
                    f"Invalid type for argument: {name}"
                )

    @staticmethod
    def _matches_type(
        value: Any,
        expected_type: str | None,
    ) -> bool:
        """Validate supported JSON Schema types."""

        if expected_type is None:
            return True

        if expected_type == "string":
            return isinstance(value, str)

        if expected_type == "integer":
            return type(value) is int

        if expected_type == "number":
            return type(value) in (int, float)

        if expected_type == "boolean":
            return type(value) is bool

        if expected_type == "object":
            return isinstance(value, dict)

        if expected_type == "array":
            return isinstance(value, list)

        if expected_type == "null":
            return value is None

        raise InvalidToolArgumentsError(
            f"Unsupported schema type: {expected_type}"
        )
