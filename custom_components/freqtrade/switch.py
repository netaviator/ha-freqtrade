"""Switch platform for the Freqtrade integration."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import FreqtradeClient
from .const import DOMAIN
from .coordinator import FreqtradeCoordinator
from .entity import FreqtradeEntity, async_call_client


class FreqtradeTradingSwitch(FreqtradeEntity, SwitchEntity):
    """On/off maps to /start and /stop."""

    _attr_translation_key = "trading"

    def __init__(
        self, coordinator: FreqtradeCoordinator, entry: ConfigEntry, client: FreqtradeClient
    ) -> None:
        super().__init__(coordinator, entry)
        self._client = client
        self._attr_unique_id = f"{entry.entry_id}_trading"

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.state != "stopped"

    async def async_turn_on(self, **kwargs) -> None:
        await async_call_client(self._client.async_start())
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs) -> None:
        await async_call_client(self._client.async_stop())
        await self.coordinator.async_request_refresh()


class FreqtradePausedSwitch(FreqtradeEntity, SwitchEntity):
    """On/off maps to /pause and /start."""

    _attr_translation_key = "paused"

    def __init__(
        self, coordinator: FreqtradeCoordinator, entry: ConfigEntry, client: FreqtradeClient
    ) -> None:
        super().__init__(coordinator, entry)
        self._client = client
        self._attr_unique_id = f"{entry.entry_id}_paused"

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.state == "paused"

    async def async_turn_on(self, **kwargs) -> None:
        await async_call_client(self._client.async_pause())
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs) -> None:
        await async_call_client(self._client.async_start())
        await self.coordinator.async_request_refresh()


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    stored = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            FreqtradeTradingSwitch(stored["coordinator"], entry, stored["client"]),
            FreqtradePausedSwitch(stored["coordinator"], entry, stored["client"]),
        ]
    )
