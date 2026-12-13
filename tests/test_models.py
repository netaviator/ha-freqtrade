"""Tests for custom_components.freqtrade.models."""
from custom_components.freqtrade.models import (
    FreqtradeSnapshot,
    OpenTrade,
    PeriodProfit,
)


def test_open_trade_is_frozen():
    trade = OpenTrade(
        trade_id=1,
        pair="BTC/USDT",
        profit_pct=0.05,
        profit_abs=12.3,
        stake_amount=100.0,
        open_date="2026-08-28T00:00:00Z",
    )
    assert trade.pair == "BTC/USDT"
    try:
        trade.pair = "ETH/USDT"  # type: ignore[misc]
    except AttributeError:
        pass
    else:
        raise AssertionError("OpenTrade should be immutable")


def test_period_profit_fields():
    period = PeriodProfit(
        date="2026-08-27", profit_abs=42.0, profit_pct=0.02, trade_count=3
    )
    assert (period.date, period.profit_abs, period.profit_pct, period.trade_count) == (
        "2026-08-27",
        42.0,
        0.02,
        3,
    )


def test_snapshot_holds_all_sections():
    snapshot = FreqtradeSnapshot(
        state="running",
        dry_run=True,
        stake_currency="USDT",
        max_open_trades=3,
        open_trades=[],
        total_profit_abs=0.0,
        total_profit_pct=0.0,
        profit_closed_coin=0.0,
        winrate=None,
        balance_total=0.0,
        balance_currency="USDT",
        balance_per_currency=[],
        daily=[],
        weekly=[],
        monthly=[],
    )
    assert snapshot.state == "running"
    assert snapshot.winrate is None
