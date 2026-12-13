"""Tests for the freqtrade.force_exit / freqtrade.force_enter services."""
from unittest.mock import AsyncMock

import pytest
import voluptuous as vol
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import Context
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)
from homeassistant.helpers import device_registry as dr

from custom_components.freqtrade.client import CannotConnect
from custom_components.freqtrade.const import DOMAIN
from custom_components.freqtrade import async_setup as async_setup_services


@pytest.fixture
async def freqtrade_device(hass, freqtrade_entry, freqtrade_client):
    hass.data.setdefault(DOMAIN, {})[freqtrade_entry.entry_id] = {
        "client": freqtrade_client,
        "coordinator": AsyncMock(),
        "session": AsyncMock(),
    }
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=freqtrade_entry.entry_id,
        identifiers={(DOMAIN, freqtrade_entry.entry_id)},
        name=freqtrade_entry.title,
    )
    await hass.async_block_till_done()
    return device


async def test_force_exit_resolves_device_and_calls_client(hass, freqtrade_device, freqtrade_client):
    assert await async_setup_services(hass)

    await hass.services.async_call(
        DOMAIN,
        "force_exit",
        {ATTR_DEVICE_ID: [freqtrade_device.id], "trade_id": 5, "amount": 10.0},
        blocking=True,
    )

    freqtrade_client.async_force_exit.assert_awaited_once_with(5, amount=10.0)


async def test_force_exit_defaults_trade_id_to_all(hass, freqtrade_device, freqtrade_client):
    await async_setup_services(hass)

    await hass.services.async_call(
        DOMAIN, "force_exit", {ATTR_DEVICE_ID: [freqtrade_device.id]}, blocking=True
    )

    freqtrade_client.async_force_exit.assert_awaited_once_with("all")


async def test_force_exit_unknown_device_raises_clear_error(hass, freqtrade_device, freqtrade_client):
    await async_setup_services(hass)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "force_exit", {ATTR_DEVICE_ID: ["not-a-real-device"]}, blocking=True
        )


async def test_setup_is_idempotent_across_entries(hass, freqtrade_device):
    assert await async_setup_services(hass)
    assert await async_setup_services(hass)
    assert hass.services.has_service(DOMAIN, "force_exit")


async def test_force_enter_resolves_device_and_calls_client(hass, freqtrade_device, freqtrade_client):
    await async_setup_services(hass)

    await hass.services.async_call(
        DOMAIN,
        "force_enter",
        {
            ATTR_DEVICE_ID: [freqtrade_device.id],
            "pair": "BTC/USDT",
            "side": "long",
            "stake_amount": 50.0,
        },
        blocking=True,
    )

    freqtrade_client.async_force_enter.assert_awaited_once_with(
        "BTC/USDT", side="long", stakeamount=50.0
    )


async def test_force_enter_required_pair_only(hass, freqtrade_device, freqtrade_client):
    await async_setup_services(hass)

    await hass.services.async_call(
        DOMAIN,
        "force_enter",
        {ATTR_DEVICE_ID: [freqtrade_device.id], "pair": "ETH/USDT"},
        blocking=True,
    )

    freqtrade_client.async_force_enter.assert_awaited_once_with("ETH/USDT")


async def test_force_enter_unknown_device_raises_clear_error(hass, freqtrade_device, freqtrade_client):
    await async_setup_services(hass)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "force_enter",
            {ATTR_DEVICE_ID: ["not-a-real-device"], "pair": "BTC/USDT"},
            blocking=True,
        )


from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freqtrade.const import CONF_BASE_URL


@pytest.fixture
async def freqtrade_device_2(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_BASE_URL: "http://freqtrade2.local:8080",
            "username": "user2",
            "password": "pass2",
        },
        unique_id="user2",
        title="Second Bot",
    )
    entry.add_to_hass(hass)
    client = AsyncMock()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "client": client,
        "coordinator": AsyncMock(),
        "session": AsyncMock(),
    }
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
    )
    await hass.async_block_till_done()
    return device, client


async def test_force_exit_targets_multiple_devices(
    hass, freqtrade_device, freqtrade_client, freqtrade_device_2
):
    await async_setup_services(hass)
    device_2, client_2 = freqtrade_device_2

    await hass.services.async_call(
        DOMAIN,
        "force_exit",
        {ATTR_DEVICE_ID: [freqtrade_device.id, device_2.id]},
        blocking=True,
    )

    freqtrade_client.async_force_exit.assert_awaited_once_with("all")
    client_2.async_force_exit.assert_awaited_once_with("all")


async def test_force_exit_with_no_device_target_raises_clear_error(hass, freqtrade_device):
    await async_setup_services(hass)

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "force_exit",
            {"area_id": "some-area"},
            blocking=True,
        )


async def test_force_exit_wraps_client_error(hass, freqtrade_device, freqtrade_client):
    await async_setup_services(hass)
    freqtrade_client.async_force_exit.side_effect = CannotConnect("bot unreachable")

    with pytest.raises(HomeAssistantError, match="bot unreachable"):
        await hass.services.async_call(
            DOMAIN, "force_exit", {ATTR_DEVICE_ID: [freqtrade_device.id]}, blocking=True
        )


async def test_force_enter_wraps_client_error(hass, freqtrade_device, freqtrade_client):
    await async_setup_services(hass)
    freqtrade_client.async_force_enter.side_effect = CannotConnect(
        "Can't go short on Spot markets"
    )

    with pytest.raises(HomeAssistantError, match="Can't go short on Spot markets"):
        await hass.services.async_call(
            DOMAIN,
            "force_enter",
            {ATTR_DEVICE_ID: [freqtrade_device.id], "pair": "BTC/USDC", "side": "short"},
            blocking=True,
        )


@pytest.mark.parametrize("service", ["force_exit", "force_enter"])
async def test_services_refuse_non_admin_users(
    hass, freqtrade_device, freqtrade_client, hass_read_only_user, service
):
    await async_setup_services(hass)
    data = {ATTR_DEVICE_ID: [freqtrade_device.id]}
    if service == "force_enter":
        data["pair"] = "BTC/USDT"

    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            service,
            data,
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )

    freqtrade_client.async_force_exit.assert_not_awaited()
    freqtrade_client.async_force_enter.assert_not_awaited()


@pytest.mark.parametrize("field", ["stake_amount", "leverage"])
@pytest.mark.parametrize("value", [0, -1])
async def test_force_enter_rejects_non_positive_values(
    hass, freqtrade_device, freqtrade_client, field, value
):
    await async_setup_services(hass)

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(
            DOMAIN,
            "force_enter",
            {ATTR_DEVICE_ID: [freqtrade_device.id], "pair": "BTC/USDT", field: value},
            blocking=True,
        )

    freqtrade_client.async_force_enter.assert_not_awaited()
