"""The Freqtrade integration."""
from __future__ import annotations

import functools

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_DEVICE_ID, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.typing import ConfigType

from .client import FreqtradeClient
from .const import (
    ATTR_AMOUNT,
    ATTR_ENTRY_TAG,
    ATTR_LEVERAGE,
    ATTR_ORDERTYPE,
    ATTR_PAIR,
    ATTR_PRICE,
    ATTR_SIDE,
    ATTR_STAKE_AMOUNT,
    ATTR_TRADE_ID,
    CONF_BASE_URL,
    DOMAIN,
    PLATFORMS,
    SERVICE_FORCE_ENTER,
    SERVICE_FORCE_EXIT,
)
from .coordinator import FreqtradeCoordinator
from .entity import async_call_client

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_POSITIVE_FLOAT = vol.All(vol.Coerce(float), vol.Range(min=0, min_included=False))

FORCE_EXIT_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID, default=list): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_TRADE_ID, default="all"): vol.Any(int, cv.string),
        vol.Optional(ATTR_ORDERTYPE): cv.string,
        vol.Optional(ATTR_AMOUNT): vol.Coerce(float),
    },
    extra=vol.ALLOW_EXTRA,
)

FORCE_ENTER_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_DEVICE_ID, default=list): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_PAIR): cv.string,
        vol.Optional(ATTR_SIDE): cv.string,
        vol.Optional(ATTR_PRICE): vol.Coerce(float),
        vol.Optional(ATTR_ORDERTYPE): cv.string,
        vol.Optional(ATTR_STAKE_AMOUNT): _POSITIVE_FLOAT,
        vol.Optional(ATTR_ENTRY_TAG): cv.string,
        vol.Optional(ATTR_LEVERAGE): _POSITIVE_FLOAT,
    },
    extra=vol.ALLOW_EXTRA,
)

_FORCE_ENTER_PASSTHROUGH_FIELDS = (
    ATTR_SIDE,
    ATTR_PRICE,
    ATTR_ORDERTYPE,
    ATTR_ENTRY_TAG,
    ATTR_LEVERAGE,
)


def _async_resolve_clients(hass: HomeAssistant, device_ids: list[str]) -> list[FreqtradeClient]:
    """Resolve a service call's target device(s) to their entries' clients.

    A service call can target multiple devices (HA's target picker allows
    selecting more than one) — every resolved, distinct client is returned
    so callers act on all of them, not silently just the first. Only
    device targeting is supported (not area/floor/label/entity); those
    produce no device_ids here since FORCE_EXIT_SCHEMA/FORCE_ENTER_SCHEMA
    default device_id to an empty list rather than requiring it, so a
    non-device target reaches this function as an empty list instead of
    failing schema validation with a raw, confusing voluptuous error.
    """
    if not device_ids:
        raise ServiceValidationError(
            "This service only supports targeting a Freqtrade device directly "
            "— please select a device, not an area, floor, label, or entity."
        )
    device_registry = dr.async_get(hass)
    clients: list[FreqtradeClient] = []
    seen_entry_ids: set[str] = set()
    for device_id in device_ids:
        device = device_registry.async_get(device_id)
        if device is None:
            continue
        for entry_id in device.config_entries:
            if entry_id in seen_entry_ids:
                continue
            stored = hass.data.get(DOMAIN, {}).get(entry_id)
            if stored is not None:
                seen_entry_ids.add(entry_id)
                clients.append(stored["client"])
    if not clients:
        raise ServiceValidationError(
            f"No Freqtrade device found for target(s): {device_ids}"
        )
    return clients


async def _async_handle_force_exit(hass: HomeAssistant, call: ServiceCall) -> None:
    clients = _async_resolve_clients(hass, call.data[ATTR_DEVICE_ID])
    kwargs = {}
    if ATTR_ORDERTYPE in call.data:
        kwargs["ordertype"] = call.data[ATTR_ORDERTYPE]
    if ATTR_AMOUNT in call.data:
        kwargs["amount"] = call.data[ATTR_AMOUNT]
    for client in clients:
        await async_call_client(client.async_force_exit(call.data[ATTR_TRADE_ID], **kwargs))


async def _async_handle_force_enter(hass: HomeAssistant, call: ServiceCall) -> None:
    clients = _async_resolve_clients(hass, call.data[ATTR_DEVICE_ID])
    kwargs = {
        field: call.data[field]
        for field in _FORCE_ENTER_PASSTHROUGH_FIELDS
        if field in call.data
    }
    if ATTR_STAKE_AMOUNT in call.data:
        kwargs["stakeamount"] = call.data[ATTR_STAKE_AMOUNT]
    for client in clients:
        await async_call_client(client.async_force_enter(call.data[ATTR_PAIR], **kwargs))


async def async_setup(hass: HomeAssistant, config: ConfigType | None = None) -> bool:
    """Register Freqtrade's global services, once."""
    if not hass.services.has_service(DOMAIN, SERVICE_FORCE_EXIT):
        async_register_admin_service(
            hass,
            DOMAIN,
            SERVICE_FORCE_EXIT,
            functools.partial(_async_handle_force_exit, hass),
            schema=FORCE_EXIT_SCHEMA,
        )
        async_register_admin_service(
            hass,
            DOMAIN,
            SERVICE_FORCE_ENTER,
            functools.partial(_async_handle_force_enter, hass),
            schema=FORCE_ENTER_SCHEMA,
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Freqtrade from a config entry."""
    session = aiohttp.ClientSession()
    try:
        client = FreqtradeClient(
            session,
            entry.data[CONF_BASE_URL],
            entry.data[CONF_USERNAME],
            entry.data[CONF_PASSWORD],
        )
        coordinator = FreqtradeCoordinator(hass, client, entry.title)
        await coordinator.async_config_entry_first_refresh()

        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
            "client": client,
            "coordinator": coordinator,
            "session": session,
        }
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        await session.close()
        raise

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Freqtrade config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        data = hass.data[DOMAIN].pop(entry.entry_id)
        await data["session"].close()
    return unload_ok
