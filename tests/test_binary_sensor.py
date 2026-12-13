"""Tests for custom_components.freqtrade.binary_sensor."""
from custom_components.freqtrade.binary_sensor import FreqtradeRunningBinarySensor
from tests.conftest import make_snapshot


async def test_running_binary_sensor_on_when_running(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(state="running")
    sensor = FreqtradeRunningBinarySensor(freqtrade_coordinator, freqtrade_entry)

    assert sensor.unique_id == f"{freqtrade_entry.entry_id}_running"
    assert sensor.is_on is True


async def test_running_binary_sensor_off_when_not_running(freqtrade_coordinator, freqtrade_entry):
    freqtrade_coordinator.data = make_snapshot(state="paused")
    sensor = FreqtradeRunningBinarySensor(freqtrade_coordinator, freqtrade_entry)
    assert sensor.is_on is False


from unittest.mock import patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freqtrade.const import DOMAIN
from tests.conftest import ENTRY_DATA


async def test_binary_sensor_platform_creates_expected_entity_ids(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, data=ENTRY_DATA, unique_id="user", title="My Bot"
    )
    entry.add_to_hass(hass)

    with patch(
        "custom_components.freqtrade.coordinator.FreqtradeCoordinator._async_update_data",
        return_value=make_snapshot(),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.my_bot_running") is not None
