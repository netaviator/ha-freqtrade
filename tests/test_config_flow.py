"""Tests for custom_components.freqtrade.config_flow."""
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.freqtrade.client import CannotConnect, InvalidAuth
from custom_components.freqtrade.const import CONF_BASE_URL, DOMAIN

USER_INPUT = {
    CONF_BASE_URL: "http://freqtrade.local:8080",
    CONF_USERNAME: "user",
    CONF_PASSWORD: "pass",
}


async def test_user_step_success_creates_entry(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM

    with patch(
        "custom_components.freqtrade.config_flow.FreqtradeClient.async_login",
        return_value=None,
    ), patch(
        "custom_components.freqtrade.config_flow.FreqtradeClient.async_ping",
        return_value=None,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == USER_INPUT
    assert result["title"] == "freqtrade.local"


async def test_user_step_invalid_auth_shows_error(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(
        "custom_components.freqtrade.config_flow.FreqtradeClient.async_login",
        side_effect=InvalidAuth("bad creds"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_step_cannot_connect_shows_error(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(
        "custom_components.freqtrade.config_flow.FreqtradeClient.async_login",
        side_effect=CannotConnect("network down"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], USER_INPUT
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_step_duplicate_base_url_aborts(hass):
    existing = MockConfigEntry(
        domain=DOMAIN, data=USER_INPUT, unique_id=USER_INPUT[CONF_BASE_URL]
    )
    existing.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], USER_INPUT
    )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_flow_success_updates_password(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT, unique_id="user")
    entry.add_to_hass(hass)

    result = await entry.start_reauth_flow(hass)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    with patch(
        "custom_components.freqtrade.config_flow.FreqtradeClient.async_login",
        return_value=None,
    ), patch(
        "custom_components.freqtrade.config_flow.FreqtradeClient.async_ping",
        return_value=None,
    ), patch(
        "custom_components.freqtrade.async_setup_entry", return_value=True
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: "new-pass"}
        )
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] == "new-pass"


async def test_reauth_flow_invalid_auth_shows_error(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT, unique_id="user")
    entry.add_to_hass(hass)

    result = await entry.start_reauth_flow(hass)
    with patch(
        "custom_components.freqtrade.config_flow.FreqtradeClient.async_login",
        side_effect=InvalidAuth("bad creds"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: "still-wrong"}
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
