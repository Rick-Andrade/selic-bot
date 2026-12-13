
import unittest

from unittest.mock import Mock

from selicbot.tools.bcb_client import (
    BCBClient,
    BCBClientError,
)

from selicbot.tools.selic import SelicTools

from selicbot.mcp.tool_registry import (
    ToolRegistry,
    InvalidToolArgumentsError,
)


class TestSelicTools(unittest.TestCase):

    def setUp(self):
        self.bcb = Mock(spec=BCBClient)

        self.bcb.get_latest_value.return_value = {
            "date": "2026-12-01",
            "value": 12.5,
        }

        self.bcb.get_latest_observations.return_value = [
            {
                "date": "2026-12-01",
                "value": 12.5,
            },
            {
                "date": "2026-12-02",
                "value": 12.5,
            },
        ]

        self.tools = SelicTools(self.bcb)

    def test_current_selic(self):
        result = self.tools.get_current_selic()

        self.assertEqual(result["rate"], 12.5)
        self.assertEqual(result["date"], "2026-12-01")
        self.assertEqual(result["series_id"], 432)
        self.assertEqual(result["unit"], "% per year")

    def test_current_selic_source(self):
        result = self.tools.get_current_selic()

        self.assertEqual(
            result["source"],
            "Banco Central do Brasil - SGS",
        )

    def test_current_selic_series(self):
        self.tools.get_current_selic()

        self.bcb.get_latest_value.assert_called_once_with(
            432
        )

    def test_selic_history(self):
        result = self.tools.get_selic_history(count=2)

        self.assertEqual(result["count"], 2)
        self.assertEqual(
            len(result["observations"]),
            2,
        )

    def test_history_default_count(self):
        self.tools.get_selic_history()

        self.bcb.get_latest_observations.assert_called_once_with(
            series_id=432,
            count=30,
        )

    def test_history_custom_count(self):
        self.tools.get_selic_history(count=90)

        self.bcb.get_latest_observations.assert_called_once_with(
            series_id=432,
            count=90,
        )

    def test_history_invalid_count(self):
        for count in (0, -1, 366, True, "30", 1.5):
            with self.subTest(count=count):
                with self.assertRaises(ValueError):
                    self.tools.get_selic_history(count)

        self.bcb.get_latest_observations.assert_not_called()

    def test_history_chronological_order(self):
        self.bcb.get_latest_observations.return_value = [
            {
                "date": "2026-12-02",
                "value": 12.5,
            },
            {
                "date": "2026-12-01",
                "value": 12.5,
            },
        ]

        result = self.tools.get_selic_history(2)

        self.assertEqual(
            result["observations"][0]["date"],
            "2026-12-01",
        )

    def test_bcb_failure(self):
        self.bcb.get_latest_value.side_effect = (
            BCBClientError("API unavailable")
        )

        with self.assertRaises(BCBClientError):
            self.tools.get_current_selic()

    def test_register_tools(self):
        registry = ToolRegistry()

        self.tools.register(registry)

        self.assertTrue(
            registry.has_tool("get_current_selic")
        )

        self.assertTrue(
            registry.has_tool("get_selic_history")
        )

        self.assertEqual(
            len(registry.list_tools()),
            2,
        )

    def test_call_current_selic_from_registry(self):
        registry = ToolRegistry()

        self.tools.register(registry)

        result = registry.call("get_current_selic")

        self.assertEqual(result["rate"], 12.5)

    def test_call_history_from_registry(self):
        registry = ToolRegistry()

        self.tools.register(registry)

        result = registry.call(
            "get_selic_history",
            {"count": 2},
        )

        self.assertEqual(result["count"], 2)

    def test_invalid_argument_from_registry(self):
        registry = ToolRegistry()

        self.tools.register(registry)

        with self.assertRaises(InvalidToolArgumentsError):
            registry.call(
                "get_selic_history",
                {"count": "30"},
            )

    def test_unexpected_argument_from_registry(self):
        registry = ToolRegistry()

        self.tools.register(registry)

        with self.assertRaises(InvalidToolArgumentsError):
            registry.call(
                "get_current_selic",
                {"unexpected": True},
            )


if __name__ == "__main__":
    unittest.main()
