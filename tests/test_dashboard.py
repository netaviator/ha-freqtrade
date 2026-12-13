"""The example dashboard must match the entities the integration creates."""
import re
from pathlib import Path

import pytest
import yaml
from aioresponses import aioresponses
from homeassistant.helpers.template import Template
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freqtrade.const import DOMAIN

from .test_integration import BASE_URL, ENTRY_DATA, _mock_all_endpoints

DASHBOARD = Path(__file__).parent.parent / "dashboards" / "freqtrade.yaml"
ENTITY_ID = re.compile(r"\b(?:sensor|binary_sensor|switch|button)\.my_bot_[a-z_]+")

TRADE = {"trade_id": 7, "pair": "BTC/USDT", "profit_pct": 1.234, "profit_abs": 4.5,
         "stake_amount": 100.0, "open_date": "2026-12-13 10:00:00"}
LOSER = {**TRADE, "trade_id": 8, "pair": "ETH/USDT", "profit_pct": -2.0, "profit_abs": -3.0}
DAY = {"date": "2026-12-13", "abs_profit": 12.5, "trade_count": 3}


def _load_dashboard() -> tuple[str, dict]:
    text = DASHBOARD.read_text().replace("YOUR_BOT", "my_bot")
    return text, yaml.safe_load(text)


def _cards(node):
    if isinstance(node, dict):
        if "type" in node:
            yield node
        for value in node.values():
            yield from _cards(value)
    elif isinstance(node, list):
        for item in node:
            yield from _cards(item)


async def _setup_bot(hass, trades, days):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user", title="My Bot")
    entry.add_to_hass(hass)
    with aioresponses() as mocked:
        mocked.get(f"{BASE_URL}/api/v1/status", payload=trades, repeat=True)
        for path, scale in (("daily", 7), ("weekly", 8), ("monthly", 6)):
            mocked.get(
                f"{BASE_URL}/api/v1/{path}?timescale={scale}",
                payload={"data": days},
                repeat=True,
            )
        _mock_all_endpoints(mocked)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


def _render_markdown(hass) -> str:
    _, dashboard = _load_dashboard()
    return "\n".join(
        str(Template(card["content"], hass).async_render(parse_result=False))
        for card in _cards(dashboard)
        if card["type"] == "markdown"
    )


async def test_every_referenced_entity_exists(hass):
    await _setup_bot(hass, [], [])
    text, _ = _load_dashboard()

    referenced = set(ENTITY_ID.findall(text))

    assert referenced
    assert [e for e in sorted(referenced) if hass.states.get(e) is None] == []


async def test_tables_render_trades_and_history(hass):
    await _setup_bot(hass, [TRADE, LOSER], [DAY])

    rendered = _render_markdown(hass)

    # Adjacent lines: a blank line between rows would break the table.
    assert "|---|---:|---:|\n| 🟢 BTC/USDT | 1.23% | 4.50 |\n| 🔴 ETH/USDT | -2.00% | -3.00 |" in rendered
    assert "| 2026-12-13 | 12.50 | 3 |" in rendered


async def test_tables_render_when_there_is_no_data(hass):
    await _setup_bot(hass, [], [])

    rendered = _render_markdown(hass)

    assert "No open trades" in rendered
    assert "No data yet" in rendered


async def test_every_control_asks_for_confirmation(hass):
    _, dashboard = _load_dashboard()
    controls = [
        card
        for card in _cards(dashboard)
        if str(card.get("entity", "")).startswith(("switch.", "button."))
    ]

    assert len(controls) == 5
    for card in controls:
        assert "confirmation" in card["tap_action"], card["entity"]
        if card["type"] == "tile":
            assert "confirmation" in card["icon_tap_action"], card["entity"]
