#!/usr/bin/env python3
"""
System tray battery monitor for Attack Shark / Compx wireless mice (VID 0x3554).
Reads battery percentage, charging state, and cell voltage directly via /dev/hidraw*.
"""

from __future__ import annotations

import argparse
import fcntl
import glob
import os
import select
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Optional

from PyQt6.QtCore import QObject, QRectF, QThread, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

COMPX_VID_TOKEN = "00003554:"
USAGE_PAGE_FF02 = b"\x06\x02\xff"
REPORT_ID_08 = b"\x85\x08"

POLL_NORMAL_MS = 10 * 60 * 1000  # 10 minutes when connected
POLL_RETRY_MS = 60 * 1000        # 1 minute when sleeping/disconnected
LOW_BATTERY_THRESHOLD = 15


@dataclass
class BatteryReading:
    percent: int
    charging: bool
    voltage_mv: int
    timestamp: float
    device_path: str


@dataclass
class PollResult:
    reading: Optional[BatteryReading]
    device_found: bool
    permission_error: bool


def find_compx_hidraw_devices() -> list[str]:
    matches: list[str] = []
    for sys_path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        uevent_path = os.path.join(sys_path, "device", "uevent")
        desc_path = os.path.join(sys_path, "device", "report_descriptor")
        try:
            with open(uevent_path, "r", encoding="utf-8", errors="ignore") as f:
                uevent = f.read()
        except OSError:
            continue
        if COMPX_VID_TOKEN not in uevent.upper():
            continue
        try:
            with open(desc_path, "rb") as f:
                desc = f.read()
        except OSError:
            continue
        if USAGE_PAGE_FF02 in desc and REPORT_ID_08 in desc:
            matches.append("/dev/" + os.path.basename(sys_path))
    return matches


def build_battery_query() -> bytes:
    pkt = bytearray(17)
    pkt[0] = 0x08  # Report ID
    pkt[1] = 0x04  # Battery query command
    pkt[16] = (0x55 - sum(pkt[:16])) & 0xFF
    return bytes(pkt)


def query_hidraw_device(dev_path: str, timeout: float = 0.8) -> tuple[Optional[BatteryReading], bool]:
    """Query a single hidraw device. Returns (reading, permission_error)."""
    try:
        fd = os.open(dev_path, os.O_RDWR | os.O_NONBLOCK)
    except PermissionError:
        return None, True
    except OSError:
        return None, False

    try:
        # Drain any stale input reports before sending our query
        for _ in range(32):
            r, _, _ = select.select([fd], [], [], 0.005)
            if not r:
                break
            try:
                os.read(fd, 64)
            except BlockingIOError:
                break

        os.write(fd, build_battery_query())

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            remaining = max(0.01, deadline - time.monotonic())
            r, _, _ = select.select([fd], [], [], remaining)
            if not r:
                break
            try:
                data = os.read(fd, 64)
            except BlockingIOError:
                continue

            if len(data) >= 17 and data[0] == 0x08 and data[1] == 0x04:
                if (sum(data[:17]) & 0xFF) != 0x55:
                    continue
                percent = data[6]
                charging = bool(data[7])
                voltage_mv = (data[8] << 8) | data[9]
                if 0 <= percent <= 100 and (percent > 0 or voltage_mv > 0):
                    return (
                        BatteryReading(
                            percent=percent,
                            charging=charging,
                            voltage_mv=voltage_mv,
                            timestamp=time.time(),
                            device_path=dev_path,
                        ),
                        False,
                    )
    except OSError:
        return None, False
    finally:
        try:
            os.close(fd)
        except OSError:
            pass

    return None, False


def poll_mouse_battery() -> PollResult:
    devices = find_compx_hidraw_devices()
    if not devices:
        return PollResult(reading=None, device_found=False, permission_error=False)

    saw_perm_error = False
    best: Optional[BatteryReading] = None
    for dev in devices:
        reading, perm_err = query_hidraw_device(dev)
        if perm_err:
            saw_perm_error = True
        if reading is not None:
            if best is None or (reading.charging and not best.charging):
                best = reading

    return PollResult(
        reading=best,
        device_found=True,
        permission_error=saw_perm_error and best is None,
    )


def render_tray_icon(
    percent: Optional[int],
    charging: bool = False,
    stale: bool = False,
) -> QIcon:
    """Draw a crisp multi-resolution tray icon with percentage digits + color bar."""
    icon = QIcon()

    if percent is None:
        text = "--"
        text_color = QColor("#9ca3af")
        bar_color = QColor("#6b7280")
        fill_ratio = 0.0
    else:
        text = str(percent)
        fill_ratio = max(0.0, min(1.0, percent / 100.0))
        if charging:
            bar_color = QColor("#4ade80")
            text_color = QColor("#4ade80")
        elif percent >= 50:
            bar_color = QColor("#4ade80")
            text_color = QColor("#f3f4f6")
        elif percent >= 25:
            bar_color = QColor("#facc15")
            text_color = QColor("#f3f4f6")
        elif percent >= LOW_BATTERY_THRESHOLD:
            bar_color = QColor("#fb923c")
            text_color = QColor("#f3f4f6")
        else:
            bar_color = QColor("#f87171")
            text_color = QColor("#f87171")

        if stale:
            text_color = QColor("#9ca3af")
            bar_color = QColor(bar_color.red(), bar_color.green(), bar_color.blue(), 130)

    for size in (22, 32, 48, 64):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        # Draw percentage text in the upper portion
        font = QFont("Sans Serif")
        font.setWeight(QFont.Weight.Bold)
        if len(text) >= 3:
            font.setPixelSize(max(10, int(size * 0.48)))
        else:
            font.setPixelSize(max(12, int(size * 0.60)))
        painter.setFont(font)
        painter.setPen(text_color)

        text_rect = QRectF(0.0, 0.0, float(size), size * 0.78)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, text)

        # Draw bottom battery bar
        margin_x = max(1.0, size * 0.06)
        bar_h = max(3.0, size * 0.16)
        bar_y = size - bar_h - max(1.0, size * 0.04)
        bar_w = size - 2.0 * margin_x
        radius = bar_h / 2.0

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 55))
        painter.drawRoundedRect(QRectF(margin_x, bar_y, bar_w, bar_h), radius, radius)

        if fill_ratio > 0.0:
            fill_w = max(bar_h, bar_w * fill_ratio)
            painter.setBrush(bar_color)
            painter.drawRoundedRect(QRectF(margin_x, bar_y, fill_w, bar_h), radius, radius)

        painter.end()
        icon.addPixmap(pixmap)

    return icon


class PollWorker(QThread):
    finished_poll = pyqtSignal(object)

    def run(self) -> None:
        result = poll_mouse_battery()
        self.finished_poll.emit(result)


class AttackSharkTray(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self.app = app
        self.last_reading: Optional[BatteryReading] = None
        self.notify_low = True
        self.low_notified = False
        self.worker: Optional[PollWorker] = None

        self.tray = QSystemTrayIcon(render_tray_icon(None), self.app)
        self.tray.setToolTip("ATTACK SHARK: загрузка...")
        self.tray.activated.connect(self._on_tray_activated)

        self.menu = QMenu()
        self.status_action = QAction("ATTACK SHARK: опрос...", self.menu)
        self.status_action.setEnabled(False)
        self.menu.addAction(self.status_action)

        self.menu.addSeparator()

        if self._find_configurator_path() is not None:
            self.config_action = QAction("Настройки мыши…", self.menu)
            self.config_action.triggered.connect(self._open_configurator)
            self.menu.addAction(self.config_action)

        self.refresh_action = QAction("Обновить сейчас", self.menu)
        self.refresh_action.triggered.connect(self.trigger_poll)
        self.menu.addAction(self.refresh_action)

        self.notify_action = QAction(
            f"Уведомлять при заряде < {LOW_BATTERY_THRESHOLD}%", self.menu
        )
        self.notify_action.setCheckable(True)
        self.notify_action.setChecked(self.notify_low)
        self.notify_action.toggled.connect(self._on_notify_toggled)
        self.menu.addAction(self.notify_action)

        self.menu.addSeparator()

        self.quit_action = QAction("Выход", self.menu)
        self.quit_action.triggered.connect(self.app.quit)
        self.menu.addAction(self.quit_action)

        self.tray.setContextMenu(self.menu)
        self.tray.show()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.trigger_poll)
        self.timer.start(POLL_NORMAL_MS)

        # Initial poll right away
        QTimer.singleShot(100, self.trigger_poll)

    def _on_notify_toggled(self, checked: bool) -> None:
        self.notify_low = checked

    @staticmethod
    def _find_configurator_path() -> Optional[str]:
        base = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.path.expanduser("~/attack-shark-config/attack-shark-config.py"),
            os.path.normpath(os.path.join(base, "..", "attack-shark-config", "attack-shark-config.py")),
            os.path.join(base, "attack-shark-config.py"),
        ]
        for path in candidates:
            if os.path.isfile(path):
                return path
        return None

    def _open_configurator(self) -> None:
        cfg_script = self._find_configurator_path()
        if cfg_script:
            subprocess.Popen(
                [sys.executable, cfg_script],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.MiddleClick,
        ):
            self.trigger_poll()

    def trigger_poll(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self.worker = PollWorker(self)
        self.worker.finished_poll.connect(self._on_poll_finished)
        self.worker.start()

    def _on_poll_finished(self, result: PollResult) -> None:
        if result.reading is not None:
            r = result.reading
            self.last_reading = r
            self.timer.setInterval(POLL_NORMAL_MS)

            icon = render_tray_icon(r.percent, charging=r.charging, stale=False)
            self.tray.setIcon(icon)

            state_text = "заряжается ⚡" if r.charging else "от батареи"
            voltage_str = f"{r.voltage_mv / 1000:.2f} В" if r.voltage_mv > 0 else "—"
            updated_str = time.strftime("%H:%M:%S", time.localtime(r.timestamp))

            self.status_action.setText(f"ATTACK SHARK: {r.percent}% ({state_text})")
            self.tray.setToolTip(
                f"ATTACK SHARK Mouse\n"
                f"Заряд: {r.percent}% ({state_text})\n"
                f"Напряжение: {voltage_str}\n"
                f"Обновлено: {updated_str}"
            )

            if r.charging or r.percent >= LOW_BATTERY_THRESHOLD + 5:
                self.low_notified = False
            elif self.notify_low and not self.low_notified and r.percent < LOW_BATTERY_THRESHOLD:
                self.low_notified = True
                self.tray.showMessage(
                    "Низкий заряд мыши",
                    f"ATTACK SHARK: осталось {r.percent}% ({voltage_str})",
                    QSystemTrayIcon.MessageIcon.Warning,
                    8000,
                )
            return

        # No fresh reading
        self.timer.setInterval(POLL_RETRY_MS)

        if result.permission_error:
            self.tray.setIcon(render_tray_icon(None))
            self.status_action.setText("ATTACK SHARK: нет доступа к hidraw")
            self.tray.setToolTip(
                "ATTACK SHARK Mouse\nНет прав доступа к /dev/hidraw*\n"
                "Проверь udev-правило /etc/udev/rules.d/70-attack-shark-mouse.rules"
            )
            return

        if not result.device_found:
            self.last_reading = None
            self.tray.setIcon(render_tray_icon(None))
            self.status_action.setText("ATTACK SHARK: не подключена")
            self.tray.setToolTip("ATTACK SHARK Mouse\nРесивер/мышь не найдены")
            return

        # Device dongle is plugged in, but mouse did not answer (sleeping or switched off)
        if self.last_reading is not None:
            r = self.last_reading
            updated_str = time.strftime("%H:%M:%S", time.localtime(r.timestamp))
            self.tray.setIcon(render_tray_icon(r.percent, charging=False, stale=True))
            self.status_action.setText(f"ATTACK SHARK: {r.percent}% (спит)")
            self.tray.setToolTip(
                f"ATTACK SHARK Mouse\n"
                f"Последний заряд: {r.percent}% (мышь спит или выключена)\n"
                f"Обновлено: {updated_str}"
            )
        else:
            self.tray.setIcon(render_tray_icon(None))
            self.status_action.setText("ATTACK SHARK: спит / нет ответа")
            self.tray.setToolTip(
                "ATTACK SHARK Mouse\nРесивер подключён, но мышь спит или выключена.\n"
                "Пошевели мышкой и нажми на иконку для обновления."
            )


def acquire_single_instance_lock():
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    lock_path = os.path.join(runtime_dir, "attack-shark-tray.lock")
    lock_file = open(lock_path, "w")
    try:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock_file.close()
        return None
    lock_file.write(f"{os.getpid()}\n")
    lock_file.flush()
    return lock_file


def main() -> int:
    parser = argparse.ArgumentParser(description="Attack Shark mouse battery tray monitor")
    parser.add_argument(
        "--once",
        action="store_true",
        help="Query battery once and print to stdout without starting tray GUI",
    )
    args = parser.parse_args()

    if args.once:
        res = poll_mouse_battery()
        if res.reading is not None:
            r = res.reading
            state = "charging" if r.charging else "discharging"
            print(f"{r.percent}% ({state}, {r.voltage_mv} mV) via {r.device_path}")
            return 0
        if res.permission_error:
            print("Permission denied accessing hidraw device", file=sys.stderr)
            return 2
        if not res.device_found:
            print("Attack Shark mouse not found", file=sys.stderr)
            return 1
        print("Mouse did not respond (sleeping or powered off)", file=sys.stderr)
        return 1

    lock_file = acquire_single_instance_lock()
    if lock_file is None:
        print("attack-shark-tray is already running.", file=sys.stderr)
        return 0

    app = QApplication(sys.argv)
    app.setApplicationName("attack-shark-tray")
    app.setQuitOnLastWindowClosed(False)

    # Allow clean Ctrl+C / SIGTERM exit
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    sig_timer = QTimer()
    sig_timer.start(500)
    sig_timer.timeout.connect(lambda: None)

    _tray = AttackSharkTray(app)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
