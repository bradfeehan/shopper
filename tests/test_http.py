import pytest

from shop.http import NetworkBlockedError, create_http_client, http_allowed


def test_http_allowed_defaults_true(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SHOP_HTTP_ALLOW_NETWORK", raising=False)
    assert http_allowed() is True


def test_create_http_client_blocks_when_disallowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SHOP_HTTP_ALLOW_NETWORK", "0")
    client = create_http_client()
    try:
        with pytest.raises(NetworkBlockedError, match="HTTP blocked"):
            client.get("https://example.com")
    finally:
        client.close()
