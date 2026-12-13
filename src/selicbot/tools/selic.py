
"""MCP tools for Brazilian Selic rate analysis."""

from selicbot.tools.bcb_client import BCBClient
from selicbot.mcp.tool_registry import ToolRegistry


class SelicTools:
    """Provide economic tools related to the Selic rate."""

    MAX_HISTORY_COUNT = 365

    def __init__(self, bcb_client: BCBClient):
        self._bcb = bcb_client

    def get_current_selic(self) -> dict:
        """Retrieve the latest Selic target rate."""

        observation = self._bcb.get_latest_value(
            BCBClient.SELIC_TARGET_SERIES
        )

        return {
            "indicator": "Selic target rate",
            "series_id": BCBClient.SELIC_TARGET_SERIES,
            "date": observation["date"],
            "rate": observation["value"],
            "unit": "% per year",
            "source": "Banco Central do Brasil - SGS",
        }

    def get_selic_history(
        self,
        count: int = 30,
    ) -> dict:
        """Retrieve historical Selic observations."""

        if (
            type(count) is not int
            or not 1 <= count <= self.MAX_HISTORY_COUNT
        ):
            raise ValueError(
                f"Count must be between 1 and "
                f"{self.MAX_HISTORY_COUNT}"
            )

        observations = (
            self._bcb.get_latest_observations(
                series_id=BCBClient.SELIC_TARGET_SERIES,
                count=count,
            )
        )

        observations = sorted(
            observations,
            key=lambda item: item["date"],
        )

        return {
            "indicator": "Selic target rate",
            "series_id": BCBClient.SELIC_TARGET_SERIES,
            "unit": "% per year",
            "source": "Banco Central do Brasil - SGS",
            "count": len(observations),
            "observations": observations,
        }

    def register(self, registry: ToolRegistry) -> None:
        """Register Selic tools in the MCP registry."""

        registry.register(
            name="get_current_selic",
            description=(
                "Retrieve the latest official observation "
                "of the Brazilian Selic target interest "
                "rate, expressed as a percentage per year."
            ),
            input_schema={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            handler=self.get_current_selic,
        )

        registry.register(
            name="get_selic_history",
            description=(
                "Retrieve historical observations of the "
                "Brazilian Selic target interest rate, "
                "ordered chronologically. "
                "Accepts between 1 and 365 observations."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "count": {
                        "type": "integer",
                        "description": (
                            "Number of observations "
                            "to retrieve (1 to 365). "
                            "Defaults to 30."
                        ),
                        "default": 30,
                        "minimum": 1,
                        "maximum": 365,
                    },
                },
                "additionalProperties": False,
            },
            handler=self.get_selic_history,
        )
