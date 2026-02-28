"""
Иконка в трее (pystray), меню: Настройки, Запустить мост / Остановить мост, Выход.
"""
import threading

import pystray
from PIL import Image
from tkinter import messagebox

from src.bridge import PortOpenError, list_ports, run_bridge
from src.config import load_config
from src.log import setup_logging, get_logger
from src.ui.settings import show_settings


def _default_icon_image():
    """Простая иконка 64x64 (однотонный квадрат)."""
    return Image.new("RGB", (64, 64), color=(70, 130, 180))


class TrayApp:
    def __init__(self):
        self._icon = None
        self._stop_event = threading.Event()
        self._bridge_thread = None
        self._logger = None

    def _run_bridge_in_thread(self):
        config = load_config()
        port_in = (config.get("com_port_in") or "").strip()
        port_out = (config.get("com_port_out") or "").strip()
        if not port_in or not port_out:
            self._logger.info("Мост не запущен: не заданы порты входа или выхода.")
            return
        if port_in == port_out:
            self._logger.warning("Порты входа и выхода совпадают — мост не запущен.")
            return
        self._stop_event.clear()
        self._logger.info("Запуск моста %s ↔ %s", port_in, port_out)
        result_holder = []
        try:
            run_bridge(
                port_in,
                port_out,
                baudrate=config.get("baudrate", 9600),
                data_bits=config.get("data_bits", 8),
                parity=config.get("parity", "N"),
                stop_bits=config.get("stop_bits", 1),
                tcp_host=(config.get("tcp_host") or "").strip() or None,
                tcp_port=config.get("tcp_port", 9000),
                tcp_connect_on_start=config.get("tcp_connect_on_start", False),
                tcp_reconnect_on_disconnect=config.get("tcp_reconnect_on_disconnect", True),
                stop_event=self._stop_event,
                result_holder=result_holder,
                on_com_error=lambda msg: messagebox.showerror("wm-netport", msg),
            )
        except PortOpenError as e:
            self._logger.warning("Порт %s: %s", e.port, e)
            messagebox.showerror(
                "wm-netport",
                f"Порт {e.port} занят или недоступен. Проверьте настройки и пару com0com.\n\n{e}",
            )
        except Exception as e:
            self._logger.exception("Ошибка моста: %s", e)
            messagebox.showerror("wm-netport", str(e))
        self._logger.info("Мост остановлен.")
        self._bridge_thread = None

    def _start_bridge(self, icon=None, item=None):
        if self._bridge_thread and self._bridge_thread.is_alive():
            return
        self._bridge_thread = threading.Thread(target=self._run_bridge_in_thread, daemon=True)
        self._bridge_thread.start()

    def _stop_bridge(self, icon=None, item=None):
        self._stop_event.set()

    def _on_settings(self, icon=None, item=None):
        show_settings(on_save=lambda: self._logger.info("Настройки сохранены"))

    def _on_exit(self, icon=None, item=None):
        self._stop_event.set()
        if self._bridge_thread:
            self._bridge_thread.join(timeout=2.0)
        icon.stop()

    def _menu_bridge_running(self):
        return self._bridge_thread is not None and self._bridge_thread.is_alive()

    def run(self):
        setup_logging()
        self._logger = get_logger()
        self._logger.info("wm-netport запущен (трей)")

        # Меню: при необходимости можно обновлять пункты по состоянию моста
        menu = pystray.Menu(
            pystray.MenuItem("Настройки", self._on_settings, default=True),
            pystray.MenuItem("Запустить мост", self._start_bridge),
            pystray.MenuItem("Остановить мост", self._stop_bridge),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Выход", self._on_exit),
        )
        self._icon = pystray.Icon("wm_netport", _default_icon_image(), "wm-netport", menu)
        self._icon.run()


def run_tray():
    app = TrayApp()
    app.run()
