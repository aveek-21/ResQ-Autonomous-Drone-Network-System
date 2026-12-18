import logging
import logging.config
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LOGGING_CONFIG = PROJECT_ROOT / "config" / "logging.yaml"


def setup_logging(config_file: Path | str | None = None) -> None:
    """Initialize ResQ console and rotating-file logging."""

    file_path = Path(config_file) if config_file else DEFAULT_LOGGING_CONFIG

    if not file_path.is_absolute():
        file_path = PROJECT_ROOT / file_path

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Logging configuration not found: {file_path}"
        )

    with file_path.open("r", encoding="utf-8-sig") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise TypeError("Logging configuration must be a YAML mapping.")

    handlers = config.get("handlers", {})

    for handler in handlers.values():
        if handler.get("class") == "logging.handlers.RotatingFileHandler":
            log_path = Path(handler["filename"])

            if not log_path.is_absolute():
                log_path = PROJECT_ROOT / log_path

            log_path.parent.mkdir(parents=True, exist_ok=True)
            handler["filename"] = str(log_path)

    logging.config.dictConfig(config)


def get_logger(name: str) -> logging.Logger:
    """Return a named ResQ logger."""
    return logging.getLogger(name)
