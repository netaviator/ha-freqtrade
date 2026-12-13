"""Button platform for the Freqtrade integration."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import FreqtradeClient
from .const import DOMAIN
from .coordinator import FreqtradeCoordinator
from .entity import FreqtradeEntity, async_call_client


class _FreqtradeButton(FreqtradeEntity, ButtonEntity):
    """Base for the three momentary control buttons."""

    _name_suffix: str

    def __init__(
        self, coordinator: FreqtradeCoordinator, entry: ConfigEntry, client: FreqtradeClient
    ) -> None:
        super().__init__(coordinator, entry)
        self._client = client
        self._attr_unique_id = f"{entry.entry_id}_{self._name_suffix}"
        self._attr_translation_key = self._name_suffix

    async def async_press(self) -> None:
        await async_call_client(self._async_call_client())
        await self.coordinator.async_request_refresh()

    async def _async_call_client(self) -> None:
        raise NotImplementedError


class FreqtradeStopBuyButton(_FreqtradeButton):
    _name_suffix = "stop_buy"

    async def _async_call_client(self) -> None:
        await self._client.async_stop_buy()


class FreqtradeReloadConfigButton(_FreqtradeButton):
    _name_suffix = "reload_config"

    async def _async_call_client(self) -> None:
        await self._client.async_reload_config()


class FreqtradeForceExitAllButton(_FreqtradeButton):
    _name_suffix = "force_exit_all"

    async def _async_call_client(self) -> None:
        await self._client.async_force_exit(trade_id="all")


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    stored = hass.data[DOMAIN][entry.entry_id]
    coordinator, client = stored["coordinator"], stored["client"]
    async_add_entities(
        [
            FreqtradeStopBuyButton(coordinator, entry, client),
            FreqtradeReloadConfigButton(coordinator, entry, client),
            FreqtradeForceExitAllButton(coordinator, entry, client),
        ]
    )
