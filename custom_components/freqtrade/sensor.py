"""Sensor platform for the Freqtrade integration."""
from __future__ import annotations

from dataclasses import asdict

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import FreqtradeEntity


class FreqtradeStateSensor(FreqtradeEntity, SensorEntity):
    """The bot's run state: running/stopped/paused/unknown."""

    _attr_translation_key = "state"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_state"

    @property
    def native_value(self) -> str:
        return self.coordinator.data.state

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        data = self.coordinator.data
        return {
            "dry_run": data.dry_run,
            "stake_currency": data.stake_currency,
            "max_open_trades": data.max_open_trades,
        }


class FreqtradeOpenTradesSensor(FreqtradeEntity, SensorEntity):
    """Count of currently-open trades, with the full list as an attribute."""

    _attr_translation_key = "open_trades"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_open_trades"

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.open_trades)

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {"trades": [asdict(trade) for trade in self.coordinator.data.open_trades]}


class FreqtradeTotalProfitSensor(FreqtradeEntity, SensorEntity):
    """Total profit in the bot's stake currency."""

    _attr_translation_key = "total_profit"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_total_profit"

    @property
    def native_unit_of_measurement(self) -> str:
        return self.coordinator.data.stake_currency

    @property
    def native_value(self) -> float:
        return self.coordinator.data.total_profit_abs

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        data = self.coordinator.data
        return {
            "profit_pct": data.total_profit_pct,
            "profit_closed_coin": data.profit_closed_coin,
            "winrate": data.winrate,
        }


class FreqtradeBalanceSensor(FreqtradeEntity, SensorEntity):
    """Total balance in the bot's stake currency, with a per-currency breakdown."""

    _attr_translation_key = "balance"

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_balance"

    @property
    def native_unit_of_measurement(self) -> str:
        return self.coordinator.data.balance_currency

    @property
    def native_value(self) -> float:
        return self.coordinator.data.balance_total

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {"balance_per_currency": self.coordinator.data.balance_per_currency}


class _FreqtradePeriodProfitSensor(FreqtradeEntity, SensorEntity):
    """Base for the daily/weekly/monthly profit sensors — one period each."""

    _period_attr: str

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_{self._period_attr}_profit"
        self._attr_translation_key = f"{self._period_attr}_profit"

    @property
    def _history(self) -> list:
        return getattr(self.coordinator.data, self._period_attr)

    @property
    def native_value(self) -> float | None:
        history = self._history
        return history[0].profit_abs if history else None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {"history": [asdict(period) for period in self._history]}


class FreqtradeDailyProfitSensor(_FreqtradePeriodProfitSensor):
    _period_attr = "daily"


class FreqtradeWeeklyProfitSensor(_FreqtradePeriodProfitSensor):
    _period_attr = "weekly"


class FreqtradeMonthlyProfitSensor(_FreqtradePeriodProfitSensor):
    _period_attr = "monthly"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        [
            FreqtradeStateSensor(coordinator, entry),
            FreqtradeOpenTradesSensor(coordinator, entry),
            FreqtradeTotalProfitSensor(coordinator, entry),
            FreqtradeBalanceSensor(coordinator, entry),
            FreqtradeDailyProfitSensor(coordinator, entry),
            FreqtradeWeeklyProfitSensor(coordinator, entry),
            FreqtradeMonthlyProfitSensor(coordinator, entry),
        ]
    )
