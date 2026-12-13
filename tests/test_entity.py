"""Tests for custom_components.freqtrade.entity."""
import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.freqtrade.client import CannotConnect
from custom_components.freqtrade.entity import async_call_client


async def test_async_call_client_passes_through_result():
    async def _ok():
        return "value"

    assert await async_call_client(_ok()) == "value"


async def test_async_call_client_wraps_freqtrade_api_error():
    async def _fails():
        raise CannotConnect(
            "Freqtrade request POST /api/v1/forceenter failed with status "
            "502: Can't go short on Spot markets"
        )

    with pytest.raises(HomeAssistantError, match="Can't go short on Spot markets"):
        await async_call_client(_fails())
