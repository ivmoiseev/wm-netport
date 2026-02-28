"""
Тесты для bridge: открытие порта, чтение с моком Serial.
"""
from unittest.mock import MagicMock, patch

import pytest

from src.bridge import open_serial_port, read_available_and_callback


def test_read_available_and_callback_processes_bytes_from_mock():
    """При вызове чтения с моком порта, возвращающим байты, callback получает эти байты."""
    mock_port = MagicMock()
    mock_port.in_waiting = 5
    mock_port.read.side_effect = [b"hello", b""]
    received = []

    def capture(data: bytes) -> None:
        received.append(data)

    read_available_and_callback(mock_port, capture)
    assert received == [b"hello"]
    mock_port.read.assert_called_once_with(5)


def test_read_available_and_callback_empty_when_nothing_waiting():
    """Когда in_waiting == 0, read не вызывается, callback не вызывается."""
    mock_port = MagicMock()
    mock_port.in_waiting = 0
    received = []
    read_available_and_callback(mock_port, received.append)
    assert received == []
    mock_port.read.assert_not_called()


@patch("src.bridge.serial.Serial")
def test_open_serial_port_opens_with_params(mock_serial_class):
    """open_serial_port открывает Serial с переданными параметрами."""
    mock_serial_class.return_value = MagicMock()
    open_serial_port("COM4", baudrate=9600, data_bits=8, parity="N", stop_bits=1)
    mock_serial_class.assert_called_once()
    call_kw = mock_serial_class.call_args[1]
    assert call_kw["port"] == "COM4"
    assert call_kw["baudrate"] == 9600
    assert call_kw["bytesize"] == 8
    assert call_kw["stopbits"] == 1


def test_forward_in_to_out_writes_to_out_port():
    """Данные из мока входа после одного цикла пересылки попадают в запись мока выхода."""
    mock_in = MagicMock()
    mock_in.in_waiting = 4
    mock_in.read.side_effect = [b"ab\x01\x02"]
    mock_out = MagicMock()
    read_available_and_callback(mock_in, mock_out.write)
    mock_out.write.assert_called_once_with(b"ab\x01\x02")


def test_forward_out_to_in_writes_to_in_port():
    """Данные из мока выхода после одного цикла пересылки попадают в запись мока входа."""
    mock_out = MagicMock()
    mock_out.in_waiting = 3
    mock_out.read.side_effect = [b"xyz"]
    mock_in = MagicMock()
    read_available_and_callback(mock_out, mock_in.write)
    mock_in.write.assert_called_once_with(b"xyz")
