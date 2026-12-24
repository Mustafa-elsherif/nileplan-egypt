"""An MCP server, so that an assistant can answer about the Delta's rice from measured numbers.

It only reads files that come with the package. It has no way to look up a single field.
"""

from __future__ import annotations

import json
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from . import answers

Place = Annotated[str, Field(max_length=60, description="A Delta governorate, Arabic or English")]
Cover = Annotated[float, Field(ge=0, le=1, description="Part of the ground that plants hide")]


def build() -> MCPServer:
    server = MCPServer(
        "nileplan",
        instructions=(
            "Rice area, crop water and next season's plan for Egypt's Nile Delta, measured from "
            "satellite pictures. Give the range with every area, and say that water here is what "
            "evaporates, not what is pumped. The plan is a proposal; the ministry decides."
        ),
    )

    @server.tool()
    def rice_grown(governorate: Place = "") -> str:
        """Feddans of rice grown in 2026, with the range, the licensed area, and what a feddan of
        rice and of other summer crops drank. Leave the governorate empty for the whole Delta."""
        return _say(answers.rice(governorate or None))

    @server.tool()
    def water_this_week(governorate: Place, cover: Cover, standing_water: bool = False) -> str:
        """Cubic metres that one feddan drinks in a week, with the weather of the last bulletin."""
        return _say(answers.thirst(governorate, cover, standing_water))

    @server.tool()
    def next_season(governorate: Place = "") -> str:
        """What the plan proposes for next season: feddans, how much of the salt belt is washed,
        and how many blocks of canals open."""
        return _say(answers.next_season(governorate or None))

    return server


def _say(answer: dict) -> str:
    return json.dumps(answer, ensure_ascii=False)
