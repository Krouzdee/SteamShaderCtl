import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path


LOGGER_NAME = "steamshaderctl"

LOG_FORMAT = (
    "%(asctime)s | %(levelname)-8s | "
    "%(name)s | %(message)s"
)

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _get_default_log_path() -> Path:
    """Return the default application log path."""
    state_home = os.environ.get("XDG_STATE_HOME")

    if state_home:
        state_dir = Path(state_home)
    else:
        state_dir = Path.home() / ".local" / "state"

    return state_dir / "steamshaderctl" / "steamshaderctl.log"


def setup_logging(
    level: int = logging.INFO,
    log_to_file: bool = True,
    log_file: Path | None = None,
) -> logging.Logger:
    """Configure application logging and return its logger."""
    logger = logging.getLogger(LOGGER_NAME)

    logger.setLevel(level)
    logger.propagate = False

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(
        LOG_FORMAT,
        datefmt=DATE_FORMAT,
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    if log_to_file:
        target_path = log_file or _get_default_log_path()

        try:
            target_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            file_handler = RotatingFileHandler(
                target_path,
                maxBytes=2 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )

            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        except OSError as error:
            logger.warning(
                "Could not initialize file logging: %s",
                error,
            )

    logger.info("Logging initialized")

    return logger
