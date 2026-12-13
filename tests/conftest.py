"""Shared pytest fixtures for the Freqtrade integration test suite."""
from unittest.mock import AsyncMock

import pytest

import aiohttp
import aiohttp.connector
import aiohttp.resolver
import homeassistant.helpers.aiohttp_client as ha_aiohttp_client
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freqtrade.const import CONF_BASE_URL, DOMAIN
from custom_components.freqtrade.coordinator import FreqtradeCoordinator
from custom_components.freqtrade.models import FreqtradeSnapshot

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading custom_components/ in every test, automatically."""
    yield


@pytest.fixture(autouse=True)
def _no_async_dns_resolver(monkeypatch):
    """Force aiohttp's ThreadedResolver instead of pycares' AsyncResolver.

    homeassistant depends on aiodns/pycares, and aiohttp picks pycares'
    AsyncResolver by default when aiodns is importable. pycares spawns its
    own background thread outside the event loop's default executor, which
    pytest-homeassistant-custom-component's verify_cleanup fixture flags as
    a lingering thread after any test that constructs an aiohttp.ClientSession
    (aioresponses mocks HTTP calls, not session/connector construction).
    ThreadedResolver's work runs on the loop's default executor instead,
    which verify_cleanup already shuts down before checking for leaks.

    Two separate patch targets are needed because two different codepaths
    bind AsyncResolver/DefaultResolver into their own module namespace at
    import time:
    - aiohttp.connector does `from .resolver import DefaultResolver`, read
      by bare aiohttp.ClientSession() construction.
    - homeassistant.helpers.aiohttp_client does
      `from aiohttp.resolver import AsyncResolver` and calls it directly,
      read by HA's async_get_clientsession() helper.
    """
    monkeypatch.setattr(aiohttp.connector, "DefaultResolver", aiohttp.resolver.ThreadedResolver)
    monkeypatch.setattr(ha_aiohttp_client, "AsyncResolver", aiohttp.resolver.ThreadedResolver)
    yield


ENTRY_DATA = {
    CONF_BASE_URL: "http://freqtrade.local:8080",
    "username": "user",
    "password": "pass",
}


def make_snapshot(**overrides) -> FreqtradeSnapshot:
    base = dict(
        state="running",
        dry_run=True,
        stake_currency="USDT",
        max_open_trades=3,
        open_trades=[],
        total_profit_abs=10.0,
        total_profit_pct=1.5,
        profit_closed_coin=5.0,
        winrate=0.5,
        balance_total=1000.0,
        balance_currency="USDT",
        balance_per_currency=[{"currency": "USDT", "balance": 1000.0}],
        daily=[],
        weekly=[],
        monthly=[],
    )
    base.update(overrides)
    return FreqtradeSnapshot(**base)


@pytest.fixture
def freqtrade_entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="user", title="My Bot"
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def freqtrade_coordinator(hass, freqtrade_entry):
    coordinator = FreqtradeCoordinator(hass, AsyncMock(), freqtrade_entry.title)
    coordinator.data = make_snapshot()
    coordinator.last_update_success = True
    coordinator.config_entry = freqtrade_entry
    return coordinator


@pytest.fixture
def freqtrade_client():
    return AsyncMock()
