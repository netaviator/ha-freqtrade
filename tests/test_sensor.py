"""Tests for custom_components.freqtrade.sensor."""
from custom_components.freqtrade.models import OpenTrade
from custom_components.freqtrade.sensor import FreqtradeStateSensor, FreqtradeOpenTradesSensor, FreqtradeBalanceSensor, FreqtradeTotalProfitSensor
from tests.conftest import make_snapshot


async def test_state_sensor_reports_state_and_attributes(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(
        state="paused", dry_run=False, stake_currency="EUR", max_open_trades=5
    )
    sensor = FreqtradeStateSensor(freqtrade_coordinator, freqtrade_entry)

    assert sensor.unique_id == f"{freqtrade_entry.entry_id}_state"
    assert sensor.native_value == "paused"
    assert sensor.extra_state_attributes == {
        "dry_run": False,
        "stake_currency": "EUR",
        "max_open_trades": 5,
    }
    assert sensor.device_info["identifiers"] == {("freqtrade", freqtrade_entry.entry_id)}


async def test_open_trades_sensor_counts_and_lists_trades(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(
        open_trades=[
            OpenTrade(
                trade_id=1,
                pair="BTC/USDT",
                profit_pct=0.02,
                profit_abs=4.0,
                stake_amount=200.0,
                open_date="2026-08-27T00:00:00Z",
            )
        ]
    )
    sensor = FreqtradeOpenTradesSensor(freqtrade_coordinator, freqtrade_entry)

    assert sensor.unique_id == f"{freqtrade_entry.entry_id}_open_trades"
    assert sensor.native_value == 1
    assert sensor.extra_state_attributes == {
        "trades": [
            {
                "trade_id": 1,
                "pair": "BTC/USDT",
                "profit_pct": 0.02,
                "profit_abs": 4.0,
                "stake_amount": 200.0,
                "open_date": "2026-08-27T00:00:00Z",
            }
        ]
    }


async def test_total_profit_sensor(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(
        total_profit_abs=42.0, total_profit_pct=3.2, profit_closed_coin=10.0, winrate=0.75
    )
    sensor = FreqtradeTotalProfitSensor(freqtrade_coordinator, freqtrade_entry)

    assert sensor.unique_id == f"{freqtrade_entry.entry_id}_total_profit"
    assert sensor.native_value == 42.0
    assert sensor.extra_state_attributes == {
        "profit_pct": 3.2,
        "profit_closed_coin": 10.0,
        "winrate": 0.75,
    }


async def test_balance_sensor(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(
        balance_total=1234.5,
        balance_currency="USDT",
        balance_per_currency=[{"currency": "USDT", "balance": 1234.5}],
    )
    sensor = FreqtradeBalanceSensor(freqtrade_coordinator, freqtrade_entry)

    assert sensor.unique_id == f"{freqtrade_entry.entry_id}_balance"
    assert sensor.native_value == 1234.5
    assert sensor.native_unit_of_measurement == "USDT"
    assert sensor.extra_state_attributes == {
        "balance_per_currency": [{"currency": "USDT", "balance": 1234.5}]
    }


from custom_components.freqtrade.models import PeriodProfit
from custom_components.freqtrade.sensor import (
    FreqtradeDailyProfitSensor,
    FreqtradeMonthlyProfitSensor,
    FreqtradeWeeklyProfitSensor,
)


async def test_daily_profit_sensor_uses_most_recent_entry(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(
        daily=[
            PeriodProfit(date="2026-08-27", profit_abs=5.0, profit_pct=0.01, trade_count=2),
            PeriodProfit(date="2026-08-26", profit_abs=3.0, profit_pct=0.02, trade_count=1),
        ]
    )
    sensor = FreqtradeDailyProfitSensor(freqtrade_coordinator, freqtrade_entry)

    assert sensor.unique_id == f"{freqtrade_entry.entry_id}_daily_profit"
    assert sensor.native_value == 5.0
    assert sensor.extra_state_attributes == {
        "history": [
            {"date": "2026-08-27", "profit_abs": 5.0, "profit_pct": 0.01, "trade_count": 2},
            {"date": "2026-08-26", "profit_abs": 3.0, "profit_pct": 0.02, "trade_count": 1},
        ]
    }


async def test_daily_profit_sensor_none_when_no_history(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(daily=[])
    sensor = FreqtradeDailyProfitSensor(freqtrade_coordinator, freqtrade_entry)
    assert sensor.native_value is None


async def test_weekly_and_monthly_profit_sensors_use_their_own_period(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(
        weekly=[PeriodProfit(date="2026-W34", profit_abs=20.0, profit_pct=0.1, trade_count=5)],
        monthly=[PeriodProfit(date="2026-08", profit_abs=80.0, profit_pct=0.3, trade_count=15)],
    )
    weekly = FreqtradeWeeklyProfitSensor(freqtrade_coordinator, freqtrade_entry)
    monthly = FreqtradeMonthlyProfitSensor(freqtrade_coordinator, freqtrade_entry)

    assert weekly.unique_id == f"{freqtrade_entry.entry_id}_weekly_profit"
    assert weekly.native_value == 20.0
    assert monthly.unique_id == f"{freqtrade_entry.entry_id}_monthly_profit"
    assert monthly.native_value == 80.0


from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freqtrade.const import DOMAIN
from tests.conftest import ENTRY_DATA


async def test_sensor_platform_creates_expected_entity_ids(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="user", title="My Bot"
    )
    entry.add_to_hass(hass)

    with patch(
        "custom_components.freqtrade.coordinator.FreqtradeCoordinator._async_update_data",
        return_value=make_snapshot(),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    for suffix in (
        "state",
        "open_trades",
        "total_profit",
        "balance",
        "daily_profit",
        "weekly_profit",
        "monthly_profit",
    ):
        assert hass.states.get(f"sensor.my_bot_{suffix}") is not None, suffix
