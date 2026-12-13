"""Tests for custom_components.freqtrade's setup/unload entry points."""
from unittest.mock import patch

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freqtrade.const import CONF_BASE_URL, DOMAIN

ENTRY_DATA = {
    CONF_BASE_URL: "http://freqtrade.local:8080",
    CONF_USERNAME: "user",
    CONF_PASSWORD: "pass",
}


async def test_setup_entry_stores_client_and_coordinator(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user")
    entry.add_to_hass(hass)

    # This test isolates "does setup wire hass.data correctly" from platform
    # forwarding by mocking async_forward_entry_setups — the real forwarding
    # path is covered separately by test_platform_setup_creates_switch_and_button_entity_ids.
    with (
        patch(
            "custom_components.freqtrade.coordinator.FreqtradeCoordinator._async_update_data",
            return_value=None,
        ),
        patch(
            "homeassistant.config_entries.ConfigEntries.async_forward_entry_setups",
            return_value=None,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    stored = hass.data[DOMAIN][entry.entry_id]
    assert "client" in stored
    assert "coordinator" in stored
    assert "session" in stored


async def test_unload_entry_closes_session(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user")
    entry.add_to_hass(hass)

    # See note in test_setup_entry_stores_client_and_coordinator above.
    with (
        patch(
            "custom_components.freqtrade.coordinator.FreqtradeCoordinator._async_update_data",
            return_value=None,
        ),
        patch(
            "homeassistant.config_entries.ConfigEntries.async_forward_entry_setups",
            return_value=None,
        ),
    ):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    session = hass.data[DOMAIN][entry.entry_id]["session"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert session.closed
    assert entry.entry_id not in hass.data.get(DOMAIN, {})


async def test_setup_entry_closes_session_on_first_refresh_failure(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user")
    entry.add_to_hass(hass)

    created_sessions = []
    original_init = aiohttp.ClientSession.__init__

    def _track_init(self, *args, **kwargs):
        created_sessions.append(self)
        return original_init(self, *args, **kwargs)

    with (
        patch(
            "custom_components.freqtrade.coordinator.FreqtradeCoordinator._async_update_data",
            side_effect=UpdateFailed("boom"),
        ),
        patch.object(aiohttp.ClientSession, "__init__", _track_init),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert created_sessions
    assert created_sessions[0].closed
    assert entry.entry_id not in hass.data.get(DOMAIN, {})


async def test_setup_entry_closes_session_on_forward_setup_failure(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user")
    entry.add_to_hass(hass)

    created_sessions = []
    original_init = aiohttp.ClientSession.__init__

    def _track_init(self, *args, **kwargs):
        created_sessions.append(self)
        return original_init(self, *args, **kwargs)

    with (
        patch(
            "custom_components.freqtrade.coordinator.FreqtradeCoordinator._async_update_data",
            return_value=None,
        ),
        patch(
            "homeassistant.config_entries.ConfigEntries.async_forward_entry_setups",
            side_effect=RuntimeError("boom"),
        ),
        patch.object(aiohttp.ClientSession, "__init__", _track_init),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert created_sessions
    assert created_sessions[0].closed
    assert entry.entry_id not in hass.data.get(DOMAIN, {})


async def test_coordinator_auth_failure_triggers_reauth_flow(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user")
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.freqtrade.coordinator.FreqtradeCoordinator._async_update_data",
            side_effect=ConfigEntryAuthFailed("bad creds"),
        ),
        patch(
            "homeassistant.config_entries.ConfigEntries.async_forward_entry_setups",
            return_value=None,
        ),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    reauth_flows = [
        flow
        for flow in hass.config_entries.flow.async_progress()
        if flow["context"].get("source") == "reauth"
        and flow["context"].get("entry_id") == entry.entry_id
    ]
    assert reauth_flows, "expected a reauth flow to have been started"


from tests.conftest import make_snapshot


async def test_platform_setup_creates_switch_and_button_entity_ids(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=ENTRY_DATA, unique_id="user", title="My Bot")
    entry.add_to_hass(hass)

    with patch(
        "custom_components.freqtrade.coordinator.FreqtradeCoordinator._async_update_data",
        return_value=make_snapshot(),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    for entity_id in (
        "switch.my_bot_trading",
        "switch.my_bot_paused",
        "button.my_bot_stop_buy",
        "button.my_bot_reload_config",
        "button.my_bot_force_exit_all",
    ):
        assert hass.states.get(entity_id) is not None, entity_id

    assert hass.services.has_service(DOMAIN, "force_exit")
    assert hass.services.has_service(DOMAIN, "force_enter")
