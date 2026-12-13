
"""Unit tests for the MCP tool catalog."""

import unittest

from selicbot.mcp.tool_catalog import ToolCatalog

from selicbot.mcp.exceptions import (
    ToolDiscoveryError,
    ClientToolNotFoundError,
)


def create_tool(name="get_current_selic"):
    return {
        "name": name,
        "description": "Test tool",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    }


class TestToolCatalog(unittest.TestCase):

    def setUp(self):
        self.catalog = ToolCatalog()

    def test_initial_catalog_is_empty(self):
        self.assertEqual(len(self.catalog), 0)
        self.assertEqual(
            self.catalog.list_tools(),
            [],
        )

    def test_replace_catalog(self):
        self.catalog.replace([
            create_tool("tool_a"),
            create_tool("tool_b"),
        ])

        self.assertEqual(len(self.catalog), 2)

    def test_has_tool(self):
        self.catalog.replace([
            create_tool("tool_a"),
        ])

        self.assertTrue(
            self.catalog.has_tool("tool_a")
        )

        self.assertFalse(
            self.catalog.has_tool("tool_b")
        )

    def test_get_tool(self):
        tool = create_tool()

        self.catalog.replace([tool])

        self.assertEqual(
            self.catalog.get_tool(tool["name"]),
            tool,
        )

    def test_get_unknown_tool(self):
        with self.assertRaises(
            ClientToolNotFoundError
        ):
            self.catalog.get_tool("unknown")

    def test_clear_catalog(self):
        self.catalog.replace([create_tool()])

        self.catalog.clear()

        self.assertEqual(len(self.catalog), 0)

    def test_replace_removes_previous_tools(self):
        self.catalog.replace([
            create_tool("old_tool"),
        ])

        self.catalog.replace([
            create_tool("new_tool"),
        ])

        self.assertFalse(
            self.catalog.has_tool("old_tool")
        )

        self.assertTrue(
            self.catalog.has_tool("new_tool")
        )

    def test_empty_catalog_is_valid(self):
        self.catalog.replace([create_tool()])

        self.catalog.replace([])

        self.assertEqual(len(self.catalog), 0)

    def test_invalid_catalog_type(self):
        for value in (None, {}, "tools"):
            with self.subTest(value=value):
                with self.assertRaises(
                    ToolDiscoveryError
                ):
                    self.catalog.replace(value)

    def test_invalid_tool_type(self):
        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.catalog.replace(["invalid"])

    def test_invalid_tool_name(self):
        for name in (None, "", " ", 123):
            with self.subTest(name=name):
                with self.assertRaises(
                    ToolDiscoveryError
                ):
                    self.catalog.replace([
                        create_tool(name)
                    ])

    def test_missing_tool_name(self):
        tool = create_tool()
        del tool["name"]

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.catalog.replace([tool])

    def test_description_is_optional(self):
        tool = create_tool()
        del tool["description"]

        self.catalog.replace([tool])

        self.assertEqual(len(self.catalog), 1)

    def test_invalid_description(self):
        tool = create_tool()
        tool["description"] = 123

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.catalog.replace([tool])

    def test_missing_input_schema(self):
        tool = create_tool()
        del tool["inputSchema"]

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.catalog.replace([tool])

    def test_invalid_input_schema(self):
        tool = create_tool()
        tool["inputSchema"] = []

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.catalog.replace([tool])

    def test_invalid_schema_root_type(self):
        tool = create_tool()
        tool["inputSchema"]["type"] = "array"

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.catalog.replace([tool])

    def test_duplicate_tool_names(self):
        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.catalog.replace([
                create_tool("duplicate"),
                create_tool("duplicate"),
            ])

    def test_catalog_copies_input(self):
        tool = create_tool()

        self.catalog.replace([tool])

        tool["inputSchema"]["type"] = "array"

        stored = self.catalog.get_tool(
            tool["name"]
        )

        self.assertEqual(
            stored["inputSchema"]["type"],
            "object",
        )

    def test_get_tool_returns_copy(self):
        tool = create_tool()

        self.catalog.replace([tool])

        stored = self.catalog.get_tool(
            tool["name"]
        )

        stored["name"] = "modified"

        self.assertTrue(
            self.catalog.has_tool(tool["name"])
        )

        self.assertEqual(
            self.catalog.get_tool(
                tool["name"]
            )["name"],
            tool["name"],
        )

    def test_list_tools_returns_copy(self):
        self.catalog.replace([create_tool()])

        tools = self.catalog.list_tools()

        tools.clear()

        self.assertEqual(
            len(self.catalog),
            1,
        )

    def test_invalid_replacement_preserves_catalog(self):
        self.catalog.replace([
            create_tool("original"),
        ])

        with self.assertRaises(
            ToolDiscoveryError
        ):
            self.catalog.replace([
                create_tool("new_tool"),
                {"name": "invalid"},
            ])

        self.assertTrue(
            self.catalog.has_tool("original")
        )

        self.assertFalse(
            self.catalog.has_tool("new_tool")
        )


if __name__ == "__main__":
    unittest.main()
