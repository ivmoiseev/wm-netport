"""
Логирование в файл в папке с программой (wm-netport.log). Без дампа байт.
"""
import logging
import sys
from pathlib import Path

LOG_FILENAME = "wm-netport.log"


def _log_path() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent
    return base / LOG_FILENAME


def setup_logging() -> logging.Logger:
    """Настроить и вернуть логгер: файл в папке с программой, уровень INFO."""
    log_path = _log_path()
    logger = logging.getLogger("wm_netport")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    logger.addHandler(fh)
    return logger


def get_logger() -> logging.Logger:
    """Вернуть логгер (после setup_logging)."""
    return logging.getLogger("wm_netport")
