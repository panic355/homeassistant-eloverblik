"""Eloverblik client with a token cache per instance."""
from datetime import datetime, timedelta
import logging

from pyeloverblik.eloverblik import Eloverblik, http

_LOGGER = logging.getLogger(__name__)

ACCESS_TOKEN_LIFETIME = timedelta(hours=12)


class EloverblikClient(Eloverblik):
    """pyeloverblik keeps the short lived access token in a class attribute.

    That makes every client share one token, so a client created with a new
    refresh token (reauth, reconfigure or a second metering point) can keep
    using the access token of another refresh token for up to 12 hours.
    This keeps the cache on the instance instead.
    """

    def __init__(self, refresh_token):
        super().__init__(refresh_token)
        self._token_cache = (None, None)

    def _get_access_token(self):
        cached_at, access_token = self._token_cache

        if cached_at is not None and datetime.today() - cached_at < ACCESS_TOKEN_LIFETIME:
            _LOGGER.debug("Found valid access token in cache.")
            return access_token

        response = http.get(
            self._base_url + 'api/Token',
            headers={'Authorization': 'Bearer ' + self._refresh_token},
            timeout=5,
        )
        response.raise_for_status()

        access_token = response.json()['result']
        self._token_cache = (datetime.today(), access_token)
        return access_token
