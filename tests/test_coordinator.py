"""Tests for custom_components.freqtrade.coordinator."""
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.freqtrade.client import CannotConnect, InvalidAuth
from custom_components.freqtrade.coordinator import FreqtradeCoordinator
from custom_components.freqtrade.models import OpenTrade, PeriodProfit


def _mock_client() -> AsyncMock:
    client = AsyncMock()
    client.async_get_show_config.return_value = {
        "state": "running",
        "dry_run": True,
        "stake_currency": "USDT",
        "max_open_trades": 3,
    }
    client.async_get_status.return_value = [
        OpenTrade(
            trade_id=1,
            pair="BTC/USDT",
            profit_pct=0.02,
            profit_abs=4.0,
            stake_amount=200.0,
            open_date="2026-08-27T00:00:00Z",
        )
    ]
    client.async_get_profit.return_value = {
        "profit_closed_coin": 12.0,
        "profit_all_coin": 4.0,
        "profit_all_percent": 1.5,
        "winrate": 0.6,
    }
    client.async_get_balance.return_value = {
        "total": 1000.0,
        "stake": "USDT",
        "currencies": [{"currency": "USDT", "balance": 1000.0}],
    }
    client.async_get_daily.return_value = [
        PeriodProfit(date="2026-08-27", profit_abs=1.0, profit_pct=0.01, trade_count=1)
    ]
    client.async_get_weekly.return_value = []
    client.async_get_monthly.return_value = []
    return client


async def test_update_data_assembles_snapshot(hass):
    client = _mock_client()
    coordinator = FreqtradeCoordinator(hass, client, "My Bot")

    snapshot = await coordinator._async_update_data()

    assert snapshot.state == "running"
    assert snapshot.dry_run is True
    assert snapshot.stake_currency == "USDT"
    assert snapshot.max_open_trades == 3
    assert snapshot.open_trades[0].pair == "BTC/USDT"
    assert snapshot.total_profit_abs == 4.0
    assert snapshot.total_profit_pct == 1.5
    assert snapshot.profit_closed_coin == 12.0
    assert snapshot.winrate == 0.6
    assert snapshot.balance_total == 1000.0
    assert snapshot.balance_currency == "USDT"
    assert snapshot.balance_per_currency == [{"currency": "USDT", "balance": 1000.0}]
    assert snapshot.daily[0].date == "2026-08-27"
    assert snapshot.weekly == []
    assert snapshot.monthly == []


async def test_update_data_defaults_unknown_state(hass):
    client = _mock_client()
    client.async_get_show_config.return_value = {}
    coordinator = FreqtradeCoordinator(hass, client, "My Bot")

    snapshot = await coordinator._async_update_data()

    assert snapshot.state == "unknown"
    assert snapshot.dry_run is False
    assert snapshot.max_open_trades == 0


async def test_update_data_invalid_auth_raises_config_entry_auth_failed(hass):
    client = _mock_client()
    client.async_get_show_config.side_effect = InvalidAuth("bad creds")
    coordinator = FreqtradeCoordinator(hass, client, "My Bot")

    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


async def test_update_data_cannot_connect_raises_update_failed(hass):
    client = _mock_client()
    client.async_get_status.side_effect = CannotConnect("network down")
    coordinator = FreqtradeCoordinator(hass, client, "My Bot")

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_update_data_unexpected_error_raises_update_failed(hass):
    client = _mock_client()
    client.async_get_profit.side_effect = KeyError("total_profit")
    coordinator = FreqtradeCoordinator(hass, client, "My Bot")

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_update_data_assemble_failure_raises_update_failed(hass):
    client = _mock_client()
    client.async_get_profit.return_value = {"winrate": "not-a-number"}
    coordinator = FreqtradeCoordinator(hass, client, "My Bot")

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
