import logging

from shop.logging import setup_logging


def test_setup_logging_default_level() -> None:
    setup_logging()
    assert logging.getLogger().level == logging.WARNING


def test_setup_logging_verbose_level() -> None:
    setup_logging(verbose=True)
    assert logging.getLogger().level == logging.INFO


def test_setup_logging_debug_level() -> None:
    setup_logging(debug=True)
    assert logging.getLogger().level == logging.DEBUG


def test_setup_logging_quiet_third_party() -> None:
    setup_logging(verbose=True)
    assert logging.getLogger("httpx").level == logging.WARNING
