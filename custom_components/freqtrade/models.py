"""Frozen data models shared between the client, coordinator, and entities."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True)
class OpenTrade:
    """One currently-open Freqtrade trade."""

    trade_id: int
    pair: str
    profit_pct: float
    profit_abs: float
    stake_amount: float
    open_date: str


@dataclass(frozen=True)
class PeriodProfit:
    """Profit for one day/week/month period."""

    date: str
    profit_abs: float
    profit_pct: float
    trade_count: int


@dataclass(frozen=True)
class FreqtradeSnapshot:
    """One coordinator poll's worth of bot state, assembled from several endpoints."""

    state: Literal["running", "stopped", "paused", "unknown"]
    dry_run: bool
    stake_currency: str
    max_open_trades: int
    open_trades: list[OpenTrade]
    total_profit_abs: float
    total_profit_pct: float
    profit_closed_coin: float
    winrate: float | None
    balance_total: float
    balance_currency: str
    balance_per_currency: list[dict[str, Any]]
    daily: list[PeriodProfit]
    weekly: list[PeriodProfit]
    monthly: list[PeriodProfit]
