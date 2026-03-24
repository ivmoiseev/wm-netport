"""
TDD-тесты для config: load_config (defaults), save_config/load_config roundtrip, get_config_path.
"""
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

# Импорт из пакета src (запуск: pytest из корня проекта или python -m pytest)
from src.config import DEFAULT_CONFIG, get_config_path, load_config, save_config


def test_load_config_migrates_old_tcp_connect_flag():
    """Старый tcp_connect_on_start без tcp_listen_on_start включает прослушивание порта."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.json"
        with patch("src.config.get_config_path", return_value=config_path):
            raw = '{"tcp_connect_on_start": true, "tcp_port": 7777}'
            config_path.write_text(raw, encoding="utf-8")
            loaded = load_config()
            assert loaded["tcp_listen_on_start"] is True
            assert loaded["tcp_port"] == 7777


def test_load_config_returns_defaults_when_no_file():
    """load_config() при отсутствии файла возвращает словарь с значениями по умолчанию."""
    with tempfile.TemporaryDirectory() as tmpdir:
        with patch("src.config.get_config_path", return_value=Path(tmpdir) / "config.json"):
            cfg = load_config()
            assert cfg["com_port_in"] in (None, "")
            assert cfg["com_port_out"] in (None, "")
            assert cfg["baudrate"] == 9600
            assert cfg["data_bits"] == 8
            assert cfg["parity"] in ("N", None)
            assert cfg["stop_bits"] == 1
            assert cfg["tcp_port"] == 9000
            assert cfg["tcp_listen_on_start"] is False


def test_save_config_creates_file_then_load_returns_same_data():
    """save_config(config_dict) создаёт файл; последующий load_config() возвращает те же данные."""
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.json"
        with patch("src.config.get_config_path", return_value=config_path):
            data = {
                "com_port_in": "COM4",
                "com_port_out": "COM1",
                "baudrate": 19200,
                "tcp_port": 9000,
                "tcp_listen_on_start": True,
            }
            save_config(data)
            assert config_path.exists()
            loaded = load_config()
            assert loaded["com_port_in"] == "COM4"
            assert loaded["com_port_out"] == "COM1"
            assert loaded["baudrate"] == 19200
            assert loaded["tcp_port"] == 9000
            assert loaded["tcp_listen_on_start"] is True


def test_get_config_path_returns_path_in_program_folder():
    """get_config_path() возвращает путь в папке с программой (config.json)."""
    path = get_config_path()
    assert path.name == "config.json"
    assert isinstance(path, Path)


def test_save_and_load_preserves_all_spec_fields():
    """Сохранение и загрузка всех полей из спецификации (порты, COM, TCP, флаги)."""
    full = {
        "com_port_in": "COM4",
        "com_port_out": "COM1",
        "baudrate": 19200,
        "data_bits": 8,
        "parity": "E",
        "stop_bits": 1,
        "tcp_port": 9001,
        "tcp_listen_on_start": True,
    }
    with tempfile.TemporaryDirectory() as tmpdir:
        config_path = Path(tmpdir) / "config.json"
        with patch("src.config.get_config_path", return_value=config_path):
            save_config(full)
            loaded = load_config()
            for key, value in full.items():
                assert loaded[key] == value, f"{key}"


@patch("src.config.sys")
def test_get_config_path_when_frozen_uses_executable_dir(mock_sys):
    """При запуске как exe (frozen) путь к конфигу — каталог исполняемого файла."""
    mock_sys.frozen = True
    mock_sys.executable = "C:\\app\\wm-netport.exe"
    path = get_config_path()
    assert path.name == "config.json"
    assert "app" in str(path)
    assert path.parent.name == "app"
