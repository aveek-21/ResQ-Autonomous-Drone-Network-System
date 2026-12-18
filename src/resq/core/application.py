from resq.core.logging import get_logger, setup_logging


def initialize_application() -> None:
    """Initialize shared ResQ application infrastructure."""

    setup_logging()

    logger = get_logger("resq.application")
    logger.info("ResQ application infrastructure initialized.")
