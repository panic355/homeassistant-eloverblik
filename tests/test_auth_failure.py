"""A rejected refresh token must start reauth, other errors must not."""
from unittest.mock import MagicMock

from requests import HTTPError, Response

from custom_components.eloverblik import HassEloverblik


def _http_error(code):
    response = Response()
    response.status_code = code
    return HTTPError(response=response)


def test_401_starts_reauth():
    callback = MagicMock()
    HassEloverblik("tok", "mp", on_auth_failed=callback)._handle_error(_http_error(401))
    callback.assert_called_once()


def test_other_errors_do_not_start_reauth():
    callback = MagicMock()
    client = HassEloverblik("tok", "mp", on_auth_failed=callback)
    client._handle_error(_http_error(500))
    client._handle_error(ValueError("boom"))
    callback.assert_not_called()


def test_works_without_callback():
    HassEloverblik("tok", "mp")._handle_error(_http_error(401))
