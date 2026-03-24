"""
Иконка в трее (pystray), меню: состояние моста, Настройки, Запустить / Остановить мост, Выход.
Цвет иконки и подсказка меняются: мост остановлен / работает.

Tkinter не вызывается из потока pystray (вложенный mainloop + фоновые потоки моста дают сбой GIL на Python 3.14+).
Отдельный поток с одним скрытым Tk и очередью команд обрабатывает настройки и messagebox.
"""
import queue
import sys
import threading

import pystray
import tkinter as tk
from PIL import Image
from tkinter import messagebox

from src.bridge import PortOpenError, run_bridge
from src.config import load_config
from src.log import setup_logging, get_logger
from src.ui.settings import show_settings

_TK_ROOT: tk.Tk | None = None
_TK_CMD_QUEUE: queue.Queue = queue.Queue()
_TK_THREAD_READY = threading.Event()


class _OpenSettingsRequest:
    """Маркер задачи в очереди Tk: после закрытия диалога дубликаты из очереди выбрасываются."""

    __slots__ = ("on_save",)

    def __init__(self, on_save):
        self.on_save = on_save

    def __call__(self) -> None:
        show_settings(parent=_TK_ROOT, on_save=self.on_save)


def _enqueue_tk(fn) -> None:
    _TK_CMD_QUEUE.put(fn)


def _purge_queued_open_settings_requests() -> None:
    """Пока настройки были открыты, в очередь могли попасть лишние клики — не открывать снова подряд."""
    keep: list = []
    try:
        while True:
            item = _TK_CMD_QUEUE.get_nowait()
            if isinstance(item, _OpenSettingsRequest):
                continue
            keep.append(item)
    except queue.Empty:
        pass
    for item in keep:
        _TK_CMD_QUEUE.put(item)


def _tk_pump() -> None:
    try:
        while True:
            fn = _TK_CMD_QUEUE.get_nowait()
            if isinstance(fn, _OpenSettingsRequest):
                fn()
                _purge_queued_open_settings_requests()
            else:
                fn()
    except queue.Empty:
        pass
    if _TK_ROOT is not None:
        try:
            if _TK_ROOT.winfo_exists():
                _TK_ROOT.after(50, _tk_pump)
        except tk.TclError:
            pass


def _tk_thread_main() -> None:
    global _TK_ROOT
    root = tk.Tk()
    # Вне экрана: при открытии настроек кратко deiconify — не всплывает на панели задач.
    root.geometry("1x1+-32000+-32000")
    root.withdraw()
    _TK_ROOT = root
    _TK_THREAD_READY.set()
    root.after(50, _tk_pump)
    root.mainloop()


def _gui_messagebox_error(title: str, text: str) -> None:
    if _TK_ROOT is None:
        return

    def show() -> None:
        messagebox.showerror(title, text)

    try:
        _TK_ROOT.after(0, show)
    except tk.TclError:
        pass


def _icon_image_idle():
    """Мост не работает — приглушённый сине-серый."""
    return Image.new("RGB", (64, 64), color=(90, 100, 115))


def _icon_image_running():
    """Мост активен — зелёный."""
    return Image.new("RGB", (64, 64), color=(46, 160, 67))


class TrayApp:
    def __init__(self):
        self._icon = None
        self._stop_event = threading.Event()
        self._bridge_thread = None
        self._logger = None
        self._shutdown_poll = threading.Event()
        self._tray_visual_key = None  # "idle" | "running" — чтобы не дёргать UI без смены состояния

    def _noop(self, icon, item):
        pass

    def _menu_bridge_running(self):
        return self._bridge_thread is not None and self._bridge_thread.is_alive()

    def _status_menu_text(self, menu_item):
        return "Мост: работает" if self._menu_bridge_running() else "Мост: остановлен"

    def _sync_tray_appearance(self):
        """Обновить иконку, заголовок (подсказку) и меню по факту работы потока моста."""
        if self._icon is None:
            return
        running = self._menu_bridge_running()
        key = "running" if running else "idle"
        if self._tray_visual_key == key:
            return
        self._tray_visual_key = key
        self._icon.icon = _icon_image_running() if running else _icon_image_idle()
        self._icon.title = "wm-netport — мост работает" if running else "wm-netport — мост остановлен"
        try:
            self._icon.update_menu()
        except Exception:
            pass

    def _poll_tray_loop(self):
        while True:
            if self._shutdown_poll.wait(timeout=0.45):
                break
            try:
                self._sync_tray_appearance()
            except Exception:
                pass

    def _run_bridge_in_thread(self):
        config = load_config()
        port_in = (config.get("com_port_in") or "").strip()
        port_out = (config.get("com_port_out") or "").strip()
        if not port_in or not port_out:
            self._logger.info("Мост не запущен: не заданы порт для программы или порт к табло.")
            self._bridge_thread = None
            self._tray_visual_key = None
            self._sync_tray_appearance()
            return
        if port_in == port_out:
            self._logger.warning("Порт к табло и порт для программы совпадают — мост не запущен.")
            self._bridge_thread = None
            self._tray_visual_key = None
            self._sync_tray_appearance()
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
                tcp_port=config.get("tcp_port", 9000),
                tcp_listen_on_start=config.get("tcp_listen_on_start", False),
                stop_event=self._stop_event,
                result_holder=result_holder,
                on_com_error=lambda msg: _gui_messagebox_error("wm-netport", msg),
            )
        except PortOpenError as e:
            self._logger.warning("Порт %s: %s", e.port, e)
            _gui_messagebox_error(
                "wm-netport",
                f"Порт {e.port} занят или недоступен. Проверьте настройки и пару com0com.\n\n{e}",
            )
        except Exception as e:
            self._logger.exception("Ошибка моста: %s", e)
            _gui_messagebox_error("wm-netport", str(e))
        self._logger.info("Мост остановлен.")
        self._bridge_thread = None
        self._tray_visual_key = None
        self._sync_tray_appearance()

    def _start_bridge(self, icon=None, item=None):
        if self._bridge_thread and self._bridge_thread.is_alive():
            return
        self._bridge_thread = threading.Thread(target=self._run_bridge_in_thread, daemon=True)
        self._bridge_thread.start()
        self._tray_visual_key = None
        self._sync_tray_appearance()

    def _stop_bridge(self, icon=None, item=None):
        self._stop_event.set()

    def _on_settings(self, icon=None, item=None):
        log = self._logger
        on_save = (lambda: log.info("Настройки сохранены")) if log else None
        _enqueue_tk(_OpenSettingsRequest(on_save))

    def _on_exit(self, icon=None, item=None):
        self._shutdown_poll.set()
        self._stop_event.set()
        if self._bridge_thread:
            self._bridge_thread.join(timeout=2.0)

        def quit_tk() -> None:
            if _TK_ROOT is not None:
                try:
                    _TK_ROOT.quit()
                except tk.TclError:
                    pass

        _enqueue_tk(quit_tk)
        icon.stop()

    def run(self):
        setup_logging()
        self._logger = get_logger()
        self._logger.info("wm-netport запущен (трей)")

        menu = pystray.Menu(
            pystray.MenuItem(self._status_menu_text, self._noop, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Настройки", self._on_settings, default=True),
            pystray.MenuItem(
                "Запустить мост",
                self._start_bridge,
                enabled=lambda i: not self._menu_bridge_running(),
            ),
            pystray.MenuItem(
                "Остановить мост",
                self._stop_bridge,
                enabled=lambda i: self._menu_bridge_running(),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Выход", self._on_exit),
        )
        self._icon = pystray.Icon(
            "wm_netport",
            _icon_image_idle(),
            "wm-netport — мост остановлен",
            menu,
        )
        self._shutdown_poll.clear()
        poll_thread = threading.Thread(target=self._poll_tray_loop, daemon=True)
        poll_thread.start()
        try:
            self._icon.run()
        finally:
            self._shutdown_poll.set()


def run_tray():
    _TK_THREAD_READY.clear()
    tk_thread = threading.Thread(target=_tk_thread_main, name="wm-netport-tk", daemon=True)
    tk_thread.start()
    if not _TK_THREAD_READY.wait(timeout=15.0):
        print("wm-netport: не удалось инициализировать Tk (таймаут).", file=sys.stderr)
        return
    app = TrayApp()
    app.run()
