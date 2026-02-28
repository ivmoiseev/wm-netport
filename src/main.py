"""
Точка входа wm-netport.
Режимы: трей (по умолчанию) или консоль (--console).
"""
import sys

from src.bridge import PortOpenError, list_ports, run_bridge
from src.config import load_config, save_config


def _choose_port(ports, current: str, label: str, config_key: str) -> str:
    """Выбор порта: из конфига или по номеру из списка."""
    if (current or "").strip():
        for p in ports:
            if p.device.upper() == (current or "").strip().upper():
                return p.device
    if len(ports) == 1:
        return ports[0].device
    try:
        idx = input(f"{label} (1-{len(ports)}, Enter=1): ").strip()
        idx = int(idx) if idx else 1
        return ports[idx - 1].device
    except (ValueError, IndexError):
        return ports[0].device


def main():
    config = load_config()
    ports = list_ports()
    if not ports:
        print("COM-порты не найдены.")
        return
    print("Доступные порты:")
    for i, p in enumerate(ports, 1):
        print(f"  {i}. {p.device} — {p.description}")
    port_in = _choose_port(ports, config.get("com_port_in"), "Порт входа (виртуальная пара, напр. COM4)", "com_port_in")
    port_out = _choose_port(ports, config.get("com_port_out"), "Порт выхода на табло (напр. COM1)", "com_port_out")
    if port_in == port_out:
        print("Порты входа и выхода должны различаться.")
        return
    tcp_host = (config.get("tcp_host") or "").strip()
    tcp_connect = config.get("tcp_connect_on_start", False)
    # Сохраняем выбранные настройки для следующего запуска
    current = {**config, "com_port_in": port_in, "com_port_out": port_out}
    save_config(current)
    if tcp_host and tcp_connect:
        print(f"TCP: {tcp_host}:{config.get('tcp_port', 9000)} (копия потока)")
    print(f"Мост: {port_in} ↔ {port_out}. Ctrl+C — выход.")
    try:
        run_bridge(
            port_in,
            port_out,
            baudrate=config.get("baudrate", 9600),
            data_bits=config.get("data_bits", 8),
            parity=config.get("parity", "N"),
            stop_bits=config.get("stop_bits", 1),
            tcp_host=tcp_host or None,
            tcp_port=config.get("tcp_port", 9000),
            tcp_connect_on_start=tcp_connect,
            tcp_reconnect_on_disconnect=config.get("tcp_reconnect_on_disconnect", True),
        )
    except PortOpenError as e:
        print(f"Порт {e.port} занят или недоступен. Проверьте настройки и пару com0com.")
        print(e)
        return
    except Exception as e:
        print(f"Ошибка: {e}")
        return
    print("Мост остановлен.")


def main_console():
    """Режим с консолью: выбор портов, запуск моста до Ctrl+C."""
    from src.log import setup_logging
    setup_logging()
    main()


def main_tray():
    """Режим трея: иконка в трее, меню Настройки / Запустить мост / Остановить / Выход."""
    from src.ui.tray import run_tray
    run_tray()


if __name__ == "__main__":
    if "--console" in sys.argv:
        main_console()
    else:
        main_tray()
