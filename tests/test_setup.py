"""Set up a real entry and check that a rejected token starts reauth."""
from datetime import timedelta
from unittest.mock import patch

from requests import HTTPError, Response

from homeassistant.config_entries import ConfigEntryState
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.eloverblik.const import DOMAIN

MP = "571313100000000000"


def _http_error(code):
    response = Response()
    response.status_code = code
    return HTTPError(response=response)


async def test_expired_token_starts_reauth(hass):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MP,
                            data={"refresh_token": "old", "metering_point": MP})
    entry.add_to_hass(hass)

    client = "custom_components.eloverblik.client.EloverblikClient"
    with patch(f"{client}.get_time_series", side_effect=_http_error(401)), \
         patch(f"{client}.get_per_month", side_effect=_http_error(401)), \
         patch(f"{client}.get_tariffs", side_effect=_http_error(401)), \
         patch(f"{client}.get_meter_reading_latest", side_effect=_http_error(401)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        # the sensors poll after the first scan interval
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=60))
        await hass.async_block_till_done(wait_background_tasks=True)

    assert entry.state is ConfigEntryState.LOADED
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == ["reauth"]
