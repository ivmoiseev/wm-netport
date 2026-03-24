"""
Конфигурация: путь в папке с программой, load/save JSON, значения по умолчанию.
"""
import json
import sys
from pathlib import Path

CONFIG_FILENAME = "config.json"

DEFAULT_CONFIG = {
    "com_port_in": "",
    "com_port_out": "",
    "baudrate": 9600,
    "data_bits": 8,
    "parity": "N",
    "stop_bits": 1,
    "tcp_port": 9000,
    "tcp_listen_on_start": False,
}


def get_config_path() -> Path:
    """Путь к config.json в папке с программой (каталог exe или пакета src)."""
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent
    return base / CONFIG_FILENAME


def load_config() -> dict:
    """Загрузить конфиг из JSON; при отсутствии файла — вернуть значения по умолчанию."""
    path = get_config_path()
    if not path.exists():
        return DEFAULT_CONFIG.copy()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Подмешать defaults для отсутствующих ключей
        result = DEFAULT_CONFIG.copy()
        result.update(data)
        # Был клиентский режим (tcp_connect_on_start) — включаем прослушивание порта
        if "tcp_listen_on_start" not in data and data.get("tcp_connect_on_start"):
            result["tcp_listen_on_start"] = True
        return result
    except (json.JSONDecodeError, OSError):
        return DEFAULT_CONFIG.copy()


def save_config(config_dict: dict) -> None:
    """Сохранить конфиг в JSON по get_config_path()."""
    path = get_config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config_dict, f, ensure_ascii=False, indent=2)
