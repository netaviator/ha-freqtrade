"""Tests for custom_components.freqtrade.button."""
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.freqtrade.button import (
    FreqtradeForceExitAllButton,
    FreqtradeReloadConfigButton,
    FreqtradeStopBuyButton,
)
from custom_components.freqtrade.client import CannotConnect


async def test_stop_buy_button_presses_client(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    button = FreqtradeStopBuyButton(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    assert button.unique_id == f"{freqtrade_entry.entry_id}_stop_buy"
    await button.async_press()

    freqtrade_client.async_stop_buy.assert_awaited_once()
    freqtrade_coordinator.async_request_refresh.assert_awaited_once()


async def test_reload_config_button_presses_client(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    button = FreqtradeReloadConfigButton(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    assert button.unique_id == f"{freqtrade_entry.entry_id}_reload_config"
    await button.async_press()

    freqtrade_client.async_reload_config.assert_awaited_once()
    freqtrade_coordinator.async_request_refresh.assert_awaited_once()


async def test_force_exit_all_button_presses_client_with_all(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    button = FreqtradeForceExitAllButton(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    assert button.unique_id == f"{freqtrade_entry.entry_id}_force_exit_all"
    await button.async_press()

    freqtrade_client.async_force_exit.assert_awaited_once_with(trade_id="all")
    freqtrade_coordinator.async_request_refresh.assert_awaited_once()


async def test_stop_buy_button_wraps_client_error(freqtrade_coordinator, freqtrade_entry, freqtrade_client):
    freqtrade_coordinator.async_request_refresh = AsyncMock()
    freqtrade_client.async_stop_buy.side_effect = CannotConnect("bot unreachable")
    button = FreqtradeStopBuyButton(freqtrade_coordinator, freqtrade_entry, freqtrade_client)

    with pytest.raises(HomeAssistantError, match="bot unreachable"):
        await button.async_press()

    freqtrade_coordinator.async_request_refresh.assert_not_awaited()
