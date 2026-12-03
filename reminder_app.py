"""
Нагадувалка v2.2 (PySide6 + SQLite + LAN)

Швидкий старт:  py -m pip install PySide6   ->   py reminder_app.py
Збірка .exe:    build_exe.bat
"""
import ctypes
import copy
import getpass
import html
import json
import math
import os
import socket
import sqlite3
import sys
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from PySide6.QtCore import (QAbstractNativeEventFilter, QDate,
                            QEasingCurve, QLockFile, QMimeData, QObject,
                            QPoint, QPointF, QRectF, Qt, QThread, QTime,
                            QTimer, QVariantAnimation, Signal)
from PySide6.QtGui import (QAction, QColor, QDrag, QFont, QGuiApplication,
                           QIcon, QPainter, QPen, QPixmap)
from PySide6.QtWidgets import (QApplication, QCalendarWidget, QCheckBox,
                               QComboBox, QDialog, QDialogButtonBox,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QMainWindow,
                               QMenu, QMessageBox, QPushButton, QScrollArea,
                               QSpinBox, QSystemTrayIcon, QTabWidget,
                               QTimeEdit, QToolButton, QVBoxLayout, QWidget)

APP_NAME = "Нагадувалка"
APP_USER_MODEL_ID = "ToolboxUkraine.Nagaduvalka.Desktop.2"
LAN_DISCOVERY_PORT = 45454
LAN_TRANSFER_PORT = 45455

DATA_DIR = Path(os.environ.get("NAGADUVALKA_DATA")
                or (Path(os.environ.get("APPDATA", str(Path.home()))) / "Nagaduvalka"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

PRIO_COLORS = {0: "#22C55E", 1: "#EAB308", 2: "#EF4444"}
PRIO_NAMES = {0: "Низький", 1: "Середній", 2: "Високий"}
WD_SHORT = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"]
WD_FULL = ["Понеділок", "Вівторок", "Середа", "Четвер", "П'ятниця", "Субота", "Неділя"]
WD_PREP = ["В понеділок", "У вівторок", "В середу", "У четвер", "У п'ятницю", "У суботу", "В неділю"]
MONTHS_UA = ["Січень", "Лютий", "Березень", "Квітень", "Травень", "Червень",
             "Липень", "Серпень", "Вересень", "Жовтень", "Листопад", "Грудень"]

DEFAULTS = {
    "user_name": "",
    "wheel": [5, 30, 45, 60, 120],          # центр, вгору, вправо, вниз, вліво (хв)
    "quick": [
        {"kind": "in", "minutes": 15},
        {"kind": "in", "minutes": 60},
        {"kind": "today", "time": "17:00"},
        {"kind": "tomorrow", "time": "09:00"},
    ],
    "sound": True,
    "autostart": True,                      # увімкнено за замовчуванням
    "rerem_minutes": 5,                     # 5 хв при приховуванні на "-"
    "win_pos": None,
}

STYLE = """
QWidget { font-family: "Segoe UI"; font-size: 13px; color: #E8EBF0; }
QMainWindow, QDialog { background: #181B20; }
QLabel { background: transparent; color: #E8EBF0; }
QLineEdit, QSpinBox, QTimeEdit, QComboBox {
    background: #242830; border: 1px solid #353B46; border-radius: 8px;
    padding: 6px 10px; color: #E8EBF0; selection-background-color: #3B82F6; }
QLineEdit:focus, QSpinBox:focus, QTimeEdit:focus, QComboBox:focus { border: 1px solid #3B82F6; }
QComboBox:disabled { color: #7C8594; background: #1E2229; border-color: #2A2F38; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView { background: #242830; color: #E8EBF0; selection-background-color: #3B82F6; border: 1px solid #353B46; }
QPushButton { background: #242830; border: 1px solid #323842; border-radius: 8px; padding: 8px 14px; color: #E8EBF0; }
QPushButton:hover { background: #2E343F; border-color: #424A57; }
QPushButton#primary { background: #3B82F6; border: none; color: white; font-weight: 600; }
QPushButton#primary:hover { background: #2F6FDB; }
QToolButton { background: transparent; border: none; color: #9AA3B0; font-size: 16px; padding: 3px 7px; border-radius: 6px; }
QToolButton:hover { color: #FFFFFF; background: rgba(255,255,255,20); }
QTabWidget::pane { border: none; }
QTabBar::tab { background: transparent; color: #9AA3B0; padding: 8px 18px; border: none; font-weight: 600; }
QTabBar::tab:selected { color: #FFFFFF; border-bottom: 2px solid #3B82F6; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #3A3F48; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 8px; }
QScrollBar::handle:horizontal { background: #3A3F48; border-radius: 4px; min-width: 24px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QCheckBox { background: transparent; spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #454D5B; background: #242830; }
QCheckBox::indicator:checked { background: #3B82F6; border-color: #3B82F6; }
QFrame#row { background: #21252C; border: 1px solid #2C313A; border-radius: 10px; }
QFrame#col { background: #1F232A; border: 1px solid #2B303A; border-radius: 12px; }
QFrame#today { background: #1F232A; border: 1px solid #3B82F6; border-radius: 12px; }
QFrame#colDrop { background: #242C3A; border: 2px dashed #3B82F6; border-radius: 12px; }

/* Кастомний стильний календар */
QCalendarWidget { background: #1C1F26; border-radius: 10px; }
QCalendarWidget QWidget#qt_calendar_navigationbar { background: #242830; border-top-left-radius: 10px; border-top-right-radius: 10px; padding: 4px; }
QCalendarWidget QToolButton { color: #E8EBF0; font-weight: 600; font-size: 13px; background: transparent; border-radius: 6px; padding: 4px 8px; }
QCalendarWidget QToolButton:hover { background: #323844; }
QCalendarWidget QToolButton::menu-indicator { image: none; }
QCalendarWidget QMenu { background: #242830; color: #E8EBF0; border: 1px solid #3A3F48; }
QCalendarWidget QSpinBox { background: #242830; color: #E8EBF0; border: 1px solid #3A3F48; border-radius: 4px; }
QCalendarWidget QAbstractItemView:enabled {
    background: #1C1F26; color: #E8EBF0; selection-background-color: #3B82F6;
    selection-color: #FFFFFF; outline: 0; border-bottom-left-radius: 10px; border-bottom-right-radius: 10px;
}
QCalendarWidget QAbstractItemView:disabled { color: #525966; }
"""


# ==========================================================================
# Іконка програми та допоміжні функції
# ==========================================================================
def resource_path(rel_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel_path


def build_app_icon() -> QIcon:
    """Повертає QIcon із файлу app_icon.ico або малює її програмно (без білої заглушки Windows)."""
    ico_file = resource_path("app_icon.ico")
    if ico_file.exists():
        icon = QIcon(str(ico_file))
        if not icon.isNull():
            return icon

    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(sz, sz)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        pad = sz * 0.06
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3B82F6"))
        p.drawEllipse(QRectF(pad, pad, sz - 2 * pad, sz - 2 * pad))
        p.setPen(QPen(QColor("#FFFFFF"), max(1.5, sz * 0.08), Qt.SolidLine, Qt.RoundCap))
        c = sz / 2.0
        p.drawLine(QPointF(c, c), QPointF(c, sz * 0.24))
        p.drawLine(QPointF(c, c), QPointF(sz * 0.69, sz * 0.60))
        p.setPen(QPen(QColor("#181B20"), max(1.0, sz * 0.03)))
        p.setBrush(QColor("#EF4444"))
        br = sz * 0.15
        p.drawEllipse(QPointF(sz * 0.76, sz * 0.24), br, br)
        p.end()
        icon.addPixmap(pm)
    return icon


def fmt_minutes(m):
    if m == 0:
        return "Зараз"
    h, mm = divmod(int(m), 60)
    parts = []
    if h:
        parts.append(f"{h} год")
    if mm:
        parts.append(f"{mm} хв")
    return " ".join(parts)


def fmt_due(ts):
    dt = datetime.fromtimestamp(ts)
    today = date.today()
    t = dt.strftime("%H:%M")
    if dt.date() == today:
        return f"Сьогодні {t}"
    if dt.date() == today + timedelta(days=1):
        return f"Завтра {t}"
    if dt.date() == today - timedelta(days=1):
        return f"Вчора {t}"
    return f"{WD_SHORT[dt.weekday()]} {dt:%d.%m} {t}"


def mix(a, b, t):
    return QColor(int(a.red() + (b.red() - a.red()) * t),
                  int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t))


def resolve_quick(q, now=None):
    """Повертає (підпис кнопки, datetime). Підписи динамічні."""
    now = now or datetime.now()
    kind = q["kind"]
    if kind == "in":
        m = int(q["minutes"])
        return f"Через {fmt_minutes(m)}", now + timedelta(minutes=m)
    h, mi = (int(x) for x in q.get("time", "09:00").split(":"))
    hhmm = f"{h:02d}:{mi:02d}"
    if kind == "today":
        dt = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        if dt <= now:
            return f"Завтра {hhmm}", dt + timedelta(days=1)
        return f"Сьогодні {hhmm}", dt
    if kind == "tomorrow":
        dt = (now + timedelta(days=1)).replace(hour=h, minute=mi, second=0, microsecond=0)
        return f"Завтра {hhmm}", dt
    wd = int(q.get("weekday", 0))
    dt = (now + timedelta(days=(wd - now.weekday()) % 7)).replace(
        hour=h, minute=mi, second=0, microsecond=0)
    if dt <= now:
        dt += timedelta(days=7)
    return f"{WD_PREP[wd]} {hhmm}", dt


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()


def set_autostart(enabled):
    if sys.platform != "win32":
        return
    import winreg
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                         r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                         winreg.KEY_SET_VALUE)
    try:
        if enabled:
            if getattr(sys, "frozen", False):
                cmd = f'"{sys.executable}" --background'
            else:
                pyw = Path(sys.executable).with_name("pythonw.exe")
                exe = pyw if pyw.exists() else Path(sys.executable)
                cmd = f'"{exe}" "{Path(__file__).resolve()}" --background'
            winreg.SetValueEx(key, "Nagaduvalka", 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, "Nagaduvalka")
            except FileNotFoundError:
                pass
    finally:
        winreg.CloseKey(key)


# ==========================================================================
# Локальна мережа (UDP автопошук + прямий TCP-опитувач + ручні IP)
# ==========================================================================
def get_local_ipv4_list():
    """Повертає всі активні локальні IPv4-адреси ПК (ігноруючи loopback та link-local)."""
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and not ip.startswith("169.254."):
                ips.add(ip)
    except Exception:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if not ip.startswith("127."):
                ips.add(ip)
    except Exception:
        pass
    return list(ips)


def get_broadcast_addresses():
    """Повертає широкомовні адреси для всіх мережевих інтерфейсів ПК."""
    targets = {"255.255.255.255"}
    for ip in get_local_ipv4_list():
        parts = ip.split(".")
        if len(parts) == 4:
            targets.add(f"{parts[0]}.{parts[1]}.{parts[2]}.255")
    return list(targets)


class LanNetworkWorker(QThread):
    """Фоновий потік пошуку учасників у локальній мережі та прийому задач."""
    peers_updated = Signal(list)
    task_received = Signal(dict)

    def __init__(self, get_user_name, get_manual_ips=None):
        super().__init__()
        self.get_user_name = get_user_name
        self.get_manual_ips = get_manual_ips or (lambda: [])
        self.node_id = uuid.uuid4().hex
        self.running = True
        self._peers = {}
        self._tcp_port = LAN_TRANSFER_PORT

    @property
    def tcp_port(self):
        return self._tcp_port

    def run(self):
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            udp.bind(("0.0.0.0", LAN_DISCOVERY_PORT))
        except OSError:
            pass
        udp.settimeout(0.3)

        tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            tcp.bind(("0.0.0.0", LAN_TRANSFER_PORT))
            self._tcp_port = LAN_TRANSFER_PORT
        except OSError:
            tcp.bind(("0.0.0.0", 0))
            self._tcp_port = tcp.getsockname()[1]
        tcp.listen(8)
        tcp.settimeout(0.25)

        last_beacon = 0.0
        last_sig = None
        local_ips = set(get_local_ipv4_list())

        while self.running:
            now = time.time()
            # 1. Розсилаємо маячок у всі підмережі + на ручні IP кожні 2 сек
            if now - last_beacon >= 2.0:
                local_ips = set(get_local_ipv4_list())
                payload = json.dumps({
                    "app": "NagaduvalkaLAN",
                    "node_id": self.node_id,
                    "name": self.get_user_name() or socket.gethostname(),
                    "tcp_port": self._tcp_port,
                }, ensure_ascii=False).encode("utf-8")

                targets = set(get_broadcast_addresses())
                for mip in self.get_manual_ips():
                    if mip and mip not in local_ips:
                        targets.add(mip.strip())

                for target in targets:
                    try:
                        udp.sendto(payload, (target, LAN_DISCOVERY_PORT))
                    except OSError:
                        pass
                last_beacon = now

            # 2. Слухаємо вхідні маячки від колег
            try:
                data, addr = udp.recvfrom(2048)
                msg = json.loads(data.decode("utf-8"))
                nid = msg.get("node_id")
                if msg.get("app") == "NagaduvalkaLAN" and nid and nid != self.node_id:
                    self._peers[nid] = {
                        "id": nid,
                        "name": str(msg.get("name") or addr[0]),
                        "ip": addr[0],
                        "port": int(msg.get("tcp_port") or LAN_TRANSFER_PORT),
                        "last_seen": now,
                    }
            except (socket.timeout, json.JSONDecodeError, OSError, ValueError):
                pass

            # 3. Видаляємо офлайн-учасників (> 10 сек без сигналу)
            expired = [k for k, v in self._peers.items() if now - v["last_seen"] > 10.0]
            for k in expired:
                del self._peers[k]

            peer_list = sorted(
                [{"id": v["id"], "name": v["name"], "ip": v["ip"], "port": v["port"]}
                 for v in self._peers.values()],
                key=lambda x: (x["name"].lower(), x["ip"])
            )
            sig = tuple((p["id"], p["name"], p["ip"], p["port"]) for p in peer_list)
            if sig != last_sig:
                last_sig = sig
                self.peers_updated.emit(peer_list)

            # 4. Прийом задач по TCP
            try:
                conn, addr = tcp.accept()
                with conn:
                    chunks = []
                    while True:
                        part = conn.recv(4096)
                        if not part:
                            break
                        chunks.append(part)
                    raw = b"".join(chunks).decode("utf-8")
                    if raw:
                        task_msg = json.loads(raw)
                        if task_msg.get("type") == "task" and task_msg.get("text"):
                            task_msg["sender_ip"] = addr[0]
                            self.task_received.emit(task_msg)
            except (socket.timeout, json.JSONDecodeError, OSError):
                pass

        udp.close()
        tcp.close()

    def stop(self):
        self.running = False
        self.wait(1500)


# ==========================================================================
# Налаштування та сховище
# ==========================================================================
class Settings:
    def __init__(self):
        self.path = DATA_DIR / "settings.json"
        self.is_first_run = not self.path.exists()
        self.data = copy.deepcopy(DEFAULTS)
        try:
            self.data.update(json.loads(self.path.read_text(encoding="utf-8")))
        except Exception:
            pass
        if not (isinstance(self.data["wheel"], list) and len(self.data["wheel"]) == 5):
            self.data["wheel"] = list(DEFAULTS["wheel"])
        if not (isinstance(self.data["quick"], list) and len(self.data["quick"]) == 4):
            self.data["quick"] = copy.deepcopy(DEFAULTS["quick"])

    def __getitem__(self, k):
        return self.data[k]

    def __setitem__(self, k, v):
        self.data[k] = v
        self.save()

    def save(self):
        try:
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        except Exception:
            pass


class Store:
    ORDER = "ORDER BY due_at ASC, priority DESC, id ASC"

    def __init__(self):
        self.db = sqlite3.connect(str(DATA_DIR / "tasks.db"))
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text TEXT NOT NULL,
            due_at REAL NOT NULL,
            created_at REAL NOT NULL,
            creator TEXT NOT NULL,
            assignee TEXT NOT NULL,
            priority INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'active',
            phase TEXT NOT NULL DEFAULT 'remind',
            finished_at REAL)""")
        self.db.commit()

    def _rows(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args)]

    def add(self, text, due_at, priority, creator, assignee=None):
        cur = self.db.execute(
            "INSERT INTO tasks(text,due_at,created_at,creator,assignee,priority) VALUES(?,?,?,?,?,?)",
            (text, due_at, time.time(), creator, assignee or creator, priority))
        self.db.commit()
        return cur.lastrowid

    def due(self, now):
        return self._rows(f"SELECT * FROM tasks WHERE status='active' AND due_at<=? {self.ORDER}", (now,))

    def active(self):
        return self._rows(f"SELECT * FROM tasks WHERE status='active' {self.ORDER}")

    def history(self, limit=200):
        return self._rows("SELECT * FROM tasks WHERE status!='active' "
                          "ORDER BY finished_at DESC LIMIT ?", (limit,))

    def between(self, start, end):
        return self._rows(f"SELECT * FROM tasks WHERE status!='dismissed' AND due_at>=? AND due_at<? {self.ORDER}",
                          (start, end))

    def finish(self, tid, status):
        self.db.execute("UPDATE tasks SET status=?, finished_at=? WHERE id=?", (status, time.time(), tid))
        self.db.commit()

    def snooze(self, tid, due_at):
        self.db.execute("UPDATE tasks SET due_at=?, phase='confirm' WHERE id=?", (due_at, tid))
        self.db.commit()

    def reschedule(self, tid, due_at):
        """Перенесення задачі на інший час/день у планувальнику."""
        self.db.execute("UPDATE tasks SET status='active', phase='remind', due_at=?, finished_at=NULL WHERE id=?",
                        (due_at, tid))
        self.db.commit()

    def set_priority(self, tid, p):
        self.db.execute("UPDATE tasks SET priority=? WHERE id=?", (p, tid))
        self.db.commit()

    def restore(self, tid, due_at):
        self.db.execute("UPDATE tasks SET status='active', phase='remind', due_at=?, finished_at=NULL WHERE id=?",
                        (due_at, tid))
        self.db.commit()

    def delete(self, tid):
        self.db.execute("DELETE FROM tasks WHERE id=?", (tid,))
        self.db.commit()


# ==========================================================================
# Базові віджети та діалоги
# ==========================================================================
class Card(QWidget):
    """Безрамкове вікно із закругленим темним фоном."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.setBrush(QColor(24, 27, 32, 248))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 16, 16)


class WheelColumn(QWidget):
    """Барабан вибору числа в стилі iOS (гортається коліщатком, перетягуванням або кліком)."""
    value_changed = Signal(int)
    ITEM_H = 34

    def __init__(self, maximum: int, value: int = 0):
        super().__init__()
        self.maximum = maximum
        self._offset = float(value % (maximum + 1))
        self._drag_y = None
        self._drag_start_offset = 0.0
        self._moved = False
        self.setFixedSize(72, self.ITEM_H * 3)
        self.setCursor(Qt.OpenHandCursor)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set_offset)

    @property
    def count(self):
        return self.maximum + 1

    def value(self) -> int:
        return int(round(self._offset)) % self.count

    def setValue(self, v: int, animate: bool = False):
        target = float(v % self.count)
        if not animate:
            self._anim.stop()
            self._offset = target
            self.update()
            self.value_changed.emit(self.value())
            return
        diff = (target - self._offset + self.count / 2) % self.count - self.count / 2
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(self._offset + diff)
        self._anim.finished.connect(self._normalize)
        self._anim.start()

    def _normalize(self):
        self._offset %= self.count
        self.update()
        self.value_changed.emit(self.value())

    def _set_offset(self, v):
        self._offset = float(v)
        self.update()

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120.0
        if steps == 0:
            return
        step = -1 if steps > 0 else 1
        self.setValue((self.value() + step) % self.count, animate=True)
        e.accept()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._anim.stop()
            self._drag_y = e.position().y()
            self._drag_start_offset = self._offset
            self._moved = False
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag_y is not None and (e.buttons() & Qt.LeftButton):
            dy = e.position().y() - self._drag_y
            if abs(dy) > 4:
                self._moved = True
            self._offset = (self._drag_start_offset - dy / self.ITEM_H) % self.count
            self.update()

    def mouseReleaseEvent(self, e):
        if self._drag_y is None:
            return
        self._drag_y = None
        self.setCursor(Qt.OpenHandCursor)
        if not self._moved:
            y = e.position().y()
            if y < self.ITEM_H:
                self.setValue((self.value() - 1) % self.count, animate=True)
                return
            elif y > self.ITEM_H * 2:
                self.setValue((self.value() + 1) % self.count, animate=True)
                return
        self.setValue(self.value(), animate=True)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        p.setPen(QPen(QColor("#353B46"), 1))
        p.setBrush(QColor("#1D2128"))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 10, 10)

        mid_y = (h - self.ITEM_H) / 2
        p.setPen(QPen(QColor(59, 130, 246, 140), 1))
        p.setBrush(QColor(59, 130, 246, 38))
        p.drawRoundedRect(QRectF(4, mid_y, w - 8, self.ITEM_H), 7, 7)

        center_idx = int(math.floor(self._offset))
        frac = self._offset - center_idx
        for rel in range(-2, 3):
            idx = (center_idx + rel) % self.count
            y_center = h / 2 + (rel - frac) * self.ITEM_H
            dist = abs(rel - frac)
            if dist > 1.8:
                continue
            alpha = max(35, int(255 * (1.0 - dist * 0.52)))
            is_active = dist < 0.45
            f = QFont("Segoe UI", 17 if is_active else 13)
            f.setBold(is_active)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, alpha) if is_active else QColor(170, 178, 192, alpha))
            p.drawText(QRectF(0, y_center - self.ITEM_H / 2, w, self.ITEM_H),
                       Qt.AlignCenter, f"{idx:02d}")


class CustomDateTimeDialog(QDialog):
    """Сучасний кастомний діалог вибору дати та часу з барабаном у стилі iPhone."""
    selected = Signal(datetime)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.setBrush(QColor(24, 27, 32, 248))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 16, 16)

    def __init__(self, parent=None, initial_dt=None, lock_date=False, title_text="Вибір дати та часу"):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        self.lock_date = lock_date
        dt = initial_dt or (datetime.now() + timedelta(hours=1))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        top = QHBoxLayout()
        lbl_title = QLabel(title_text)
        lbl_title.setStyleSheet("font-size:15px;font-weight:700;")
        btn_x = QToolButton()
        btn_x.setText("✕")
        btn_x.clicked.connect(self.reject)
        top.addWidget(lbl_title)
        top.addStretch()
        top.addWidget(btn_x)
        lay.addLayout(top)

        if not lock_date:
            self.cal = QCalendarWidget()
            self.cal.setSelectedDate(QDate(dt.year, dt.month, dt.day))
            self.cal.setMinimumDate(QDate.currentDate())
            self.cal.setGridVisible(False)
            self.cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
            self.cal.setFirstDayOfWeek(Qt.Monday)
            self.cal.setMinimumHeight(230)
            lay.addWidget(self.cal)
        else:
            self.fixed_date = dt.date()
            day_banner = QLabel(f"📅  {WD_FULL[self.fixed_date.weekday()]}, {self.fixed_date:%d.%m.%Y}")
            day_banner.setStyleSheet("background:#242830;border:1px solid #353B46;border-radius:8px;"
                                     "padding:8px 12px;font-weight:600;color:#93C5FD;")
            lay.addWidget(day_banner)

        presets_row = QHBoxLayout()
        presets_row.setSpacing(6)
        for hh, mm in ((9, 0), (12, 0), (15, 0), (18, 0)):
            b = QPushButton(f"{hh:02d}:{mm:02d}")
            b.setStyleSheet("padding:5px 8px;font-size:12px;")
            b.clicked.connect(lambda _=False, h=hh, m=mm: self._set_hm(h, m))
            presets_row.addWidget(b)
        lay.addLayout(presets_row)

        time_box = QHBoxLayout()
        time_box.setSpacing(10)
        time_lbl = QLabel("Час:")
        time_lbl.setStyleSheet("color:#9AA3B0;font-weight:600;")

        self.sb_hour = WheelColumn(23, dt.hour)
        colon = QLabel(":")
        colon.setStyleSheet("font-size:20px;font-weight:700;color:#9AA3B0;")
        self.sb_min = WheelColumn(59, dt.minute)

        time_box.addWidget(time_lbl)
        time_box.addStretch()
        time_box.addWidget(self.sb_hour)
        time_box.addWidget(colon)
        time_box.addWidget(self.sb_min)
        time_box.addStretch()
        lay.addLayout(time_box)

        wheel_hint = QLabel("Крути коліщатко миші або тягни цифри вгору/вниз")
        wheel_hint.setAlignment(Qt.AlignCenter)
        wheel_hint.setStyleSheet("color:#6B7380;font-size:10px;")
        lay.addWidget(wheel_hint)

        btns = QHBoxLayout()
        btn_cancel = QPushButton("Скасувати")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton("Застосувати")
        btn_ok.setObjectName("primary")
        btn_ok.clicked.connect(self._confirm)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

    def _set_hm(self, h, m):
        self.sb_hour.setValue(h, animate=True)
        self.sb_min.setValue(m, animate=True)

    def _confirm(self):
        if self.lock_date:
            d = self.fixed_date
        else:
            qd = self.cal.selectedDate()
            d = date(qd.year(), qd.month(), qd.day())
        res = datetime(d.year, d.month, d.day, self.sb_hour.value(), self.sb_min.value())
        self.selected.emit(res)
        self.accept()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.reject()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._confirm()
        else:
            super().keyPressEvent(e)


class PriorityPicker(QWidget):
    """Один кружок; клік розкриває три (червоний/жовтий/зелений); вибір згортає назад."""
    changed = Signal(int)
    ORDER = [2, 1, 0]

    def __init__(self, value=1, d=16):
        super().__init__()
        self.value, self.d, self.open = value, d, False
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Пріоритет: клік, щоб змінити")
        self._fit()

    def _slot(self):
        return self.d + 10

    def _fit(self):
        self.setFixedSize(self._slot() * (3 if self.open else 1), self.d + 10)
        self.update()

    def set_value(self, v):
        self.value = v
        self.update()

    def mousePressEvent(self, e):
        if not self.open:
            self.open = True
            self._fit()
            return
        i = max(0, min(2, int(e.position().x() // self._slot())))
        v = self.ORDER[i]
        self.open = False
        changed = v != self.value
        self.value = v
        self._fit()
        if changed:
            self.changed.emit(v)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        vals = self.ORDER if self.open else [self.value]
        for i, v in enumerate(vals):
            c = QPointF(self._slot() * i + self._slot() / 2, self.height() / 2)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(PRIO_COLORS[v]))
            p.drawEllipse(c, self.d / 2, self.d / 2)
            if self.open and v == self.value:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor("#FFFFFF"), 2))
                p.drawEllipse(c, self.d / 2 + 3, self.d / 2 + 3)


class RadialMenu(QWidget):
    """Колесо відкладення із сірою зовнішньою зоною скасування за межами круга часу."""
    SIZE = 440
    RING = 114
    DEAD = 35
    OUTER = 166
    HALF_SECTOR = 34
    ACCENT = QColor("#3B82F6")

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.values = [5, 30, 45, 60, 120]
        self.hover = 0

    def popup_at(self, gpos: QPoint):
        screen = QGuiApplication.screenAt(gpos) or QGuiApplication.primaryScreen()
        a = screen.availableGeometry()
        x = max(a.left(), min(gpos.x() - self.SIZE // 2, a.right() - self.SIZE))
        y = max(a.top(), min(gpos.y() - self.SIZE // 2, a.bottom() - self.SIZE))
        self.move(x, y)
        self.hover = 0
        self.show()

    def index_for(self, delta):
        dx, dy = delta.x(), delta.y()
        dist = math.hypot(dx, dy)
        if dist < self.DEAD:
            return 0
        if dist > self.OUTER:
            return None
        ang = math.degrees(math.atan2(dy, dx))
        for idx, axis in ((2, 0), (3, 90), (4, 180), (1, -90)):
            if abs((ang - axis + 180) % 360 - 180) <= self.HALF_SECTOR:
                return idx
        return None

    def set_hover(self, idx):
        if idx != self.hover:
            self.hover = idx
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c0 = QPointF(self.SIZE / 2, self.SIZE / 2)
        r = self.RING
        centers = [c0, c0 + QPointF(0, -r), c0 + QPointF(r, 0), c0 + QPointF(0, r), c0 + QPointF(-r, 0)]
        cancel = self.hover is None

        p.setPen(QPen(QColor(160, 168, 182, 220) if cancel else QColor(120, 128, 140, 110), 2))
        p.setBrush(QColor(82, 88, 98, 215) if cancel else QColor(42, 46, 54, 155))
        p.drawEllipse(c0, 212, 212)

        p.setPen(QColor("#FFFFFF") if cancel else QColor("#B4BCC8"))
        f_cancel = QFont("Segoe UI", 9, QFont.Bold if cancel else QFont.Normal)
        p.setFont(f_cancel)
        p.drawText(QRectF(c0.x() - 90, c0.y() - 205, 180, 22), Qt.AlignCenter, "✕ СКАСУВАТИ")
        p.drawText(QRectF(c0.x() - 90, c0.y() + 183, 180, 22), Qt.AlignCenter, "✕ СКАСУВАТИ")

        p.setPen(QPen(QColor(255, 255, 255, 45), 1.5, Qt.DashLine))
        p.setBrush(QColor(20, 23, 29, 235))
        p.drawEllipse(c0, self.OUTER, self.OUTER)

        order = [i for i in range(5) if i != self.hover] + ([self.hover] if not cancel else [])
        for i in order:
            hov = (i == self.hover)
            rad = (38 if i == 0 else 34) * (1.28 if hov else 1.0)
            pos = centers[i]
            if hov:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 120))
                p.drawEllipse(pos + QPointF(0, 4), rad, rad)
            alpha = 110 if cancel else 240
            p.setBrush(self.ACCENT if hov else QColor(43, 47, 54, alpha))
            p.setPen(QPen(QColor(255, 255, 255, 220 if hov else 45), 2))
            p.drawEllipse(pos, rad, rad)
            p.setPen(QColor("#FFFFFF") if hov else QColor(216, 220, 227, 110 if cancel else 255))
            f = QFont("Segoe UI", 11 if hov else 10)
            f.setBold(hov)
            p.setFont(f)
            p.drawText(QRectF(pos.x() - rad, pos.y() - rad, 2 * rad, 2 * rad),
                       Qt.AlignCenter | Qt.TextWordWrap, fmt_minutes(self.values[i]))


class SnoozeButton(QWidget):
    chosen = Signal(int)

    def __init__(self, get_values):
        super().__init__()
        self._get_values = get_values
        self.wheel = RadialMenu()
        self._pressed = False
        self.setFixedSize(56, 44)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Клік: відкласти на стандартний час.\nЗатисни й тягни: вибрати час.\nВідведи у сіру зовнішню зону: скасувати.")

    def _update_hover(self, gpos):
        center = QPointF(self.wheel.geometry().center())
        self.wheel.set_hover(self.wheel.index_for(gpos - center))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        self._pressed = True
        self.update()
        self.wheel.values = list(self._get_values())
        self.wheel.popup_at(e.globalPosition().toPoint())
        self._update_hover(e.globalPosition())

    def mouseMoveEvent(self, e):
        if self._pressed:
            self._update_hover(e.globalPosition())

    def mouseReleaseEvent(self, e):
        if not self._pressed:
            return
        self._pressed = False
        idx = self.wheel.hover
        self.wheel.hide()
        self.update()
        if idx is not None:
            self.chosen.emit(int(self.wheel.values[idx]))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#3B82F6") if self._pressed else QColor(255, 255, 255, 28))
        p.drawRoundedRect(self.rect(), 12, 12)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(QFont("Segoe UI Emoji", 15))
        p.drawText(self.rect(), Qt.AlignCenter, "⏱")


class SwipeButton(QWidget):
    done = Signal()
    rejected = Signal()
    GREEN, RED = QColor("#22C55E"), QColor("#EF4444")

    def __init__(self):
        super().__init__()
        self.setFixedHeight(44)
        self.setMinimumWidth(180)
        self.setCursor(Qt.PointingHandCursor)
        self.label_ok, self.label_no = "Готово", "Відхилити"
        self._offset, self._press_x, self._moved = 0.0, 0.0, False
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.OutBack)
        self._anim.valueChanged.connect(self._set_offset)

    def set_labels(self, ok, no):
        self.label_ok, self.label_no = ok, no
        self.update()

    def _threshold(self):
        return max(1.0, self.width() * 0.45)

    def _progress(self):
        return min(1.0, -self._offset / self._threshold())

    def _set_offset(self, v):
        self._offset = float(v)
        self.update()

    def reset(self):
        self._anim.stop()
        self._offset = 0.0
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._anim.stop()
            self._press_x = e.position().x()
            self._moved = False

    def mouseMoveEvent(self, e):
        if not (e.buttons() & Qt.LeftButton):
            return
        dx = e.position().x() - self._press_x
        if abs(dx) > 5:
            self._moved = True
        self._offset = max(-float(self.width()), min(0.0, dx))
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self._progress() >= 1.0:
            self.reset()
            self.rejected.emit()
        elif not self._moved:
            self.done.emit()
        else:
            self._anim.stop()
            self._anim.setStartValue(self._offset)
            self._anim.setEndValue(0.0)
            self._anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        prog = self._progress()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 20))
        p.drawRoundedRect(0, 0, w, h, 12, 12)
        rect = QRectF(self._offset, 0, w, h)
        p.setBrush(mix(self.GREEN, self.RED, prog))
        p.drawRoundedRect(rect, 12, 12)
        p.setPen(QColor("#FFFFFF"))
        f = QFont("Segoe UI", 12)
        f.setBold(True)
        p.setFont(f)
        p.drawText(rect, Qt.AlignCenter, self.label_no if prog >= 1.0 else self.label_ok)


# ==========================================================================
# Вікно-нагадування
# ==========================================================================
class NotificationWindow(Card):
    done = Signal(int)
    rejected = Signal(int)
    snoozed = Signal(int, int)
    user_hidden = Signal()
    open_list = Signal()
    moved = Signal(int, int)

    def __init__(self, get_wheel, saved_pos=None):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedWidth(365)
        self.task_id, self.saved_pos, self._drag = None, saved_pos, None

        self.dot = QLabel("●")
        self.header = QLabel()
        self.header.setStyleSheet("color:#9AA3B0;font-size:11px;font-weight:600;")
        self.badge = QLabel()
        self.badge.setStyleSheet("background:#3A3F48;border-radius:8px;padding:1px 8px;"
                                 "font-size:10px;color:#C9CED6;")
        btn_list, btn_hide = QToolButton(), QToolButton()
        btn_list.setText("☰")
        btn_list.setToolTip("Усі задачі та календар")
        btn_hide.setText("-")
        btn_hide.setStyleSheet("font-size:18px;font-weight:700;")
        btn_hide.setToolTip("Сховати (нагадає знову через вказаний у налаштуваннях час)")
        btn_list.clicked.connect(self.open_list)
        btn_hide.clicked.connect(self._hide_clicked)

        top = QHBoxLayout()
        for w in (self.dot, self.header, self.badge):
            top.addWidget(w)
        top.addStretch()
        top.addWidget(btn_list)
        top.addWidget(btn_hide)

        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setMinimumHeight(48)
        self.text.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.text.setStyleSheet("font-size:15px;font-weight:600;")
        self.meta = QLabel()
        self.meta.setStyleSheet("color:#6B7380;font-size:10px;")

        self.swipe = SwipeButton()
        self.snooze = SnoozeButton(get_wheel)
        self.swipe.done.connect(lambda: self.done.emit(self.task_id))
        self.swipe.rejected.connect(lambda: self.rejected.emit(self.task_id))
        self.snooze.chosen.connect(lambda m: self.snoozed.emit(self.task_id, m))
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self.swipe, 1)
        row.addWidget(self.snooze)

        hint = QLabel("← свайп кнопки: відхилити   ·   ⏱ затисни й тягни")
        hint.setStyleSheet("color:#6B7380;font-size:10px;")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(6)
        lay.addLayout(top)
        lay.addWidget(self.text)
        lay.addWidget(self.meta)
        lay.addLayout(row)
        lay.addWidget(hint)

    def _hide_clicked(self):
        self.hide()
        self.user_hidden.emit()

    def set_queue(self, n):
        self.badge.setText(f"ще {n}" if n > 0 else "")
        self.badge.setVisible(n > 0)

    def show_task(self, t, queue_left):
        self.task_id = t["id"]
        confirm = t["phase"] == "confirm"
        self.header.setText("Встигли?" if confirm else "Нагадування")
        self.swipe.set_labels("Так" if confirm else "Готово", "Ні" if confirm else "Відхилити")
        self.dot.setStyleSheet(f"color:{PRIO_COLORS[t['priority']]};font-size:14px;")
        self.text.setText(t["text"])
        c = datetime.fromtimestamp(t["created_at"])
        who = f"Створив(ла): {t['creator']}"
        if t["assignee"] != t["creator"]:
            who += f"  →  для {t['assignee']}"
        self.meta.setText(f"{who} · {c:%d.%m %H:%M}")
        self.set_queue(queue_left)
        self.swipe.reset()
        if not self.isVisible():
            self._place()
        self.adjustSize()
        self.show()
        self.raise_()

    def _place(self):
        if self.saved_pos:
            pt = QPoint(*self.saved_pos)
            if QGuiApplication.screenAt(pt) is not None:
                self.move(pt)
                return
        a = QGuiApplication.primaryScreen().availableGeometry()
        self.adjustSize()
        self.move(a.right() - self.width() - 20, a.bottom() - self.height() - 20)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _):
        if self._drag is not None:
            self._drag = None
            self.saved_pos = (self.x(), self.y())
            self.moved.emit(self.x(), self.y())


# ==========================================================================
# Створення задачі (Alt+Space) + реальна відправка по локальній мережі
# ==========================================================================
class CreateWindow(Card):
    created = Signal()
    sent_to_peer = Signal(dict, str, float, int)   # peer_dict, text, due_ts, priority

    def __init__(self, store, settings, get_peers=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.store, self.settings = store, settings
        self.get_peers = get_peers or (lambda: [])
        self.setFixedWidth(465)
        self._custom_dt = datetime.now() + timedelta(hours=1)

        title = QLabel("Нова задача")
        title.setStyleSheet("font-size:15px;font-weight:700;")
        self.prio = PriorityPicker(1)
        top = QHBoxLayout()
        top.addWidget(title)
        top.addStretch()
        top.addWidget(QLabel("Пріоритет"))
        top.addWidget(self.prio)

        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Що нагадати?")
        self.edit.setMinimumHeight(38)
        self.edit.returnPressed.connect(lambda: self._quick(0))

        # Вибір виконавця з локальної мережі
        assignee_row = QHBoxLayout()
        lbl_for = QLabel("Для кого:")
        lbl_for.setStyleSheet("color:#9AA3B0;font-size:12px;")
        self.assignee_box = QComboBox()
        self.assignee_box.setMinimumHeight(32)
        self.lan_badge = QLabel()
        self.lan_badge.setStyleSheet("color:#6B7380;font-size:11px;")
        assignee_row.addWidget(lbl_for)
        assignee_row.addWidget(self.assignee_box, 1)
        assignee_row.addWidget(self.lan_badge)

        self.qbtns = []
        grid = QGridLayout()
        grid.setSpacing(8)
        for i in range(4):
            b = QPushButton()
            b.setMinimumHeight(38)
            b.clicked.connect(lambda _=False, k=i: self._quick(k))
            self.qbtns.append(b)
            grid.addWidget(b, i // 2, i % 2)

        self.btn_pick_dt = QPushButton()
        self.btn_pick_dt.setMinimumHeight(38)
        self.btn_pick_dt.clicked.connect(self._open_dt_picker)
        add = QPushButton("Додати на цей час")
        add.setMinimumHeight(38)
        add.clicked.connect(self._custom)
        crow = QHBoxLayout()
        crow.addWidget(self.btn_pick_dt, 1)
        crow.addWidget(add)

        self.hint = QLabel()
        self.hint.setStyleSheet("color:#6B7380;font-size:10px;")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 14)
        lay.setSpacing(10)
        lay.addLayout(top)
        lay.addWidget(self.edit)
        lay.addLayout(assignee_row)
        lay.addLayout(grid)
        lay.addLayout(crow)
        lay.addWidget(self.hint)

    def _sync_custom_btn(self):
        self.btn_pick_dt.setText(f"📅  {self._custom_dt:%d.%m.%Y  %H:%M}")

    def _open_dt_picker(self):
        dlg = CustomDateTimeDialog(self, initial_dt=self._custom_dt, lock_date=False,
                                   title_text="Обери дату та час")
        if dlg.exec() == QDialog.Accepted:
            if dlg.lock_date:
                d = dlg.fixed_date
            else:
                qd = dlg.cal.selectedDate()
                d = date(qd.year(), qd.month(), qd.day())
            self._custom_dt = datetime(d.year, d.month, d.day, dlg.sb_hour.value(), dlg.sb_min.value())
            self._sync_custom_btn()
        self.edit.setFocus()

    def refresh_peers(self):
        """Оновлює список учасників у локальній мережі (навіть якщо вікно вже відкрите)."""
        prev_data = self.assignee_box.currentData()
        me = self.settings["user_name"]
        peers = self.get_peers()
        self.assignee_box.clear()
        self.assignee_box.addItem(f"{me} (Я)", None)
        for peer in peers:
            self.assignee_box.addItem(f"🌐 {peer['name']} ({peer['ip']})", peer)

        # Зберігаємо попередній вибір, якщо цей колега ще в мережі
        if isinstance(prev_data, dict):
            for idx in range(1, self.assignee_box.count()):
                item_peer = self.assignee_box.itemData(idx)
                if item_peer and item_peer.get("id") == prev_data.get("id"):
                    self.assignee_box.setCurrentIndex(idx)
                    break

        self.assignee_box.setEnabled(len(peers) > 0)
        if peers:
            self.lan_badge.setText(f"● У мережі: {len(peers)}")
            self.lan_badge.setStyleSheet("color:#22C55E;font-size:11px;font-weight:600;")
        else:
            self.lan_badge.setText("Лише ти в мережі")
            self.lan_badge.setStyleSheet("color:#6B7380;font-size:11px;")

    def open_new(self):
        self.edit.clear()
        self.edit.setStyleSheet("")
        self.prio.set_value(1)
        self.prio.open = False
        self.prio._fit()

        self.refresh_peers()
        self.assignee_box.setCurrentIndex(0)

        self._labels = []
        for b, q in zip(self.qbtns, self.settings["quick"]):
            label, _ = resolve_quick(q)
            self._labels.append(label)
            b.setText(label)
            b.setObjectName("primary" if b is self.qbtns[0] else "")
            b.style().unpolish(b)
            b.style().polish(b)

        self._custom_dt = (datetime.now() + timedelta(hours=1)).replace(second=0, microsecond=0)
        self._sync_custom_btn()
        self.hint.setText(f"Enter = «{self._labels[0]}»  ·  Esc = закрити")

        a = QGuiApplication.primaryScreen().availableGeometry()
        self.adjustSize()
        self.move(a.center().x() - self.width() // 2, a.center().y() - self.height() // 2 - 70)
        self.show()
        self.raise_()
        self.activateWindow()
        self.edit.setFocus()

    def _save(self, dt):
        text = self.edit.text().strip()
        if not text:
            self.edit.setStyleSheet("border:1px solid #EF4444;")
            self.edit.setFocus()
            return
        creator = self.settings["user_name"]
        target_peer = self.assignee_box.currentData()
        if isinstance(target_peer, dict):
            self.hide()
            self.sent_to_peer.emit(target_peer, text, dt.timestamp(), self.prio.value)
            return

        self.store.add(text, dt.timestamp(), self.prio.value, creator, creator)
        self.hide()
        self.created.emit()

    def _quick(self, i):
        _, dt = resolve_quick(self.settings["quick"][i])
        self._save(dt)

    def _custom(self):
        self._save(self._custom_dt)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)


# ==========================================================================
# Список, тижневий календар з перетягуванням (Drag & Drop), історія
# ==========================================================================
class TaskRow(QFrame):
    def __init__(self, t, ctl, history=False):
        super().__init__()
        self.setObjectName("row")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 10, 8)
        lay.setSpacing(10)

        if history:
            dot = QLabel("●")
            dot.setStyleSheet(f"color:{PRIO_COLORS[t['priority']]};font-size:14px;")
            lay.addWidget(dot)
        else:
            pk = PriorityPicker(t["priority"])
            pk.changed.connect(lambda v, tid=t["id"]: (ctl.store.set_priority(tid, v),
                                                       QTimer.singleShot(0, ctl.refresh_all)))
            lay.addWidget(pk)

        col = QVBoxLayout()
        col.setSpacing(1)
        text = QLabel(t["text"])
        text.setWordWrap(True)
        text.setStyleSheet("font-size:14px;font-weight:600;")
        c = datetime.fromtimestamp(t["created_at"])
        meta = f"створив(ла) {t['creator']}"
        if t["assignee"] != t["creator"]:
            meta += f" → для {t['assignee']}"
        meta += f" · {c:%d.%m %H:%M}"
        ml = QLabel(meta)
        ml.setStyleSheet("color:#6B7380;font-size:10px;")
        col.addWidget(text)
        col.addWidget(ml)
        lay.addLayout(col, 1)

        if history:
            st = "✓ Виконано" if t["status"] == "done" else "✕ Відхилено"
            fin = datetime.fromtimestamp(t["finished_at"] or t["created_at"])
            dl = QLabel(f"{st}\n{fin:%d.%m %H:%M}")
            dl.setStyleSheet("color:#9AA3B0;font-size:11px;")
            dl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lay.addWidget(dl)
            b = QToolButton()
            b.setText("↩")
            b.setToolTip("Повернути в активні (через 5 хв)")
            b.clicked.connect(lambda: ctl.restore_task(t["id"]))
            lay.addWidget(b)
        else:
            overdue = t["due_at"] < time.time()
            dl = QLabel(fmt_due(t["due_at"]))
            dl.setStyleSheet(f"color:{'#EF4444' if overdue else '#9AA3B0'};font-size:12px;")
            lay.addWidget(dl)
            # Кнопка переслати задачу колезі в локальній мережі
            if ctl.network_peers:
                fwd = QToolButton()
                fwd.setText("↗")
                fwd.setToolTip("Переслати задачу колезі в мережі")
                fwd.clicked.connect(lambda _=False, task=t: ctl.forward_task_dialog(task))
                lay.addWidget(fwd)
            ok, rm = QToolButton(), QToolButton()
            ok.setText("✓")
            ok.setToolTip("Виконано")
            rm.setText("✕")
            rm.setToolTip("Відхилити")
            ok.clicked.connect(lambda: ctl.finish_task(t["id"], "done"))
            rm.clicked.connect(lambda: ctl.finish_task(t["id"], "dismissed"))
            lay.addWidget(ok)
            lay.addWidget(rm)


class DraggableTaskChip(QLabel):
    """Картка задачі в тижневому календарі, яку можна перетягнути на інший день."""
    def __init__(self, task):
        super().__init__()
        self.task = task
        self._drag_start = None
        dt = datetime.fromtimestamp(task["due_at"])
        color = QColor(PRIO_COLORS[task["priority"]])
        done = task["status"] == "done"
        body_txt = html.escape(task["text"])
        txt = f"<b>{dt:%H:%M}</b> {'<s>' + body_txt + '</s>' if done else body_txt}"
        self.setText(txt)
        self.setTextFormat(Qt.RichText)
        self.setWordWrap(True)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip(f"{task['text']}\n{fmt_due(task['due_at'])} · {PRIO_NAMES[task['priority']]}\n(Перетягни на інший день, щоб перенести)")
        rgba = f"rgba({color.red()},{color.green()},{color.blue()},{0.08 if done else 0.20})"
        self.setStyleSheet(f"background:{rgba};border-left:3px solid {color.name()};"
                           f"border-radius:7px;padding:6px 8px;"
                           f"color:{'#6B7380' if done else '#E8EBF0'};")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_start = e.position().toPoint()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not (e.buttons() & Qt.LeftButton) or self._drag_start is None:
            return
        if (e.position().toPoint() - self._drag_start).manhattanLength() < QApplication.startDragDistance():
            return
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData("application/x-nagaduvalka-task", json.dumps(self.task).encode("utf-8"))
        drag.setMimeData(mime)
        pm = self.grab()
        drag.setPixmap(pm)
        drag.setHotSpot(e.position().toPoint())
        self.setCursor(Qt.ClosedHandCursor)
        drag.exec(Qt.MoveAction)
        self.setCursor(Qt.OpenHandCursor)


class DayColumnFrame(QFrame):
    """Стовпець дня в тижневому календарі, що приймає перетягнуті задачі."""
    task_dropped = Signal(dict, date)

    def __init__(self, day: date, is_today: bool):
        super().__init__()
        self.day = day
        self.default_name = "today" if is_today else "col"
        self.setObjectName(self.default_name)
        self.setMinimumWidth(124)
        self.setAcceptDrops(True)

    def _set_highlight(self, active: bool):
        self.setObjectName("colDrop" if active else self.default_name)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat("application/x-nagaduvalka-task"):
            self._set_highlight(True)
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragLeaveEvent(self, _):
        self._set_highlight(False)

    def dropEvent(self, e):
        self._set_highlight(False)
        if e.mimeData().hasFormat("application/x-nagaduvalka-task"):
            raw = bytes(e.mimeData().data("application/x-nagaduvalka-task")).decode("utf-8")
            task = json.loads(raw)
            e.acceptProposedAction()
            QTimer.singleShot(0, lambda: self.task_dropped.emit(task, self.day))


class WeekView(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.store = ctl.store
        self.monday = self._monday(date.today())
        prev, nxt, today = QPushButton("◀"), QPushButton("▶"), QPushButton("Сьогодні")
        prev.clicked.connect(lambda: self.shift(-1))
        nxt.clicked.connect(lambda: self.shift(1))
        today.clicked.connect(self.go_today)
        self.title = QLabel()
        self.title.setStyleSheet("font-size:14px;font-weight:600;")
        hint = QLabel("Підказка: перетягни задачу на потрібний день, щоб змінити дату й час")
        hint.setStyleSheet("color:#6B7380;font-size:11px;")

        bar = QHBoxLayout()
        bar.addWidget(prev)
        bar.addWidget(nxt)
        bar.addWidget(today)
        bar.addSpacing(10)
        bar.addWidget(self.title)
        bar.addStretch()
        bar.addWidget(hint)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.addLayout(bar)
        lay.addWidget(self.scroll, 1)

    @staticmethod
    def _monday(d):
        return d - timedelta(days=d.weekday())

    def shift(self, n):
        self.monday += timedelta(weeks=n)
        self.refresh()

    def go_today(self):
        self.monday = self._monday(date.today())
        self.refresh()

    def _on_task_dropped(self, task: dict, target_day: date):
        old_dt = datetime.fromtimestamp(task["due_at"])
        init_dt = datetime(target_day.year, target_day.month, target_day.day, old_dt.hour, old_dt.minute)
        dlg = CustomDateTimeDialog(self, initial_dt=init_dt, lock_date=True,
                                   title_text="Перенести задачу: обери час")
        if dlg.exec() == QDialog.Accepted:
            new_dt = datetime(target_day.year, target_day.month, target_day.day,
                              dlg.sb_hour.value(), dlg.sb_min.value())
            self.store.reschedule(task["id"], new_dt.timestamp())
            self.ctl.refresh_all()

    def refresh(self):
        sunday = self.monday + timedelta(days=6)
        self.title.setText(f"{self.monday:%d.%m} – {sunday:%d.%m.%Y}")
        start = datetime.combine(self.monday, datetime.min.time())
        end = start + timedelta(days=7)
        by_day = {i: [] for i in range(7)}
        for t in self.store.between(start.timestamp(), end.timestamp()):
            idx = (datetime.fromtimestamp(t["due_at"]).date() - self.monday).days
            if 0 <= idx < 7:
                by_day[idx].append(t)

        body = QWidget()
        row = QHBoxLayout(body)
        row.setSpacing(8)
        for i in range(7):
            day = self.monday + timedelta(days=i)
            is_today = (day == date.today())
            col = DayColumnFrame(day, is_today)
            col.task_dropped.connect(self._on_task_dropped)
            cl = QVBoxLayout(col)
            cl.setContentsMargins(8, 8, 8, 8)
            cl.setSpacing(6)
            hd = QLabel(f"{WD_SHORT[i]}  {day:%d.%m}")
            hd.setStyleSheet(f"font-weight:700;color:{'#60A5FA' if is_today else '#9AA3B0'};")
            cl.addWidget(hd)
            for t in by_day[i]:
                cl.addWidget(DraggableTaskChip(t))
            cl.addStretch()
            row.addWidget(col, 1)
        self.scroll.setWidget(body)


class TaskListWindow(QMainWindow):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.setWindowTitle(APP_NAME)
        self.resize(980, 640)
        central = QWidget()
        self.setCentralWidget(central)

        title = QLabel(APP_NAME)
        title.setStyleSheet("font-size:18px;font-weight:700;")
        self.lan_status = QLabel("● Локальна мережа: пошук...")
        self.lan_status.setStyleSheet("color:#9AA3B0;font-size:12px;margin-left:10px;")

        new = QPushButton("＋ Нова задача")
        new.setObjectName("primary")
        new.clicked.connect(ctl.new_task)
        gear = QPushButton("⚙ Налаштування")
        gear.clicked.connect(ctl.open_settings)
        head = QHBoxLayout()
        head.addWidget(title)
        head.addWidget(self.lan_status)
        head.addStretch()
        head.addWidget(new)
        head.addWidget(gear)

        self.active_box, self.hist_box = QVBoxLayout(), QVBoxLayout()
        self.week = WeekView(ctl)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._scroll(self.active_box), "Активні")
        self.tabs.addTab(self.week, "Тиждень")
        self.tabs.addTab(self._scroll(self.hist_box), "Історія")

        lay = QVBoxLayout(central)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.addLayout(head)
        lay.addWidget(self.tabs, 1)

    def update_lan_status(self, peers: list):
        if peers:
            names = ", ".join(p["name"] for p in peers[:4])
            if len(peers) > 4:
                names += f" +{len(peers) - 4}"
            self.lan_status.setText(f"● У мережі ({len(peers)}): {names}")
            self.lan_status.setStyleSheet("color:#22C55E;font-size:12px;font-weight:600;margin-left:10px;")
        else:
            self.lan_status.setText("● У мережі: інших ПК поки не знайдено")
            self.lan_status.setStyleSheet("color:#6B7380;font-size:12px;margin-left:10px;")

    @staticmethod
    def _scroll(box):
        inner = QWidget()
        box.setParent(None)
        inner.setLayout(box)
        box.setSpacing(8)
        box.setContentsMargins(0, 10, 6, 10)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(inner)
        return sa

    def refresh(self):
        s = self.ctl.store
        clear_layout(self.active_box)
        active = s.active()
        if not active:
            self.active_box.addWidget(QLabel("Активних задач немає. Натисни Alt+Space, щоб додати."))
        for t in active:
            self.active_box.addWidget(TaskRow(t, self.ctl))
        self.active_box.addStretch()

        clear_layout(self.hist_box)
        for t in s.history():
            self.hist_box.addWidget(TaskRow(t, self.ctl, history=True))
        self.hist_box.addStretch()
        self.week.refresh()


# ==========================================================================
# Налаштування
# ==========================================================================
class QuickSlotEditor(QWidget):
    KINDS = [("in", "Через (хв)"), ("today", "Сьогодні о"),
             ("tomorrow", "Завтра о"), ("weekday", "У день тижня")]

    def __init__(self, q):
        super().__init__()
        self.kind = QComboBox()
        for k, name in self.KINDS:
            self.kind.addItem(name, k)
        self.minutes = QSpinBox()
        self.minutes.setRange(1, 1440)
        self.minutes.setSuffix(" хв")
        self.wday = QComboBox()
        self.wday.addItems(WD_FULL)
        self.time = QTimeEdit()
        self.time.setDisplayFormat("HH:mm")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        for w in (self.kind, self.minutes, self.wday, self.time):
            lay.addWidget(w)
        self.kind.currentIndexChanged.connect(self._sync)
        self.kind.setCurrentIndex([k for k, _ in self.KINDS].index(q["kind"]))
        self.minutes.setValue(int(q.get("minutes", 15)))
        self.wday.setCurrentIndex(int(q.get("weekday", 0)))
        h, m = (int(x) for x in q.get("time", "09:00").split(":"))
        self.time.setTime(QTime(h, m))
        self._sync()

    def _sync(self):
        k = self.kind.currentData()
        self.minutes.setVisible(k == "in")
        self.wday.setVisible(k == "weekday")
        self.time.setVisible(k != "in")

    def value(self):
        return {"kind": self.kind.currentData(), "minutes": self.minutes.value(),
                "weekday": self.wday.currentIndex(), "time": self.time.time().toString("HH:mm")}


class SettingsDialog(QDialog):
    def __init__(self, settings):
        super().__init__(None, Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.settings = settings
        self.setWindowTitle("Налаштування")
        self.name = QLineEdit(settings["user_name"])
        self.wheel = []
        wheel_form = QFormLayout()
        for label, v in zip(["Центр (простий клік)", "Вгору", "Вправо", "Вниз", "Вліво"], settings["wheel"]):
            sb = QSpinBox()
            sb.setRange(0, 1440)
            sb.setSuffix(" хв")
            sb.setValue(int(v))
            wheel_form.addRow(label, sb)
            self.wheel.append(sb)

        self.slots = [QuickSlotEditor(q) for q in settings["quick"]]
        slots_lay = QVBoxLayout()
        for s in self.slots:
            slots_lay.addWidget(s)

        self.sound = QCheckBox("Звуковий сигнал")
        self.sound.setChecked(settings["sound"])
        self.auto = QCheckBox("Запускати разом із Windows (фоново у трей)")
        self.auto.setChecked(settings["autostart"])
        self.auto.setEnabled(sys.platform == "win32")
        self.rerem = QSpinBox()
        self.rerem.setRange(0, 240)
        self.rerem.setSuffix(" хв (0 = не нагадувати)")
        self.rerem.setValue(settings["rerem_minutes"])

        def title(t):
            l = QLabel(t)
            l.setStyleSheet("font-weight:700;font-size:14px;margin-top:8px;")
            return l

        left, right = QVBoxLayout(), QVBoxLayout()
        left.addWidget(title("Твоє ім'я (видиме в мережі)"))
        left.addWidget(self.name)
        left.addWidget(title("Колесо відкладення"))
        left.addLayout(wheel_form)
        left.addStretch()
        right.addWidget(title("Швидкі варіанти часу при створенні"))
        right.addLayout(slots_lay)
        right.addWidget(title("Поведінка"))
        right.addWidget(self.sound)
        right.addWidget(self.auto)
        rr = QFormLayout()
        rr.addRow("Відкласти при натисканні «-»:", self.rerem)
        right.addLayout(rr)
        right.addStretch()

        cols = QHBoxLayout()
        cols.setSpacing(24)
        cols.addLayout(left)
        cols.addLayout(right)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(cols)
        lay.addWidget(bb)

    def apply(self):
        s = self.settings
        if self.name.text().strip():
            s["user_name"] = self.name.text().strip()
        s["wheel"] = [b.value() for b in self.wheel]
        s["quick"] = [e.value() for e in self.slots]
        s["sound"] = self.sound.isChecked()
        s["autostart"] = self.auto.isChecked()
        s["rerem_minutes"] = self.rerem.value()


# ==========================================================================
# Трей з підсвічуванням прихованих задач, гаряча клавіша Alt+Space
# ==========================================================================
def make_tray_icon(count=0, hidden_alert=False):
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)

    ico_file = resource_path("app_icon.ico")
    base_icon = QIcon(str(ico_file)) if ico_file.exists() else QIcon()

    if not base_icon.isNull():
        if hidden_alert and count > 0:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(245, 158, 11, 190))
            p.drawRoundedRect(QRectF(0, 0, 64, 64), 14, 14)
            p.drawPixmap(4, 4, base_icon.pixmap(56, 56))
        else:
            p.drawPixmap(0, 0, base_icon.pixmap(64, 64))
    else:
        if hidden_alert and count > 0:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(245, 158, 11, 120))
            p.drawEllipse(QPointF(32, 32), 32, 32)
            p.setBrush(QColor("#F59E0B"))
            p.drawEllipse(QPointF(32, 32), 26, 26)
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#3B82F6"))
            p.drawEllipse(QPointF(32, 32), 28, 28)

        p.setPen(QPen(QColor("#FFFFFF"), 5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(32, 32, 32, 15)
        p.drawLine(32, 32, 44, 38)

    if count > 0:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#EF4444"))
        p.drawEllipse(QPointF(46, 18), 17, 17)
        p.setPen(QColor("#FFFFFF"))
        f = QFont("Segoe UI", 15)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(29, 1, 34, 34), Qt.AlignCenter, str(count) if count < 10 else "9+")
    p.end()
    return QIcon(pm)


class HotkeyFilter(QAbstractNativeEventFilter):
    """Глобальна Alt+Space (або запасна Ctrl+Alt+N) через WinAPI."""
    ID = 0xA001
    MOD_ALT = 0x0001
    MOD_CONTROL = 0x0002
    MOD_NOREPEAT = 0x4000
    VK_SPACE = 0x20
    VK_N = 0x4E

    def __init__(self, callback):
        super().__init__()
        self.cb, self.ok = callback, False
        self.shortcut_label = "Alt+Space"

    def register(self):
        try:
            if ctypes.windll.user32.RegisterHotKey(None, self.ID, self.MOD_ALT | self.MOD_NOREPEAT, self.VK_SPACE):
                self.ok = True
                self.shortcut_label = "Alt+Space"
                return True
            if ctypes.windll.user32.RegisterHotKey(None, self.ID, self.MOD_ALT | self.MOD_CONTROL | self.MOD_NOREPEAT, self.VK_N):
                self.ok = True
                self.shortcut_label = "Ctrl+Alt+N"
                return True
        except Exception:
            self.ok = False
        return self.ok

    def unregister(self):
        try:
            if self.ok:
                ctypes.windll.user32.UnregisterHotKey(None, self.ID)
        except Exception:
            pass

    def nativeEventFilter(self, event_type, message):
        try:
            if self.ok and bytes(event_type) == b"windows_generic_MSG":
                import ctypes.wintypes as wt
                msg = wt.MSG.from_address(int(message))
                if msg.message == 0x0312 and msg.wParam == self.ID:
                    QTimer.singleShot(0, self.cb)
        except Exception:
            pass
        return False, 0


# ==========================================================================
# Контролер
# ==========================================================================
class Controller(QObject):
    def __init__(self, app, settings):
        super().__init__()
        self.app, self.settings, self.store = app, settings, Store()
        self.seen, self.current_id = set(), None
        self.user_hidden, self.hidden_at, self.dnd = False, 0.0, False
        self._tray_state = (-1, False)
        self.network_peers = []

        self.notif = NotificationWindow(lambda: self.settings["wheel"], self.settings["win_pos"])
        self.notif.done.connect(lambda i: self.resolve(i, "done"))
        self.notif.rejected.connect(lambda i: self.resolve(i, "dismissed"))
        self.notif.snoozed.connect(self.snooze)
        self.notif.user_hidden.connect(self._on_user_hidden)
        self.notif.open_list.connect(self.open_list)
        self.notif.moved.connect(lambda x, y: self.settings.__setitem__("win_pos", [x, y]))

        self.create_win = CreateWindow(self.store, self.settings, lambda: self.network_peers)
        self.create_win.created.connect(self.on_created)
        self.create_win.sent_to_peer.connect(self._send_task_to_peer)
        self.list_win = TaskListWindow(self)

        # Запускаємо фоновий потік локальної мережі
        self.lan_worker = LanNetworkWorker(lambda: self.settings["user_name"])
        self.lan_worker.peers_updated.connect(self._on_peers_updated)
        self.lan_worker.task_received.connect(self._on_lan_task_received)
        self.lan_worker.start()

        self.tray = QSystemTrayIcon(make_tray_icon(0, False), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu()
        self.act_new = QAction("Нова задача   (Alt+Space)", menu)
        self.act_new.triggered.connect(self.new_task)
        menu.addAction(self.act_new)

        for text, fn in (("Усі задачі", self.open_list),
                         ("Показати нагадування", self.show_reminder)):
            a = QAction(text, menu)
            a.triggered.connect(fn)
            menu.addAction(a)
        self.dnd_action = QAction("Не турбувати", menu, checkable=True)
        self.dnd_action.toggled.connect(self.set_dnd)
        menu.addAction(self.dnd_action)
        menu.addSeparator()
        for text, fn in (("Налаштування", self.open_settings), ("Вийти", self.quit)):
            a = QAction(text, menu)
            a.triggered.connect(fn)
            menu.addAction(a)
        self._menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_clicked)
        self.tray.show()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.minute = QTimer(self)
        self.minute.timeout.connect(lambda: self.list_win.isVisible() and self.list_win.refresh())
        self.minute.start(60000)
        QTimer.singleShot(300, self.tick)

    def _on_peers_updated(self, peers: list):
        self.network_peers = peers
        self.list_win.update_lan_status(peers)
        if self.create_win.isVisible():
            self.create_win.refresh_peers()

    def _send_task_to_peer(self, peer: dict, text: str, due_ts: float, priority: int):
        creator = self.settings["user_name"]
        payload = {
            "type": "task",
            "text": text,
            "due_at": due_ts,
            "priority": priority,
            "creator": creator,
            "assignee": peer["name"],
        }
        ok, err = send_task_over_lan(peer["ip"], peer["port"], payload)
        if ok:
            self.tray.showMessage(
                APP_NAME,
                f"Задачу «{text}» передано для {peer['name']} ({fmt_due(due_ts)}).",
                QSystemTrayIcon.Information,
                3500
            )
        else:
            ans = QMessageBox.question(
                None,
                APP_NAME,
                f"Не вдалося доставити задачу для {peer['name']} ({peer['ip']}).\n"
                f"Зберегти її собі локально?\n\nДеталі: {err}",
                QMessageBox.Yes | QMessageBox.No
            )
            if ans == QMessageBox.Yes:
                self.store.add(text, due_ts, priority, creator, creator)
                self.refresh_all()

    def forward_task_dialog(self, task: dict):
        if not self.network_peers:
            QMessageBox.information(self.list_win, APP_NAME, "У локальній мережі зараз немає інших активних учасників.")
            return
        items = [f"{p['name']} ({p['ip']})" for p in self.network_peers]
        choice, ok = QInputDialog.getItem(
            self.list_win,
            "Переслати задачу",
            f"Кому в локальній мережі передати «{task['text']}»?",
            items,
            0,
            False
        )
        if ok and choice:
            idx = items.index(choice)
            peer = self.network_peers[idx]
            self._send_task_to_peer(peer, task["text"], task["due_at"], task["priority"])

    def _on_lan_task_received(self, msg: dict):
        text = str(msg.get("text", "")).strip()
        if not text:
            return
        due_at = float(msg.get("due_at", time.time()))
        priority = int(msg.get("priority", 1))
        creator = str(msg.get("creator") or msg.get("sender_ip") or "Колега")
        me = self.settings["user_name"]

        self.store.add(text, due_at, priority, creator, me)
        self.refresh_all()
        if not self.dnd:
            self.tray.showMessage(
                f"Нова задача від {creator}",
                f"{text} ({fmt_due(due_at)})",
                QSystemTrayIcon.Information,
                4500
            )
            if self.settings["sound"]:
                QApplication.beep()

    def set_hotkey_label(self, label):
        self.act_new.setText(f"Нова задача   ({label})")

    def new_task(self):
        self.create_win.open_new()

    def open_list(self):
        self.list_win.refresh()
        self.list_win.show()
        self.list_win.raise_()
        self.list_win.activateWindow()

    def open_settings(self):
        dlg = SettingsDialog(self.settings)
        if dlg.exec() == QDialog.Accepted:
            dlg.apply()
            try:
                set_autostart(self.settings["autostart"])
            except Exception:
                pass
            self.refresh_all()

    def refresh_all(self):
        if self.list_win.isVisible():
            self.list_win.refresh()
        self.tick()

    def on_created(self):
        self.refresh_all()

    def finish_task(self, tid, status):
        self.store.finish(tid, status)
        self.after_action(tid)

    def restore_task(self, tid):
        self.store.restore(tid, time.time() + 300)
        self.refresh_all()

    def resolve(self, tid, status):
        self.store.finish(tid, status)
        self.after_action(tid)

    def snooze(self, tid, minutes):
        self.store.snooze(tid, time.time() + minutes * 60)
        self.after_action(tid)

    def after_action(self, tid):
        self.seen.discard(tid)
        if self.current_id == tid:
            self.current_id = None
        self.user_hidden = False
        self.refresh_all()

    def set_dnd(self, on):
        self.dnd = on
        if on:
            self.notif.hide()
            self.current_id = None
        else:
            self.tick()

    def _on_user_hidden(self):
        self.user_hidden, self.hidden_at = True, time.time()
        self.tick()

    def show_reminder(self):
        due = self.store.due(time.time())
        if due:
            self._show_due(due, beep=False)
        else:
            self.open_list()

    def _tray_clicked(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.show_reminder()
        elif reason == QSystemTrayIcon.DoubleClick:
            self.open_list()

    def quit(self):
        self.lan_worker.stop()
        self.tray.hide()
        self.app.quit()

    def _show_due(self, due, beep):
        t = due[0]
        self.current_id = t["id"]
        self.user_hidden = False
        self.seen |= {x["id"] for x in due}
        self.notif.show_task(t, len(due) - 1)
        if beep and self.settings["sound"]:
            QApplication.beep()

    def _update_tray(self, n, hidden_alert):
        state = (n, hidden_alert)
        if state != self._tray_state:
            self._tray_state = state
            self.tray.setIcon(make_tray_icon(n, hidden_alert))
            tip = f"{APP_NAME}: задач до виконання {n}" if n else APP_NAME
            if hidden_alert and n:
                tip += " (сховано — клікни, щоб відкрити)"
            self.tray.setToolTip(tip)

    def tick(self):
        now = time.time()
        due = self.store.due(now)
        ids = {t["id"] for t in due}
        self._update_tray(len(due), self.user_hidden and len(due) > 0)
        self.seen &= ids
        if not due:
            if self.notif.isVisible():
                self.notif.hide()
            self.current_id, self.user_hidden = None, False
            return
        if self.dnd:
            return
        new = [t for t in due if t["id"] not in self.seen]
        if self.notif.isVisible() and self.current_id in ids:
            self.seen |= ids
            self.notif.set_queue(len(due) - 1)
            return
        if self.user_hidden:
            rerem = self.settings["rerem_minutes"]
            if new or (rerem > 0 and now - self.hidden_at >= rerem * 60):
                self._show_due(due, beep=bool(new))
            return
        self._show_due(due, beep=bool(new))


# ==========================================================================
def main():
    # Відокремлюємо іконку від стандартного python.exe у панелі завдань Windows
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(build_app_icon())
    app.setStyleSheet(STYLE)

    lock = QLockFile(str(DATA_DIR / "app.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, APP_NAME,
                                "Програма вже запущена. Шукай іконку в треї біля годинника Windows.")
        return 0

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.warning(None, APP_NAME, "Системний трей недоступний.")

    settings = Settings()
    if not settings["user_name"]:
        name, ok = QInputDialog.getText(None, APP_NAME, "Як тебе звати?", text=getpass.getuser())
        if not ok or not name.strip():
            return 0
        settings["user_name"] = name.strip()

    is_background = "--background" in sys.argv

    # Оновлюємо запис в автозапуску, щоб гарантовано передавався прапорець --background
    if settings["autostart"]:
        try:
            set_autostart(True)
        except Exception:
            pass
        if settings.is_first_run:
            settings.save()

    ctl = Controller(app, settings)
    hk = None
    if sys.platform == "win32":
        hk = HotkeyFilter(ctl.new_task)
        app.installNativeEventFilter(hk)
        if hk.register():
            ctl.set_hotkey_label(hk.shortcut_label)
        elif not is_background:
            ctl.tray.showMessage(APP_NAME, "Alt+Space зайнято іншою програмою. "
                                           "Нову задачу можна створити через трей.",
                                 QSystemTrayIcon.Warning, 6000)
    elif not is_background:
        ctl.tray.showMessage(APP_NAME, "Глобальна гаряча клавіша працює лише у Windows.",
                             QSystemTrayIcon.Information, 3000)

    # Відкриваємо вікно створення задачі ТІЛЬКИ при ручному запуску програми, а не при старті Windows
    if not is_background and len(ctl.store.active()) == 0:
        QTimer.singleShot(500, ctl.new_task)

    code = app.exec()
    if hk:
        hk.unregister()
    return code


if __name__ == "__main__":
    sys.exit(main())