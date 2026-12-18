"""The access token cache must not be shared between clients."""
from unittest.mock import MagicMock, patch

from custom_components.eloverblik.client import EloverblikClient


def _fake_get(tokens):
    def get(url, headers, timeout):
        resp = MagicMock()
        resp.json.return_value = {"result": tokens[headers["Authorization"]]}
        return resp
    return get


def test_clients_do_not_share_access_tokens():
    tokens = {"Bearer refresh-a": "access-a", "Bearer refresh-b": "access-b"}
    with patch("custom_components.eloverblik.client.http.get", side_effect=_fake_get(tokens)):
        a, b = EloverblikClient("refresh-a"), EloverblikClient("refresh-b")
        assert a._get_access_token() == "access-a"
        assert b._get_access_token() == "access-b"


def test_token_is_cached_per_client():
    tokens = {"Bearer refresh-a": "access-a"}
    with patch("custom_components.eloverblik.client.http.get", side_effect=_fake_get(tokens)) as get:
        a = EloverblikClient("refresh-a")
        a._get_access_token()
        a._get_access_token()
        assert get.call_count == 1
