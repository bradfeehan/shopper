from shop.nodriver_compat import ensure_nodriver_importable, import_nodriver


def test_ensure_nodriver_importable() -> None:
    ensure_nodriver_importable()
    nodriver = import_nodriver()
    assert hasattr(nodriver, "start")
