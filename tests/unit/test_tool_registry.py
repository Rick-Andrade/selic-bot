
import unittest

from selicbot.mcp.tool_registry import (
    ToolRegistry,
    ToolNotFoundError,
    ToolAlreadyExistsError,
    InvalidToolArgumentsError,
)


def add(a: int, b: int) -> int:
    return a + b


def get_status() -> dict:
    return {"status": "online"}


class TestToolRegistry(unittest.TestCase):

    def setUp(self):
        self.registry = ToolRegistry()

        self.registry.register(
            name="add",
            description="Add two integers",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "integer"},
                    "b": {"type": "integer"},
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
            handler=add,
        )

    def test_register_tool(self):
        self.assertTrue(
            self.registry.has_tool("add")
        )

    def test_list_tools(self):
        tools = self.registry.list_tools()

        self.assertEqual(len(tools), 1)
        self.assertEqual(tools[0]["name"], "add")
        self.assertIn("inputSchema", tools[0])
        self.assertNotIn("handler", tools[0])

    def test_get_tool(self):
        tool = self.registry.get_tool("add")

        self.assertEqual(tool.name, "add")
        self.assertEqual(tool.handler, add)

    def test_call_tool(self):
        result = self.registry.call(
            "add",
            {"a": 10, "b": 20},
        )

        self.assertEqual(result, 30)

    def test_tool_not_found(self):
        with self.assertRaises(ToolNotFoundError):
            self.registry.call("unknown_tool")

    def test_duplicate_tool(self):
        with self.assertRaises(ToolAlreadyExistsError):
            self.registry.register(
                name="add",
                description="Duplicated tool",
                input_schema={"type": "object"},
                handler=add,
            )

    def test_missing_required_argument(self):
        with self.assertRaises(
            InvalidToolArgumentsError
        ):
            self.registry.call(
                "add",
                {"a": 10},
            )

    def test_unexpected_argument(self):
        with self.assertRaises(
            InvalidToolArgumentsError
        ):
            self.registry.call(
                "add",
                {
                    "a": 10,
                    "b": 20,
                    "c": 30,
                },
            )

    def test_invalid_argument_type(self):
        with self.assertRaises(
            InvalidToolArgumentsError
        ):
            self.registry.call(
                "add",
                {"a": "10", "b": 20},
            )

    def test_boolean_is_not_integer(self):
        with self.assertRaises(
            InvalidToolArgumentsError
        ):
            self.registry.call(
                "add",
                {"a": True, "b": 20},
            )

    def test_invalid_arguments_object(self):
        with self.assertRaises(
            InvalidToolArgumentsError
        ):
            self.registry.call(
                "add",
                [10, 20],
            )

    def test_tool_without_arguments(self):
        self.registry.register(
            name="get_status",
            description="Get system status",
            input_schema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            handler=get_status,
        )

        result = self.registry.call("get_status")

        self.assertEqual(
            result,
            {"status": "online"},
        )

    def test_invalid_handler(self):
        with self.assertRaises(TypeError):
            self.registry.register(
                name="invalid",
                description="Invalid handler",
                input_schema={"type": "object"},
                handler=None,
            )

    def test_invalid_schema(self):
        with self.assertRaises(ValueError):
            self.registry.register(
                name="invalid",
                description="Invalid schema",
                input_schema={"type": "string"},
                handler=get_status,
            )

    def test_empty_registry(self):
        registry = ToolRegistry()

        self.assertEqual(
            registry.list_tools(),
            [],
        )

    def test_public_schema_is_isolated(self):
        tools = self.registry.list_tools()

        tools[0]["inputSchema"]["properties"].clear()

        original = self.registry.list_tools()

        self.assertIn(
            "a",
            original[0]["inputSchema"]["properties"],
        )


if __name__ == "__main__":
    unittest.main()
