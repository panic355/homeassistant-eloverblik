"""Tests for the Eloverblik config flow."""
from unittest.mock import patch

import pytest
from requests import ConnectionError as RequestsConnectionError, HTTPError, Response

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.eloverblik.const import DOMAIN

MP = "571313100000000000"
VALIDATE = "custom_components.eloverblik.config_flow.EloverblikClient.get_tariffs"


def _http_error(code):
    response = Response()
    response.status_code = code
    return HTTPError(response=response)


def _entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=MP, title=f"Eloverblik {MP}",
        data={"refresh_token": "old", "metering_point": MP},
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture(autouse=True)
def no_setup():
    with patch("custom_components.eloverblik.async_setup_entry", return_value=True):
        yield


async def test_user_flow_creates_entry(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    with patch(VALIDATE):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"refresh_token": "tok", "metering_point": MP})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"refresh_token": "tok", "metering_point": MP}


async def test_user_flow_rejects_duplicate(hass):
    _entry(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    with patch(VALIDATE):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"refresh_token": "tok", "metering_point": MP})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize("error,key", [
    (_http_error(401), "invalid_auth"),
    (RequestsConnectionError(), "cannot_connect"),
    (ValueError("boom"), "unknown"),
])
async def test_user_flow_errors(hass, error, key):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    with patch(VALIDATE, side_effect=error):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"refresh_token": "tok", "metering_point": MP})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": key}


async def test_reconfigure_updates_token_and_keeps_entry(hass):
    entry = _entry(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    with patch(VALIDATE):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"refresh_token": "new"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {"refresh_token": "new", "metering_point": MP}
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert hass.config_entries.async_entries(DOMAIN)[0].entry_id == entry.entry_id


async def test_reconfigure_bad_token_keeps_old_one(hass):
    entry = _entry(hass)
    result = await entry.start_reconfigure_flow(hass)
    with patch(VALIDATE, side_effect=_http_error(401)):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"refresh_token": "bad"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    assert entry.data["refresh_token"] == "old"


async def test_reauth_flow(hass):
    entry = _entry(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    with patch(VALIDATE):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"refresh_token": "fresh"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["refresh_token"] == "fresh"
