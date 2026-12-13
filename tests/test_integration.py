# tests/test_integration.py
"""End-to-end smoke test: one config entry setup creates every entity."""
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import entity_registry as er
from aioresponses import aioresponses
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freqtrade.const import CONF_BASE_URL, DOMAIN

BASE_URL = "http://freqtrade.local:8080"
ENTRY_DATA = {CONF_BASE_URL: BASE_URL, CONF_USERNAME: "user", CONF_PASSWORD: "pass"}

EXPECTED_UNIQUE_ID_SUFFIXES = [
    "state",
    "open_trades",
    "total_profit",
    "balance",
    "daily_profit",
    "weekly_profit",
    "monthly_profit",
    "running",
    "trading",
    "paused",
    "stop_buy",
    "reload_config",
    "force_exit_all",
]

# Real entity_ids, not just unique_ids — Plan 3's final review found that
# unique_id-only assertions don't catch a missing entity-translation-string
# bug (entities register but get garbage entity_ids like "sensor.my_bot_none"
# in a real HA instance). Plans 3/4 each closed that gap for their own
# platforms with a real-platform-setup test; this capstone asserts the same
# thing across every platform at once, with entry.title == "My Bot" (below).
EXPECTED_ENTITY_IDS = [
    "sensor.my_bot_state",
    "sensor.my_bot_open_trades",
    "sensor.my_bot_total_profit",
    "sensor.my_bot_balance",
    "sensor.my_bot_daily_profit",
    "sensor.my_bot_weekly_profit",
    "sensor.my_bot_monthly_profit",
    "binary_sensor.my_bot_running",
    "switch.my_bot_trading",
    "switch.my_bot_paused",
    "button.my_bot_stop_buy",
    "button.my_bot_reload_config",
    "button.my_bot_force_exit_all",
]


def _mock_all_endpoints(mocked: aioresponses) -> None:
    mocked.post(
        f"{BASE_URL}/api/v1/token/login",
        payload={"access_token": "a", "refresh_token": "r"},
        repeat=True,
    )
    mocked.get(
        f"{BASE_URL}/api/v1/show_config",
        payload={
            "state": "running",
            "dry_run": True,
            "stake_currency": "USDT",
            "max_open_trades": 3,
        },
        repeat=True,
    )
    mocked.get(f"{BASE_URL}/api/v1/status", payload=[], repeat=True)
    mocked.get(f"{BASE_URL}/api/v1/profit", payload={}, repeat=True)
    mocked.get(f"{BASE_URL}/api/v1/balance", payload={}, repeat=True)
    mocked.get(f"{BASE_URL}/api/v1/daily?timescale=7", payload={"data": []}, repeat=True)
    mocked.get(f"{BASE_URL}/api/v1/weekly?timescale=8", payload={"data": []}, repeat=True)
    mocked.get(f"{BASE_URL}/api/v1/monthly?timescale=6", payload={"data": []}, repeat=True)


async def test_setup_entry_creates_every_entity(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user", title="My Bot")
    entry.add_to_hass(hass)

    with aioresponses() as mocked:
        _mock_all_endpoints(mocked)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    registry = er.async_get(hass)
    unique_ids = {
        e.unique_id for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    for suffix in EXPECTED_UNIQUE_ID_SUFFIXES:
        assert f"{entry.entry_id}_{suffix}" in unique_ids, f"missing entity for {suffix}"
    for entity_id in EXPECTED_ENTITY_IDS:
        assert hass.states.get(entity_id) is not None, entity_id
    assert hass.states.get("sensor.my_bot_state").state == "running"
    assert hass.states.get("binary_sensor.my_bot_running").state == "on"


async def test_unload_entry_removes_everything(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user", title="My Bot")
    entry.add_to_hass(hass)

    with aioresponses() as mocked:
        _mock_all_endpoints(mocked)
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    assert entry.entry_id not in hass.data.get(DOMAIN, {})
