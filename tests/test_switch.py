"""Tests for custom_components.freqtrade.switch."""
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.freqtrade.client import CannotConnect
from custom_components.freqtrade.switch import FreqtradeTradingSwitch, FreqtradePausedSwitch
from tests.conftest import make_snapshot


async def test_trading_switch_on_when_not_stopped(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.data = make_snapshot(state="running")
    switch = FreqtradeTradingSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    assert switch.unique_id == f"{freqtrade_entry.entry_id}_trading"
    assert switch.is_on is True


async def test_trading_switch_off_when_stopped(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.data = make_snapshot(state="stopped")
    switch = FreqtradeTradingSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)
    assert switch.is_on is False


async def test_trading_switch_turn_on_calls_start_and_refreshes(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    switch = FreqtradeTradingSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    await switch.async_turn_on()

    freqtrade_client.async_start.assert_awaited_once()
    freqtrade_coordinator.async_request_refresh.assert_awaited_once()


async def test_trading_switch_turn_off_calls_stop_and_refreshes(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    switch = FreqtradeTradingSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    await switch.async_turn_off()

    freqtrade_client.async_stop.assert_awaited_once()
    freqtrade_coordinator.async_request_refresh.assert_awaited_once()


async def test_paused_switch_reflects_paused_state(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.data = make_snapshot(state="paused")
    switch = FreqtradePausedSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    assert switch.unique_id == f"{freqtrade_entry.entry_id}_paused"
    assert switch.is_on is True


async def test_paused_switch_off_when_running(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.data = make_snapshot(state="running")
    switch = FreqtradePausedSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)
    assert switch.is_on is False


async def test_paused_switch_turn_on_calls_pause(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    switch = FreqtradePausedSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    await switch.async_turn_on()

    freqtrade_client.async_pause.assert_awaited_once()
    freqtrade_coordinator.async_request_refresh.assert_awaited_once()


async def test_paused_switch_turn_off_calls_start(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    switch = FreqtradePausedSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    await switch.async_turn_off()

    freqtrade_client.async_start.assert_awaited_once()
    freqtrade_coordinator.async_request_refresh.assert_awaited_once()


async def test_trading_switch_turn_on_wraps_client_error(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    freqtrade_client.async_start.side_effect = CannotConnect("Can't go short on Spot markets")
    switch = FreqtradeTradingSwitch(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    with pytest.raises(HomeAssistantError, match="Can't go short on Spot markets"):
        await switch.async_turn_on()

    freqtrade_coordinator.async_request_refresh.assert_not_awaited()
