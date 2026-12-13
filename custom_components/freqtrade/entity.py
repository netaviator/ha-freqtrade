"""Shared base entity for the Freqtrade integration."""
from __future__ import annotations

from typing import Awaitable, TypeVar

from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .client import FreqtradeApiError
from .const import DOMAIN
from .coordinator import FreqtradeCoordinator

_T = TypeVar("_T")


async def async_call_client(coro: Awaitable[_T]) -> _T:
    """Await a FreqtradeClient call, translating API errors into HomeAssistantError.

    Every entity/service that calls a FreqtradeClient control method routes
    through this, so a Freqtrade rejection (bad pair, unsupported order,
    auth failure, connection failure) surfaces to the user as a clean HA
    error message instead of an unhandled exception and a generic
    "unknown error".
    """
    try:
        return await coro
    except FreqtradeApiError as err:
        raise HomeAssistantError(str(err)) from err


class FreqtradeEntity(CoordinatorEntity[FreqtradeCoordinator]):
    """Base entity: one HA device per Freqtrade config entry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FreqtradeCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Freqtrade",
        )
