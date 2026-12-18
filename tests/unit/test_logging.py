import logging

import pytest

from resq.core.logging import get_logger, setup_logging


def test_get_logger():
    logger = get_logger("resq.test")
    assert isinstance(logger, logging.Logger)
    assert logger.name == "resq.test"


def test_setup_logging():
    setup_logging()

    logger = get_logger("resq.test")
    assert logger.isEnabledFor(logging.INFO)


def test_logging_creates_log_file():
    setup_logging()

    logger = get_logger("resq.test")
    logger.info("ResQ automated logging test")

    from pathlib import Path

    log_file = Path("logs/resq.log")
    assert log_file.exists()
    assert "ResQ automated logging test" in log_file.read_text(
        encoding="utf-8"
    )


def test_missing_logging_config(tmp_path):
    missing_file = tmp_path / "missing.yaml"

    with pytest.raises(FileNotFoundError):
        setup_logging(missing_file)


def test_invalid_logging_config(tmp_path):
    invalid_file = tmp_path / "invalid.yaml"
    invalid_file.write_text("- invalid\n- configuration", encoding="utf-8")

    with pytest.raises(TypeError):
        setup_logging(invalid_file)
