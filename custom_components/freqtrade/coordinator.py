"""Data update coordinator for one Freqtrade bot."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import CannotConnect, FreqtradeClient, InvalidAuth
from .const import (
    DEFAULT_DAILY_DAYS,
    DEFAULT_MONTHLY_MONTHS,
    DEFAULT_WEEKLY_WEEKS,
    UPDATE_INTERVAL_SECONDS,
)
from .models import FreqtradeSnapshot

_LOGGER = logging.getLogger(__name__)


class FreqtradeCoordinator(DataUpdateCoordinator[FreqtradeSnapshot]):
    """Polls one Freqtrade bot and assembles a FreqtradeSnapshot."""

    def __init__(self, hass: HomeAssistant, client: FreqtradeClient, entry_title: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"Freqtrade ({entry_title})",
            update_interval=timedelta(seconds=UPDATE_INTERVAL_SECONDS),
        )
        self._client = client

    async def _async_update_data(self) -> FreqtradeSnapshot:
        try:
            (
                show_config,
                open_trades,
                profit,
                balance,
                daily,
                weekly,
                monthly,
            ) = await asyncio.gather(
                self._client.async_get_show_config(),
                self._client.async_get_status(),
                self._client.async_get_profit(),
                self._client.async_get_balance(),
                self._client.async_get_daily(DEFAULT_DAILY_DAYS),
                self._client.async_get_weekly(DEFAULT_WEEKLY_WEEKS),
                self._client.async_get_monthly(DEFAULT_MONTHLY_MONTHS),
            )
            return self._assemble_snapshot(
                show_config, open_trades, profit, balance, daily, weekly, monthly
            )
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed("Freqtrade rejected the stored credentials") from err
        except CannotConnect as err:
            raise UpdateFailed(f"Cannot reach Freqtrade: {err}") from err
        except Exception as err:  # unexpected response shape, etc.
            raise UpdateFailed(f"Unexpected error updating Freqtrade data: {err}") from err

    @staticmethod
    def _assemble_snapshot(
        show_config: dict[str, Any],
        open_trades: list[Any],
        profit: dict[str, Any],
        balance: dict[str, Any],
        daily: list[Any],
        weekly: list[Any],
        monthly: list[Any],
    ) -> FreqtradeSnapshot:
        state = show_config.get("state", "unknown") or "unknown"
        return FreqtradeSnapshot(
            state=state if state in ("running", "stopped", "paused") else "unknown",
            dry_run=bool(show_config.get("dry_run", False)),
            stake_currency=show_config.get("stake_currency", ""),
            max_open_trades=int(show_config.get("max_open_trades") or 0),
            open_trades=open_trades,
            total_profit_abs=float(profit.get("profit_all_coin") or 0.0),
            total_profit_pct=float(profit.get("profit_all_percent") or 0.0),
            profit_closed_coin=float(profit.get("profit_closed_coin") or 0.0),
            winrate=float(profit["winrate"]) if profit.get("winrate") is not None else None,
            balance_total=float(balance.get("total") or 0.0),
            balance_currency=balance.get("stake", ""),
            balance_per_currency=list(balance.get("currencies") or []),
            daily=daily,
            weekly=weekly,
            monthly=monthly,
        )
