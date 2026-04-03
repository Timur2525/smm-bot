import logging
import logging.handlers
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent
LOG_DIR = ROOT_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

BOT_LOG_FILE = LOG_DIR / "bot.log"
ERRORS_LOG_FILE = LOG_DIR / "errors.log"

FORMATTER = logging.Formatter("%(name)s %(asctime)s %(levelname)s %(message)s")


def setup_logging() -> None:
    """
    - отдельные логгеры для каждого модуля (getLogger(__name__))
    - единый формат с датой и уровнем
    - RotatingFileHandler для основного лога
    - отдельный файл для ошибок
    """

    file_handler = logging.handlers.RotatingFileHandler(
        filename=str(BOT_LOG_FILE),
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(FORMATTER)

    error_file_handler = logging.handlers.RotatingFileHandler(
        filename=str(ERRORS_LOG_FILE),
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    error_file_handler.setLevel(logging.ERROR)
    error_file_handler.setFormatter(FORMATTER)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(FORMATTER)

    app_logger = logging.getLogger("src")
    app_logger.setLevel(logging.DEBUG)
    app_logger.addHandler(file_handler)
    app_logger.addHandler(error_file_handler)
    app_logger.addHandler(console_handler)

    logging.getLogger("LiteLLM").setLevel(logging.WARNING)
    logging.getLogger("litellm").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)