"""WhatsApp IQ — PySide6 Sidekick-Style Always-On-Top OS Overlay.

Modeled on the Sidekick desktop overlay pattern (FramelessWindowHint + WindowStaysOnTopHint
+ Tool + native Qt HiDPI positioning via screen.availableGeometry()):
  - FloatingPill stays ALWAYS VISIBLE along the right edge of your Windows screen
    above WhatsApp Desktop, WhatsApp Web, Chrome, Brave, or any other app.
  - Triggered strictly by:
      1) Clicking the floating pill (expands/collapses the rounded SidekickDrawer) or Snap button.
      2) Taking a screenshot (Win + Shift + S / PrtSc / copying an image) — event-driven
         via QApplication.clipboard().dataChanged (NO continuous screen watching!).
  - Supports uploading ANY WhatsApp format directly inside the drawer (drag-and-drop,
    Upload File dialog, Snap Screen crosshair overlay, Ctrl+V paste, or quick text/URL composer).
  - Global hotkeys (optional via pynput):
      - Ctrl + Shift + Space : Toggle WhatsApp IQ Drawer
      - Ctrl + Shift + S     : Instant Built-in Region Snip Overlay
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import httpx
from PySide6.QtCore import (
    QBuffer,
    QEasingCurve,
    QIODevice,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
    QObject,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

DEFAULT_LOCAL_API = "http://127.0.0.1:8000"


def _user_config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "WhatsAppIQ" / "config.json"
    return Path.home() / ".whatsapp_iq_sidekick.json"


def _bundled_config_candidates() -> list[Path]:
    paths: list[Path] = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        paths.append(exe_dir / "sidekick_config.json")
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            paths.append(Path(meipass) / "sidekick_config.json")
    else:
        paths.append(Path(__file__).resolve().parent / "sidekick_config.json")
    return paths


def _read_json_file(path: Path) -> dict[str, Any]:
    try:
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def load_sidekick_config(user_cfg_path: Path | None = None) -> dict[str, str]:
    """Resolve active Sidekick URLs: env vars > saved user config > bundled config > localhost."""
    api_url = DEFAULT_LOCAL_API
    dashboard_url = ""

    for cand in reversed(_bundled_config_candidates()):
        data = _read_json_file(cand)
        if data.get("api_url"):
            api_url = str(data["api_url"]).strip().rstrip("/")
        if data.get("dashboard_url"):
            dashboard_url = str(data["dashboard_url"]).strip().rstrip("/")

    u_path = user_cfg_path or _user_config_path()
    user_data = _read_json_file(u_path)
    if user_data.get("api_url"):
        api_url = str(user_data["api_url"]).strip().rstrip("/")
    if user_data.get("dashboard_url"):
        dashboard_url = str(user_data["dashboard_url"]).strip().rstrip("/")

    env_api = os.environ.get("WHATSAPP_IQ_API_URL", "").strip().rstrip("/")
    env_dash = os.environ.get("WHATSAPP_IQ_DASHBOARD_URL", "").strip().rstrip("/")
    if env_api:
        api_url = env_api
    if env_dash:
        dashboard_url = env_dash

    return {
        "api_url": api_url or DEFAULT_LOCAL_API,
        "dashboard_url": dashboard_url or api_url or DEFAULT_LOCAL_API,
    }


def save_sidekick_config(
    api_url: str,
    dashboard_url: str = "",
    user_cfg_path: Path | None = None,
) -> dict[str, str]:
    """Persist user-configured backend and dashboard URLs for portable .exe usage."""
    clean_api = api_url.strip().rstrip("/") or DEFAULT_LOCAL_API
    clean_dash = dashboard_url.strip().rstrip("/")
    u_path = user_cfg_path or _user_config_path()
    u_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"api_url": clean_api, "dashboard_url": clean_dash}
    u_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    global API_BASE, DASHBOARD_URL
    API_BASE = clean_api
    DASHBOARD_URL = clean_dash or clean_api
    return {"api_url": API_BASE, "dashboard_url": DASHBOARD_URL}


def get_api_base() -> str:
    return load_sidekick_config()["api_url"]


def get_dashboard_url() -> str:
    return load_sidekick_config()["dashboard_url"]


def is_remote_url(url: str) -> bool:
    low = (url or "").lower()
    return low.startswith(("http://", "https://")) and not any(
        host in low for host in ("127.0.0.1", "localhost", "::1")
    )


_INIT_CFG = load_sidekick_config()
API_BASE = _INIT_CFG["api_url"]
DASHBOARD_URL = _INIT_CFG["dashboard_url"]

TIER_META: dict[str, dict[str, str]] = {
    "LOW_RISK": {
        "label": "SAFE TO READ — Looks Harmless",
        "bg": "#064e3b",
        "border": "#10b981",
        "fg": "#a7f3d0",
        "dot": "#10b981",
    },
    "CAUTION": {
        "label": "WAIT & VERIFY — Viral Pressure Tricks",
        "bg": "#78350f",
        "border": "#f59e0b",
        "fg": "#fde68a",
        "dot": "#f59e0b",
    },
    "HIGH_RISK": {
        "label": "DO NOT FORWARD — High Fake / Scam Risk",
        "bg": "#881337",
        "border": "#f43f5e",
        "fg": "#fecdd3",
        "dot": "#f43f5e",
    },
    "DEBUNKED_ONLINE": {
        "label": "CONFIRMED FAKE — Debunked",
        "bg": "#991b1b",
        "border": "#ef4444",
        "fg": "#ffffff",
        "dot": "#ef4444",
    },
}

UPLOAD_FILTER = (
    "All WhatsApp Formats (*.png *.jpg *.jpeg *.webp *.bmp *.ogg *.opus *.mp3 *.wav *.m4a *.aac *.flac "
    "*.mp4 *.webm *.mov *.mkv *.avi *.3gp *.pdf *.txt *.zip *.json *.csv);;"
    "Images / Screenshots (*.png *.jpg *.jpeg *.webp *.bmp);;"
    "Voice Notes / Audio (*.ogg *.opus *.mp3 *.wav *.m4a *.aac *.flac);;"
    "Videos (*.mp4 *.webm *.mov *.mkv *.avi *.3gp);;"
    "PDF Circulars (*.pdf);;"
    "WhatsApp Chat Exports (*.txt *.zip *.json *.csv)"
)


def _ui_font_family() -> str:
    if QApplication.instance() is None:
        return "Segoe UI"
    fams = set(QFontDatabase.families())
    for name in ("Segoe UI Variable", "Inter", "Segoe UI"):
        if name in fams:
            return name
    return "Segoe UI"


def _mono_font_family() -> str:
    if QApplication.instance() is None:
        return "Consolas"
    fams = set(QFontDatabase.families())
    for name in ("Cascadia Mono", "JetBrains Mono", "Consolas", "Courier New"):
        if name in fams:
            return name
    return "Consolas"


def _qimage_digest(img: QImage) -> str:
    if img.isNull():
        return ""
    scaled = img.scaled(64, 64, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation)
    gray = scaled.convertToFormat(QImage.Format.Format_Grayscale8)
    ptr = gray.constBits()
    data = bytes(ptr[: gray.sizeInBytes()]) if hasattr(gray, "sizeInBytes") else bytes(ptr)
    return hashlib.md5(data).hexdigest()


def _qimage_to_png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return data


def _qimage_to_upload_bytes(img: QImage) -> tuple[bytes, str, str]:
    """Scale oversized screenshots to max 1400px and encode compact JPEG for fast upload."""
    send_img = img
    if max(img.width(), img.height()) > 1400:
        send_img = img.scaled(
            1400,
            1400,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    ok = send_img.save(buf, "JPEG", 85)
    data = bytes(buf.data())
    buf.close()
    if ok and data:
        return data, "image/jpeg", ".jpg"
    return _qimage_to_png_bytes(send_img), "image/png", ".png"


def _make_tray_icon(dot_color: str = "#00a884") -> QIcon:
    pix = QPixmap(32, 32)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(QColor("#111b21"))
    p.setPen(QPen(QColor(dot_color), 2.5))
    p.drawRoundedRect(3, 3, 26, 26, 8, 8)
    p.setPen(QColor("#f3f3f3"))
    f = QFont(_ui_font_family(), 9, QFont.Weight.Bold)
    p.setFont(f)
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "IQ")
    p.end()
    return QIcon(pix)


class _AnalyzeWorker(QThread):
    """Runs HTTP upload/text analysis off the Qt UI thread."""

    completed = Signal(dict, str)  # (payload, mode: 'analysis' | 'batch_chat')
    failed = Signal(str)

    def __init__(
        self,
        *,
        mode: str,
        api_base: str | None = None,
        text: str = "",
        file_bytes: bytes = b"",
        filename: str = "whatsapp_snip.png",
        mime_type: str = "image/png",
        run_factcheck: bool = True,
    ) -> None:
        super().__init__()
        self._mode = mode
        self._api_base = (api_base or get_api_base()).rstrip("/")
        self._text = text
        self._file_bytes = file_bytes
        self._filename = filename
        self._mime_type = mime_type
        self._run_factcheck = run_factcheck

    def run(self) -> None:
        timeout_s = 55.0 if is_remote_url(self._api_base) else 32.0
        try:
            with httpx.Client(timeout=timeout_s, follow_redirects=True) as client:
                if self._mode == "text":
                    resp = client.post(
                        f"{self._api_base}/api/v1/analyze/text",
                        json={
                            "text": self._text,
                            "run_factcheck": self._run_factcheck,
                            "forwarded_many_times": False,
                        },
                    )
                    resp.raise_for_status()
                    self.completed.emit(resp.json(), "analysis")
                elif self._mode == "batch_chat":
                    files = {"file": (self._filename, self._file_bytes, self._mime_type)}
                    data = {"anonymize_senders": "true", "max_messages": "200"}
                    resp = client.post(f"{self._api_base}/api/v1/analyze/batch-chat", files=files, data=data)
                    resp.raise_for_status()
                    self.completed.emit(resp.json(), "batch_chat")
                else:
                    files = {"file": (self._filename, self._file_bytes, self._mime_type)}
                    data = {
                        "run_factcheck": str(self._run_factcheck).lower(),
                        "anonymize_senders": "true",
                    }
                    resp = client.post(f"{self._api_base}/api/v1/analyze/upload", files=files, data=data)
                    resp.raise_for_status()
                    self.completed.emit(resp.json(), "analysis")
        except httpx.TimeoutException:
            self.failed.emit("The check timed out. Please try again.")
        except Exception as exc:
            self.failed.emit(str(exc))


class _HotkeyBridge(QObject):
    toggle_drawer = Signal()
    snap_screen = Signal()
    paste_clip = Signal()


class _WorkingBar(QFrame):
    """Animated 3-dot working indicator modeled on Sidekick."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(26)
        self.setStyleSheet("background: transparent; border: none;")
        self._phase = 0

        row = QHBoxLayout(self)
        row.setContentsMargins(6, 0, 6, 0)
        row.setSpacing(5)

        self._dots: list[QLabel] = []
        for _ in range(3):
            dot = QLabel("●")
            dot.setStyleSheet("color: #303135; font-size: 8px; background: transparent;")
            self._dots.append(dot)
            row.addWidget(dot)

        self._label = QLabel("WhatsApp IQ is analyzing…")
        self._label.setStyleSheet(
            f"font-family: '{_ui_font_family()}'; color: #5eead4; font-size: 11px; font-weight: 600; "
            "background: transparent; padding-left: 3px;"
        )
        row.addWidget(self._label)
        row.addStretch()

        self._timer = QTimer(self)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self._tick)
        self.setVisible(False)

    def start(self, text: str = "Analyzing on priority…") -> None:
        self._label.setText(text)
        self._phase = 0
        self._paint()
        self.setVisible(True)
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self.setVisible(False)

    def _tick(self) -> None:
        self._phase = (self._phase + 1) % 3
        self._paint()

    def _paint(self) -> None:
        colors = ("#00a884", "#0f766e", "#334155")
        for idx, dot in enumerate(self._dots):
            dist = (idx - self._phase) % 3
            dot.setStyleSheet(f"color: {colors[dist]}; font-size: 8px; background: transparent;")


class RegionSnipOverlay(QWidget):
    """Instant built-in fullscreen drag-to-snip overlay (zero Windows Snipping Tool delay)."""

    snipped = Signal(QImage)
    cancelled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._bg_pixmap = QPixmap()
        self._origin: QPoint | None = None
        self._current: QPoint | None = None

    def begin_snip(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            self.cancelled.emit()
            return
        geo = screen.geometry()
        self._bg_pixmap = screen.grabWindow(0)
        self._origin = None
        self._current = None
        self.setGeometry(geo)
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.update()

    def _selection_rect(self) -> QRect:
        if self._origin is None or self._current is None:
            return QRect()
        return QRect(self._origin, self._current).normalized()

    def paintEvent(self, _event: Any) -> None:
        p = QPainter(self)
        p.drawPixmap(0, 0, self._bg_pixmap)
        p.fillRect(self.rect(), QColor(0, 0, 0, 115))

        sel = self._selection_rect()
        if not sel.isEmpty():
            # Reveal crisp original pixels inside selection box
            dpr = self._bg_pixmap.devicePixelRatio()
            src = QRect(
                int(sel.x() * dpr),
                int(sel.y() * dpr),
                int(sel.width() * dpr),
                int(sel.height() * dpr),
            )
            p.drawPixmap(sel, self._bg_pixmap, src)
            p.setPen(QPen(QColor("#00a884"), 2))
            p.drawRect(sel)

            tag = f" {sel.width()} × {sel.height()} px "
            p.setFont(QFont(_mono_font_family(), 9, QFont.Weight.Bold))
            tag_rect = QRect(sel.x(), max(8, sel.y() - 24), 130, 20)
            p.fillRect(tag_rect, QColor("#00a884"))
            p.setPen(QColor("#ffffff"))
            p.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, tag)

        # Top instruction pill
        hint_rect = QRect((self.width() - 420) // 2, 22, 420, 34)
        p.setBrush(QColor(17, 27, 33, 235))
        p.setPen(QPen(QColor("#00a884"), 1.5))
        p.drawRoundedRect(hint_rect, 17, 17)
        p.setPen(QColor("#f0f4f7"))
        p.setFont(QFont(_ui_font_family(), 10, QFont.Weight.Bold))
        p.drawText(
            hint_rect,
            Qt.AlignmentFlag.AlignCenter,
            "Drag over any WhatsApp message to verify  ·  Esc to cancel",
        )
        p.end()

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._current = self._origin
            self.update()
        elif event.button() == Qt.MouseButton.RightButton:
            self.hide()
            self.cancelled.emit()

    def mouseMoveEvent(self, event: Any) -> None:
        if self._origin is not None:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._origin is not None:
            self._current = event.position().toPoint()
            sel = self._selection_rect()
            self.hide()
            if sel.width() >= 20 and sel.height() >= 20:
                dpr = self._bg_pixmap.devicePixelRatio()
                crop_rect = QRect(
                    int(sel.x() * dpr),
                    int(sel.y() * dpr),
                    int(sel.width() * dpr),
                    int(sel.height() * dpr),
                )
                cropped = self._bg_pixmap.copy(crop_rect).toImage()
                self.snipped.emit(cropped)
            else:
                self.cancelled.emit()
            self._origin = None
            self._current = None

    def keyPressEvent(self, event: Any) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()


class FloatingPill(QWidget):
    """Sidekick-style draggable always-visible OS floating pill."""

    toggle_drawer_requested = Signal()
    snap_requested = Signal()
    paste_requested = Signal()
    moved = Signal(QPoint)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("WhatsApp IQ Pill")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._drag_offset: QPoint | None = None

        ui_font = _ui_font_family()
        container = QFrame(self)
        container.setObjectName("PillFrame")
        container.setStyleSheet(
            """
            #PillFrame {
                background-color: #0a0a0b;
                border: 1px solid #27272a;
                border-radius: 20px;
            }
            """
        )

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(container)
        self._container = container

        row = QHBoxLayout(container)
        row.setContentsMargins(10, 5, 7, 5)
        row.setSpacing(5)

        self._dot = QLabel("●")
        self._dot.setStyleSheet("color: #10b981; font-size: 9px; background: transparent;")
        self._dot.setToolTip("WhatsApp IQ Ready (Drag to move)")
        row.addWidget(self._dot)

        self._snap_btn = QPushButton("Snap")
        self._snap_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._snap_btn.setToolTip("Capture screen region (Ctrl+Shift+S)")
        self._snap_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #18181b; color: #e4e4e7; "
            "border: 1px solid #27272a; border-radius: 13px; padding: 5px 10px; "
            "font-size: 11px; font-weight: 600; }}"
            "QPushButton:hover { background: #27272a; color: #ffffff; }"
        )
        self._snap_btn.clicked.connect(self.snap_requested.emit)
        row.addWidget(self._snap_btn)

        self._paste_btn = QPushButton("Paste")
        self._paste_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._paste_btn.setToolTip("Check clipboard text or screenshot (Ctrl+Shift+V)")
        self._paste_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #18181b; color: #e4e4e7; "
            "border: 1px solid #27272a; border-radius: 13px; padding: 5px 10px; "
            "font-size: 11px; font-weight: 600; }}"
            "QPushButton:hover { background: #27272a; color: #ffffff; }"
        )
        self._paste_btn.clicked.connect(self.paste_requested.emit)
        row.addWidget(self._paste_btn)

        self._open_btn = QPushButton("WhatsApp IQ")
        self._open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._open_btn.setToolTip("Toggle WhatsApp IQ sidebar (Ctrl+Shift+Space)")
        self._open_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #f4f4f5; color: #09090b; "
            "border: 1px solid #ffffff; border-radius: 13px; padding: 5px 12px; "
            "font-size: 11px; font-weight: 700; }}"
            "QPushButton:hover { background: #ffffff; color: #000000; }"
        )
        self._open_btn.clicked.connect(self.toggle_drawer_requested.emit)
        row.addWidget(self._open_btn)

        self._container.adjustSize()
        self.setFixedSize(self._container.sizeHint())

    def set_status_color(self, color_hex: str, tooltip: str = "") -> None:
        self._dot.setStyleSheet(f"color: {color_hex}; font-size: 11px; background: transparent;")
        if tooltip:
            self._dot.setToolTip(tooltip)

    def position_default(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = max(geo.x() + 12, geo.x() + geo.width() - self.width() - 18)
        y = max(geo.y() + 12, geo.y() + 88)
        self.move(x, y)

    def _clamp_to_screen(self, pos: QPoint) -> QPoint:
        center = pos + QPoint(max(1, self.width() // 2), max(1, self.height() // 2))
        screen = QApplication.screenAt(center) or QApplication.primaryScreen()
        if screen is None:
            return pos
        geo = screen.availableGeometry()
        x = max(geo.x() + 4, min(pos.x(), geo.x() + geo.width() - self.width() - 4))
        y = max(geo.y() + 4, min(pos.y(), geo.y() + geo.height() - self.height() - 4))
        return QPoint(x, y)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: Any) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            clamped = self._clamp_to_screen(event.globalPosition().toPoint() - self._drag_offset)
            self.move(clamped)
            self.moved.emit(clamped)
            event.accept()

    def mouseReleaseEvent(self, event: Any) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class SidekickDrawer(QWidget):
    """Expandable right-edge rounded dark-graphite WhatsApp IQ inspector drawer."""

    snap_requested = Signal()
    paste_requested = Signal()
    file_upload_requested = Signal(str)
    text_submit_requested = Signal(str)
    collapse_requested = Signal()
    reset_requested = Signal()
    copy_text_requested = Signal(str, str)  # (text, label)

    def __init__(self, width_px: int = 430, height_px: int = 690, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("WhatsApp IQ Sidebar")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAcceptDrops(True)
        self.resize(width_px, height_px)
        self.setMinimumSize(380, 520)

        self._drag_offset: QPoint | None = None
        self._live_fc_enabled = True
        self._last_request_id: str | None = None
        self._last_proof_url: str | None = None
        self._last_reply_hinglish: str = ""
        self._last_reply_english: str = ""
        self._fade_anim: QPropertyAnimation | None = None

        ui_font = _ui_font_family()
        mono_font = _mono_font_family()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        frame = QFrame(self)
        frame.setObjectName("DrawerFrame")
        frame.setStyleSheet(
            f"""
            #DrawerFrame {{
                background-color: #101112;
                border: 1.5px solid #2f3338;
                border-radius: 16px;
            }}
            QLabel {{
                font-family: '{ui_font}';
                color: #f3f3f3;
                background: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 6px;
                margin: 2px;
            }}
            QScrollBar::handle:vertical {{
                background: #2f3338;
                border-radius: 3px;
                min-height: 24px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            """
        )
        outer.addWidget(frame)

        main_col = QVBoxLayout(frame)
        main_col.setContentsMargins(14, 12, 14, 12)
        main_col.setSpacing(10)

        # ---- Header ----
        header = QHBoxLayout()
        header.setSpacing(8)

        badge = QLabel("IQ")
        badge.setFixedSize(26, 26)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            f"font-family: '{ui_font}'; background: #f4f4f5; color: #09090b; "
            "font-size: 10.5px; font-weight: 800; border-radius: 7px;"
        )
        header.addWidget(badge)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title_lbl = QLabel("WhatsApp IQ")
        title_lbl.setStyleSheet(f"font-family: '{ui_font}'; font-size: 13.5px; font-weight: 700; color: #f4f4f5;")
        sub_lbl = QLabel("Misinformation check")
        sub_lbl.setStyleSheet(f"font-family: '{ui_font}'; font-size: 10px; color: #8a8a93;")
        title_col.addWidget(title_lbl)
        title_col.addWidget(sub_lbl)
        header.addLayout(title_col, 1)

        self._fc_toggle = QPushButton("Web ON")
        self._fc_toggle.setCheckable(True)
        self._fc_toggle.setChecked(True)
        self._fc_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fc_toggle.setToolTip("Toggle live Indian fact-check + Gemini Forensics")
        self._fc_toggle.clicked.connect(self._on_fc_toggle)
        self._refresh_fc_toggle()
        header.addWidget(self._fc_toggle)

        full_btn = QPushButton("Dashboard ↗")
        full_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        full_btn.setToolTip("Open full interactive WhatsApp IQ Dashboard in browser")
        full_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #1e2024; color: #cbd5e1; "
            "border: 1px solid #303135; border-radius: 9px; padding: 4px 8px; font-size: 10.5px; font-weight: 700; }}"
            "QPushButton:hover { background: #292c32; color: #ffffff; }"
        )
        full_btn.clicked.connect(self._open_full_app)
        header.addWidget(full_btn)

        self._reset_btn = QPushButton("↻")
        self._reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reset_btn.setFixedSize(28, 28)
        self._reset_btn.setToolTip("Reset sidebar & clear last screenshot / result")
        self._reset_btn.setStyleSheet(
            "QPushButton { background: #1e2024; color: #cbd5e1; border: 1px solid #303135; "
            "border-radius: 8px; font-size: 13px; font-weight: 700; }"
            "QPushButton:hover { background: #2e3239; color: #ffffff; border-color: #4b5563; }"
        )
        self._reset_btn.clicked.connect(self.reset_requested.emit)
        header.addWidget(self._reset_btn)

        collapse_btn = QPushButton("×")
        collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        collapse_btn.setFixedSize(28, 28)
        collapse_btn.setToolTip("Hide sidebar (Esc)")
        collapse_btn.setStyleSheet(
            "QPushButton { background: #18181b; color: #a1a1aa; border: 1px solid #27272a; "
            "border-radius: 8px; font-size: 14px; font-weight: 600; }"
            "QPushButton:hover { background: #27272a; color: #ffffff; }"
        )
        collapse_btn.clicked.connect(self.collapse_requested.emit)
        header.addWidget(collapse_btn)

        main_col.addLayout(header)

        # ---- 3-Button Action Strip (Snap / Paste / Upload) ----
        action_row = QHBoxLayout()
        action_row.setSpacing(6)

        self._snap_btn = QPushButton("Snap Screen")
        self._snap_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._snap_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #f4f4f5; color: #09090b; "
            "border: 1px solid #ffffff; border-radius: 9px; padding: 7px 6px; font-size: 11px; font-weight: 700; }}"
            "QPushButton:hover { background: #ffffff; color: #000000; }"
            "QPushButton:disabled { opacity: 0.5; }"
        )
        self._snap_btn.clicked.connect(self.snap_requested.emit)
        action_row.addWidget(self._snap_btn, 1)

        self._paste_btn = QPushButton("Paste")
        self._paste_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._paste_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #18181b; color: #f4f4f5; "
            "border: 1px solid #27272a; border-radius: 9px; padding: 7px 6px; font-size: 11px; font-weight: 600; }}"
            "QPushButton:hover { background: #27272a; color: #ffffff; }"
        )
        self._paste_btn.clicked.connect(self.paste_requested.emit)
        action_row.addWidget(self._paste_btn, 1)

        self._upload_btn = QPushButton("Upload File")
        self._upload_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._upload_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #18181b; color: #f4f4f5; "
            "border: 1px solid #27272a; border-radius: 9px; padding: 7px 6px; font-size: 11px; font-weight: 600; }}"
            "QPushButton:hover { background: #27272a; color: #ffffff; }"
        )
        self._upload_btn.clicked.connect(self._pick_file)
        action_row.addWidget(self._upload_btn, 1)

        main_col.addLayout(action_row)

        # ---- Animated working bar + Status line ----
        self.working_bar = _WorkingBar(self)
        main_col.addWidget(self.working_bar)

        self.status_lbl = QLabel("Ready for a screenshot, pasted text, or file.")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet(
            f"font-family: '{ui_font}'; font-size: 10.5px; color: #94a3b8; padding: 0 2px;"
        )
        main_col.addWidget(self.status_lbl)

        # ---- Scrollable Rich Verdict Workspace ----
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content_w = QWidget()
        content_w.setStyleSheet("background: transparent;")
        self._content_col = QVBoxLayout(content_w)
        self._content_col.setContentsMargins(0, 0, 2, 0)
        self._content_col.setSpacing(9)

        # Thumbnail preview card
        self._preview_lbl = QLabel()
        self._preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_lbl.setStyleSheet(
            "background: #0b141a; border: 1px solid #2a3942; border-radius: 10px; padding: 4px;"
        )
        self._preview_lbl.setVisible(False)
        self._content_col.addWidget(self._preview_lbl)

        # Hero Verdict Card
        self._verdict_card = QFrame()
        self._verdict_card.setStyleSheet(
            "background: #17181c; border: 1px solid #303135; border-radius: 12px;"
        )
        vc_layout = QVBoxLayout(self._verdict_card)
        vc_layout.setContentsMargins(12, 10, 12, 10)
        vc_layout.setSpacing(8)

        self.tier_banner = QLabel("READY FOR SCREENSHOT OR FORWARD")
        self.tier_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tier_banner.setStyleSheet(
            f"font-family: '{ui_font}'; background: #1f2937; color: #cbd5e1; "
            "border-radius: 8px; padding: 6px 8px; font-size: 11px; font-weight: 800;"
        )
        vc_layout.addWidget(self.tier_banner)

        score_row = QHBoxLayout()
        self.score_lbl = QLabel("-- / 100")
        self.score_lbl.setStyleSheet(
            f"font-family: '{mono_font}'; font-size: 22px; font-weight: 800; color: #f8fafc;"
        )
        score_row.addWidget(self.score_lbl)
        score_row.addStretch()
        self.latency_lbl = QLabel("Standby")
        self.latency_lbl.setStyleSheet(f"font-family: '{mono_font}'; font-size: 10px; color: #64748b;")
        score_row.addWidget(self.latency_lbl)
        vc_layout.addLayout(score_row)

        # 4-Engine mini-scores row
        eng_row = QHBoxLayout()
        eng_row.setSpacing(6)
        self._eng_labels: dict[str, QLabel] = {}
        for key, label, color in (
            ("fe", "Writing", "#e4e4e7"),
            ("nlp", "Language", "#e4e4e7"),
            ("gemini", "Gemini", "#93c5fd"),
            ("fusion", "Overall", "#ffffff"),
        ):
            box = QFrame()
            box.setStyleSheet("background: #0e0e11; border: 1px solid #232329; border-radius: 8px;")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(6, 5, 6, 5)
            bl.setSpacing(1)
            tl = QLabel(label)
            tl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tl.setStyleSheet(f"font-family: '{ui_font}'; font-size: 9px; color: #8a8a93; font-weight: 600;")
            vl = QLabel("—")
            vl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vl.setStyleSheet(f"font-family: '{mono_font}'; font-size: 13px; color: {color}; font-weight: 700;")
            bl.addWidget(tl)
            bl.addWidget(vl)
            eng_row.addWidget(box, 1)
            self._eng_labels[key] = vl
        vc_layout.addLayout(eng_row)
        self._content_col.addWidget(self._verdict_card)

        # Plain-English Summary Card
        self._gemini_card = QFrame()
        self._gemini_card.setStyleSheet(
            "background: #121216; border: 1px solid #27272a; border-radius: 12px;"
        )
        gl = QVBoxLayout(self._gemini_card)
        gl.setContentsMargins(12, 10, 12, 10)
        gl.setSpacing(6)

        g_hdr = QHBoxLayout()
        g_title = QLabel("Summary")
        g_title.setStyleSheet(f"font-family: '{ui_font}'; font-size: 11px; font-weight: 700; color: #e4e4e7;")
        g_hdr.addWidget(g_title)
        g_hdr.addStretch()
        self.gemini_model_chip = QLabel("Ready")
        self.gemini_model_chip.setStyleSheet(
            f"font-family: '{mono_font}'; background: #1e1e24; color: #a1a1aa; "
            "border-radius: 6px; padding: 2px 6px; font-size: 9px; font-weight: 600;"
        )
        g_hdr.addWidget(self.gemini_model_chip)
        gl.addLayout(g_hdr)

        self.headline_lbl = QLabel("Ready. Take a screenshot, paste text, or upload a file.")
        self.headline_lbl.setWordWrap(True)
        self.headline_lbl.setStyleSheet(
            f"font-family: '{ui_font}'; font-size: 12px; font-weight: 700; color: #f8fafc;"
        )
        gl.addWidget(self.headline_lbl)

        self.summary_lbl = QLabel("")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setStyleSheet(f"font-family: '{ui_font}'; font-size: 11px; color: #cbd5e1;")
        self.summary_lbl.setVisible(False)
        gl.addWidget(self.summary_lbl)

        self.translation_lbl = QLabel("")
        self.translation_lbl.setWordWrap(True)
        self.translation_lbl.setStyleSheet(
            f"font-family: '{ui_font}'; background: #0f2422; border: 1px solid #0f766e; "
            "border-radius: 8px; padding: 6px 8px; font-size: 10.5px; color: #99f6e4;"
        )
        self.translation_lbl.setVisible(False)
        gl.addWidget(self.translation_lbl)

        self.tactics_lbl = QLabel("")
        self.tactics_lbl.setWordWrap(True)
        self.tactics_lbl.setStyleSheet(f"font-family: '{ui_font}'; font-size: 10.5px; color: #fde68a;")
        self.tactics_lbl.setVisible(False)
        gl.addWidget(self.tactics_lbl)

        self._content_col.addWidget(self._gemini_card)

        # Polite Family-Group Reply Card (shown on flagged forwards)
        self._reply_card = QFrame()
        self._reply_card.setStyleSheet(
            "background: #0c1f1a; border: 1px solid #059669; border-radius: 12px;"
        )
        rl = QVBoxLayout(self._reply_card)
        rl.setContentsMargins(11, 9, 11, 9)
        rl.setSpacing(6)
        rt = QLabel("Polite Family-Group Reply (Paste Back into WhatsApp)")
        rt.setStyleSheet(f"font-family: '{ui_font}'; font-size: 10.5px; font-weight: 800; color: #6ee7b7;")
        rl.addWidget(rt)
        self.reply_body_lbl = QLabel("")
        self.reply_body_lbl.setWordWrap(True)
        self.reply_body_lbl.setStyleSheet(f"font-family: '{ui_font}'; font-size: 11px; color: #e2e8f0;")
        rl.addWidget(self.reply_body_lbl)

        rbtns = QHBoxLayout()
        rbtns.setSpacing(6)
        self.copy_hi_btn = QPushButton("Copy Hinglish")
        self.copy_hi_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_hi_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #059669; color: #ffffff; "
            "border-radius: 8px; padding: 5px 8px; font-size: 10.5px; font-weight: 700; }}"
            "QPushButton:hover { background: #10b981; }"
        )
        self.copy_hi_btn.clicked.connect(
            lambda: self.copy_text_requested.emit(self._last_reply_hinglish, "Hinglish reply")
        )
        self.copy_en_btn = QPushButton("Copy English")
        self.copy_en_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_en_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #1e293b; color: #cbd5e1; "
            "border: 1px solid #334155; border-radius: 8px; padding: 5px 8px; font-size: 10.5px; font-weight: 700; }}"
            "QPushButton:hover { background: #334155; color: #ffffff; }"
        )
        self.copy_en_btn.clicked.connect(
            lambda: self.copy_text_requested.emit(self._last_reply_english, "English reply")
        )
        rbtns.addWidget(self.copy_hi_btn, 1)
        rbtns.addWidget(self.copy_en_btn, 1)
        rl.addLayout(rbtns)
        self._reply_card.setVisible(False)
        self._content_col.addWidget(self._reply_card)

        # Live Fact-Check Evidence Card
        self._fc_card = QFrame()
        self._fc_card.setStyleSheet(
            "background: #14171c; border: 1px solid #2b313a; border-radius: 12px;"
        )
        fl = QVBoxLayout(self._fc_card)
        fl.setContentsMargins(11, 9, 11, 9)
        fl.setSpacing(5)
        self.fc_header_lbl = QLabel("Live Indian & Global Fact-Checks")
        self.fc_header_lbl.setStyleSheet(f"font-family: '{ui_font}'; font-size: 10.5px; font-weight: 800; color: #93c5fd;")
        fl.addWidget(self.fc_header_lbl)
        self.fc_body_lbl = QLabel("")
        self.fc_body_lbl.setWordWrap(True)
        self.fc_body_lbl.setStyleSheet(f"font-family: '{ui_font}'; font-size: 10.5px; color: #cbd5e1;")
        fl.addWidget(self.fc_body_lbl)

        self.proof_btn = QPushButton("Open Fact-Check Proof ↗")
        self.proof_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.proof_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #1e3a8a; color: #dbeafe; "
            "border-radius: 8px; padding: 6px 10px; font-size: 10.5px; font-weight: 700; }}"
            "QPushButton:hover { background: #1d4ed8; }"
        )
        self.proof_btn.clicked.connect(self._open_proof)
        self.proof_btn.setVisible(False)
        fl.addWidget(self.proof_btn)
        self._fc_card.setVisible(False)
        self._content_col.addWidget(self._fc_card)

        self._content_col.addStretch()
        scroll.setWidget(content_w)
        main_col.addWidget(scroll, 1)

        # ---- Bottom Quick Text / URL Composer ----
        comp_row = QHBoxLayout()
        comp_row.setSpacing(6)
        self.composer = QLineEdit()
        self.composer.setPlaceholderText("Paste WhatsApp text or suspicious URL… (Enter)")
        self.composer.setStyleSheet(
            f"QLineEdit {{ font-family: '{ui_font}'; background: #17181c; color: #f8fafc; "
            "border: 1px solid #303135; border-radius: 10px; padding: 8px 10px; font-size: 11.5px; }}"
            "QLineEdit:focus { border-color: #00a884; }"
        )
        self.composer.returnPressed.connect(self._submit_composer)
        comp_row.addWidget(self.composer, 1)

        self._send_btn = QPushButton("Verify")
        self._send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_btn.setStyleSheet(
            f"QPushButton {{ font-family: '{ui_font}'; background: #00a884; color: #ffffff; "
            "border-radius: 10px; padding: 8px 14px; font-size: 11.5px; font-weight: 800; }}"
            "QPushButton:hover { background: #06cf9c; color: #052e23; }"
        )
        self._send_btn.clicked.connect(self._submit_composer)
        comp_row.addWidget(self._send_btn)
        main_col.addLayout(comp_row)

        # Keyboard shortcuts inside expanded drawer
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self.collapse_requested.emit)
        QShortcut(QKeySequence.StandardKey.Paste, self, activated=self._on_shortcut_paste)

    @property
    def live_factcheck_enabled(self) -> bool:
        return self._live_fc_enabled

    def _on_fc_toggle(self, checked: bool) -> None:
        self._live_fc_enabled = checked
        self._refresh_fc_toggle()

    def _refresh_fc_toggle(self) -> None:
        ui_font = _ui_font_family()
        if self._live_fc_enabled:
            self._fc_toggle.setText("Web ON")
            self._fc_toggle.setStyleSheet(
                f"QPushButton {{ font-family: '{ui_font}'; background: #064e3b; color: #6ee7b7; "
                "border: 1px solid #10b981; border-radius: 9px; padding: 4px 8px; font-size: 10.5px; font-weight: 700; }}"
            )
        else:
            self._fc_toggle.setText("Offline")
            self._fc_toggle.setStyleSheet(
                f"QPushButton {{ font-family: '{ui_font}'; background: #1e2024; color: #94a3b8; "
                "border: 1px solid #303135; border-radius: 9px; padding: 4px 8px; font-size: 10.5px; font-weight: 700; }}"
            )

    def _on_shortcut_paste(self) -> None:
        cb = QApplication.clipboard()
        # Priority: screenshot images ALWAYS trigger upload immediately even if composer is focused!
        if cb.mimeData() and cb.mimeData().hasImage():
            self.paste_requested.emit()
        elif not self.composer.hasFocus():
            self.paste_requested.emit()
        else:
            self.composer.paste()

    def _submit_composer(self) -> None:
        txt = self.composer.text().strip()
        if txt:
            self.composer.clear()
            self.text_submit_requested.emit(txt)

    def _pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Upload WhatsApp Forward, Screenshot, Audio, Video, PDF, or Chat Export",
            "",
            UPLOAD_FILTER,
        )
        if path:
            self.file_upload_requested.emit(path)

    def _open_full_app(self) -> None:
        base = get_dashboard_url().rstrip("/")
        url = f"{base}/?inspect={self._last_request_id}" if self._last_request_id else base
        QDesktopServices.openUrl(QUrl(url))

    def _open_proof(self) -> None:
        if self._last_proof_url:
            QDesktopServices.openUrl(QUrl(self._last_proof_url))

    def position_right_edge(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = max(geo.x() + 10, geo.x() + geo.width() - self.width() - 14)
        y = max(geo.y() + 14, geo.y() + (geo.height() - self.height()) // 2)
        self.move(x, y)

    def show_smooth(self) -> None:
        if not self.isVisible():
            self.position_right_edge()
            if os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
                self.setWindowOpacity(0.0)
                self.show()
                self.raise_()
                self.activateWindow()
                anim = QPropertyAnimation(self, b"windowOpacity", self)
                anim.setDuration(160)
                anim.setStartValue(0.0)
                anim.setEndValue(1.0)
                anim.setEasingCurve(QEasingCurve.Type.OutCubic)
                anim.start()
                self._fade_anim = anim
            else:
                self.show()
        else:
            self.raise_()
            self.activateWindow()

    def set_busy(self, busy: bool, status_text: str = "") -> None:
        self._snap_btn.setEnabled(not busy)
        self._paste_btn.setEnabled(not busy)
        self._upload_btn.setEnabled(not busy)
        self._send_btn.setEnabled(not busy)
        if busy:
            self.working_bar.start(status_text or "Analyzing on priority…")
            if status_text:
                self.status_lbl.setText(status_text)
        else:
            self.working_bar.stop()

    def set_preview_image(self, img: QImage | None) -> None:
        if img is None or img.isNull():
            self._preview_lbl.setVisible(False)
            self._preview_lbl.clear()
            return
        pix = QPixmap.fromImage(img).scaled(
            QSize(376, 130),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._preview_lbl.setPixmap(pix)
        self._preview_lbl.setVisible(True)

    def reset_state(self) -> None:
        """Clear the last screenshot and verdict so the sidebar starts completely fresh."""
        ui_font = _ui_font_family()
        mono_font = _mono_font_family()
        self.set_busy(False)
        self.set_preview_image(None)
        self._last_request_id = None
        self._last_proof_url = None
        self._last_reply_hinglish = ""
        self._last_reply_english = ""

        self.tier_banner.setText("READY FOR SCREENSHOT OR FORWARD")
        self.tier_banner.setStyleSheet(
            f"font-family: '{ui_font}'; background: #1f2937; color: #cbd5e1; "
            "border-radius: 8px; padding: 6px 8px; font-size: 11px; font-weight: 800;"
        )
        self.score_lbl.setText("-- / 100")
        self.score_lbl.setStyleSheet(
            f"font-family: '{mono_font}'; font-size: 22px; font-weight: 800; color: #f8fafc;"
        )
        self.latency_lbl.setText("Standby")
        for lbl in self._eng_labels.values():
            lbl.setText("—")

        self.gemini_model_chip.setText("Ready")
        self.headline_lbl.setText("Ready. Take a screenshot, paste text, or upload a file.")
        self.summary_lbl.clear()
        self.summary_lbl.setVisible(False)
        self.translation_lbl.clear()
        self.translation_lbl.setVisible(False)
        self.tactics_lbl.clear()
        self.tactics_lbl.setVisible(False)
        self._reply_card.setVisible(False)
        self._fc_card.setVisible(False)
        self.proof_btn.setVisible(False)
        self.composer.clear()
        self.status_lbl.setText("Sidebar cleared — ready for your next screenshot, paste, or file.")

    def render_analysis(self, data: dict[str, Any]) -> str:
        """Render a full AnalysisResponse dict into the Sidekick drawer and return its dot color."""
        self.set_busy(False)
        self._last_request_id = data.get("request_id")

        fusion = data.get("fusion") or {}
        fe = data.get("fe") or {}
        nlp = data.get("nlp") or {}
        gem = data.get("gemini_forensics") or {}
        fc = data.get("factcheck") or {}
        inp = data.get("input_summary") or {}

        tier = str(fusion.get("risk_tier", "LOW_RISK"))
        tm = TIER_META.get(tier, TIER_META["LOW_RISK"])
        score = float(fusion.get("final_score_0_100", 0.0))

        self.tier_banner.setText(tm["label"])
        self.tier_banner.setStyleSheet(
            f"font-family: '{_ui_font_family()}'; background: {tm['bg']}; color: {tm['fg']}; "
            f"border: 1px solid {tm['border']}; border-radius: 8px; padding: 6px 8px; "
            "font-size: 11px; font-weight: 800;"
        )
        self.score_lbl.setText(f"{round(score)} / 100")
        self.score_lbl.setStyleSheet(
            f"font-family: '{_mono_font_family()}'; font-size: 22px; font-weight: 800; color: {tm['fg']};"
        )
        lat_s = float(data.get("latency_ms", 0.0)) / 1000.0
        self.latency_lbl.setText(f"{inp.get('format_type', 'TEXT')} · {lat_s:.1f}s")

        self._eng_labels["fe"].setText(f"{float(fe.get('score_0_100', 0.0)):.0f}")
        self._eng_labels["nlp"].setText(f"{float(nlp.get('score_0_100', 0.0)):.0f}" if nlp.get("available", True) else "—")
        self._eng_labels["gemini"].setText(
            f"{float(gem.get('risk_score_0_100', 0.0)):.0f}" if gem.get("available") else "—"
        )
        self._eng_labels["fusion"].setText(f"{score:.0f}")

        # Gemini Deep Forensics card
        if gem.get("available"):
            self.gemini_model_chip.setText(str(gem.get("model_used") or "gemini"))
            self.headline_lbl.setText(str(gem.get("verdict_headline") or fusion.get("explanation", "")))
            summary_parts = [str(gem.get("forensic_summary") or "")]
            if gem.get("fe_nlp_agreement_note"):
                summary_parts.append(f"FE×NLP: {gem['fe_nlp_agreement_note']}")
            self.summary_lbl.setText("\n".join(p for p in summary_parts if p))
            self.summary_lbl.setVisible(True)
        else:
            self.gemini_model_chip.setText("Stage 1")
            self.headline_lbl.setText(str(fusion.get("explanation", "")))
            reasons = fusion.get("flag_reasons") or []
            self.summary_lbl.setText("\n".join(f"• {r}" for r in reasons[:4]))
            self.summary_lbl.setVisible(bool(reasons))

        trans = str(gem.get("hinglish_translation") or "").strip()
        if trans:
            self.translation_lbl.setText(f"Hinglish → EN: {trans}")
            self.translation_lbl.setVisible(True)
        else:
            self.translation_lbl.setVisible(False)

        tactics = gem.get("manipulation_tactics") or []
        if tactics:
            t_txt = "  ·  ".join(str(t.get("name", "")) for t in tactics[:4] if t.get("name"))
            self.tactics_lbl.setText(t_txt)
            self.tactics_lbl.setVisible(True)
        else:
            self.tactics_lbl.setVisible(False)

        # Polite Family Reply card
        self._last_reply_hinglish = str(gem.get("polite_reply_hinglish") or "").strip()
        self._last_reply_english = str(gem.get("polite_reply_english") or "").strip()
        if self._last_reply_hinglish or self._last_reply_english:
            self.reply_body_lbl.setText(self._last_reply_hinglish or self._last_reply_english)
            self.copy_hi_btn.setVisible(bool(self._last_reply_hinglish))
            self.copy_en_btn.setVisible(bool(self._last_reply_english))
            self._reply_card.setVisible(True)
        else:
            self._reply_card.setVisible(False)

        # Fact-Check Proofs card
        ev_list = fc.get("evidence") or []
        self._last_proof_url = None
        if ev_list:
            top = ev_list[0]
            self.fc_header_lbl.setText(
                f"Fact-Check: {fc.get('online_verdict', 'REVIEWED')} ({len(ev_list)} source{'s' if len(ev_list) != 1 else ''})"
            )
            lines = [f"{e.get('publisher', 'Source')} [{e.get('verdict', '')}]: {e.get('title', '')[:95]}" for e in ev_list[:3]]
            self.fc_body_lbl.setText("\n".join(lines))
            url = str(top.get("url") or "").strip()
            if url.startswith(("http://", "https://")):
                self._last_proof_url = url
                self.proof_btn.setVisible(True)
            else:
                self.proof_btn.setVisible(False)
            self._fc_card.setVisible(True)
        elif fc.get("summary"):
            self.fc_header_lbl.setText(f"Fact-Check Status: {fc.get('online_verdict', 'UNVERIFIED')}")
            self.fc_body_lbl.setText(str(fc["summary"])[:220])
            self.proof_btn.setVisible(False)
            self._fc_card.setVisible(True)
        else:
            self._fc_card.setVisible(False)

        self.status_lbl.setText(
            f"Verified ({inp.get('format_type', 'TEXT')}) in {lat_s:.1f}s · Ready for next screenshot or file."
        )
        return tm["dot"]

    def render_batch_chat(self, data: dict[str, Any]) -> str:
        self.set_busy(False)
        total = int(data.get("total_messages_parsed", 0))
        flagged = int(data.get("flagged_count", 0))
        high = int(data.get("high_risk_count", 0))
        caution = int(data.get("caution_count", 0))
        low = int(data.get("low_risk_count", 0))

        tm = TIER_META["HIGH_RISK" if high > 0 else ("CAUTION" if caution > 0 else "LOW_RISK")]
        self.tier_banner.setText(f"CHAT SCAN COMPLETE — {flagged} / {total} FLAGGED")
        self.tier_banner.setStyleSheet(
            f"font-family: '{_ui_font_family()}'; background: {tm['bg']}; color: {tm['fg']}; "
            f"border: 1px solid {tm['border']}; border-radius: 8px; padding: 6px 8px; "
            "font-size: 11px; font-weight: 800;"
        )
        self.score_lbl.setText(f"{flagged} Flagged")
        self.score_lbl.setStyleSheet(
            f"font-family: '{_mono_font_family()}'; font-size: 20px; font-weight: 800; color: {tm['fg']};"
        )
        self.latency_lbl.setText(f"{data.get('filename', 'chat.txt')}")
        self._eng_labels["fe"].setText(str(total))
        self._eng_labels["nlp"].setText(str(high))
        self._eng_labels["gemini"].setText(str(caution))
        self._eng_labels["fusion"].setText(str(low))
        gem_summary = str(data.get("gemini_chat_summary") or "").strip()
        gem_model = str(data.get("gemini_model_used") or "").strip()
        self.gemini_model_chip.setText(gem_model or "Batch Scan")
        self.headline_lbl.setText(f"Parsed {total} messages ({high} high risk, {caution} caution, {low} safe).")
        top_msgs = data.get("flagged_messages") or []
        parts: list[str] = []
        if gem_summary:
            parts.append(gem_summary)
        for m in top_msgs[:4]:
            parts.append(f"• [{m.get('sender')}] ({m.get('risk_score_0_100', 0):.0f}/100): {str(m.get('text', ''))[:95]}")
        self.summary_lbl.setText("\n".join(parts))
        self.summary_lbl.setVisible(bool(parts))
        self.translation_lbl.setVisible(False)
        self.tactics_lbl.setVisible(False)
        self._reply_card.setVisible(False)
        self._fc_card.setVisible(False)
        self.status_lbl.setText("Chat export scanned with anonymized senders.")
        return tm["dot"]

    def render_error(self, message: str) -> None:
        self.set_busy(False)
        is_timeout = "timed out" in message.lower() or "longer than expected" in message.lower()
        self.tier_banner.setText("CHECK TIMED OUT" if is_timeout else "CHECK FAILED")
        self.tier_banner.setStyleSheet(
            f"font-family: '{_ui_font_family()}'; background: {'#78350f' if is_timeout else '#7f1d1d'}; "
            f"color: {'#fde68a' if is_timeout else '#fecaca'}; "
            "border-radius: 8px; padding: 6px; font-size: 11px; font-weight: 800;"
        )
        active_api = get_api_base()
        self.headline_lbl.setText("Please try again" if is_timeout else f"Could not connect to {active_api}")
        detail = (
            message
            if is_timeout
            else f"{message}\n\nCheck your server URL in the system tray (Configure Server URL...) or make sure the backend is running."
        )
        self.summary_lbl.setText(detail)
        self.summary_lbl.setVisible(True)
        self.status_lbl.setText("Timed out — click Snap, Paste, or Reset to retry." if is_timeout else "Connection error — check Server URL in tray.")

    # Drag-and-drop ANY WhatsApp file directly onto the drawer
    def dragEnterEvent(self, event: Any) -> None:
        if event.mimeData().hasUrls() or event.mimeData().hasText() or event.mimeData().hasImage():
            event.acceptProposedAction()

    def dropEvent(self, event: Any) -> None:
        md = event.mimeData()
        if md.hasUrls():
            for url in md.urls():
                local = url.toLocalFile()
                if local and os.path.isfile(local):
                    self.file_upload_requested.emit(local)
                    return
        if md.hasImage():
            self.paste_requested.emit()
            return
        if md.hasText():
            txt = md.text().strip()
            if txt:
                self.text_submit_requested.emit(txt)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 56:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: Any) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: Any) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class ServerConfigDialog(QDialog):
    """Minimal obsidian dialog for pointing the Sidekick at a local or cloud backend."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("WhatsApp IQ Server Settings")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setFixedWidth(420)
        ui_font = _ui_font_family()
        mono_font = _mono_font_family()
        self.setStyleSheet(
            f"""
            QDialog {{ background-color: #101112; color: #f4f4f5; }}
            QLabel {{ font-family: '{ui_font}'; color: #d4d4d8; font-size: 11.5px; }}
            QLineEdit {{
                font-family: '{mono_font}'; background: #18181b; color: #f4f4f5;
                border: 1px solid #27272a; border-radius: 8px; padding: 7px 9px; font-size: 11px;
            }}
            QLineEdit:focus {{ border-color: #10b981; }}
            QPushButton {{
                font-family: '{ui_font}'; border-radius: 8px; padding: 6px 12px;
                font-size: 11.5px; font-weight: 600;
            }}
            """
        )

        cfg = load_sidekick_config()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        title = QLabel("Connect WhatsApp IQ Sidekick")
        title.setStyleSheet(f"font-family: '{ui_font}'; font-size: 14px; font-weight: 700; color: #ffffff;")
        layout.addWidget(title)

        hint = QLabel("Point to your deployed backend URL (for example Hugging Face Spaces) or leave as http://127.0.0.1:8000 for local use.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"font-family: '{ui_font}'; font-size: 11px; color: #a1a1aa;")
        layout.addWidget(hint)

        layout.addWidget(QLabel("Backend API URL"))
        self.api_edit = QLineEdit(cfg["api_url"])
        self.api_edit.setPlaceholderText("https://your-space.hf.space")
        layout.addWidget(self.api_edit)

        layout.addWidget(QLabel("Dashboard URL (optional, e.g. Vercel or Netlify)"))
        dash_val = "" if cfg["dashboard_url"] == cfg["api_url"] else cfg["dashboard_url"]
        self.dash_edit = QLineEdit(dash_val)
        self.dash_edit.setPlaceholderText("https://whatsapp-iq.vercel.app")
        layout.addWidget(self.dash_edit)

        btn_row = QHBoxLayout()
        reset_btn = QPushButton("Use Localhost")
        reset_btn.setStyleSheet("background: #18181b; color: #a1a1aa; border: 1px solid #27272a;")
        reset_btn.clicked.connect(self._reset_local)
        btn_row.addWidget(reset_btn)
        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("background: #18181b; color: #e4e4e7; border: 1px solid #27272a;")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("Save")
        save_btn.setStyleSheet("background: #f4f4f5; color: #09090b; border: 1px solid #ffffff;")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _reset_local(self) -> None:
        self.api_edit.setText(DEFAULT_LOCAL_API)
        self.dash_edit.clear()

    def _save(self) -> None:
        save_sidekick_config(self.api_edit.text(), self.dash_edit.text())
        self.accept()


class WhatsAppIQSidekickApp:
    """Controller binding FloatingPill, SidekickDrawer, RegionSnipOverlay, Clipboard, Tray & Hotkeys."""

    def __init__(self, app: QApplication) -> None:
        self._app = app
        self._workers: list[_AnalyzeWorker] = []
        self._generation = 0
        self._ignore_clipboard_until = 0.0
        self._last_img_digest = ""

        # Seed existing clipboard image hash so old snips don't auto-fire on launch
        cb = QApplication.clipboard()
        if cb.mimeData() and cb.mimeData().hasImage():
            img = cb.image()
            if not img.isNull():
                self._last_img_digest = _qimage_digest(img)

        self.pill = FloatingPill()
        self.drawer = SidekickDrawer()
        self.snipper = RegionSnipOverlay()

        # Wire UI actions
        self.pill.toggle_drawer_requested.connect(self.toggle_drawer)
        self.pill.snap_requested.connect(self.start_snip)
        self.pill.paste_requested.connect(self.paste_from_clipboard)
        self.drawer.collapse_requested.connect(self.collapse_drawer)
        self.drawer.reset_requested.connect(self.reset_sidebar)
        self.drawer.snap_requested.connect(self.start_snip)
        self.drawer.paste_requested.connect(self.paste_from_clipboard)
        self.drawer.file_upload_requested.connect(self.upload_file_path)
        self.drawer.text_submit_requested.connect(self.analyze_text)
        self.drawer.copy_text_requested.connect(self.copy_reply_to_clipboard)
        self.snipper.snipped.connect(self._on_region_snipped)
        self.snipper.cancelled.connect(self._on_snip_cancelled)

        # Event-driven OS screenshot watcher (fires ONLY on clipboard change — zero screen polling!)
        cb.dataChanged.connect(self._on_clipboard_changed)

        # Keep always-visible pill cleanly above maximized apps
        self._topmost_timer = QTimer()
        self._topmost_timer.setInterval(2500)
        self._topmost_timer.timeout.connect(self._ensure_pill_visible)
        self._topmost_timer.start()

        # Optional global hotkeys via pynput (gracefully skips if blocked)
        self._hotkey_bridge = _HotkeyBridge()
        self._hotkey_bridge.toggle_drawer.connect(self.toggle_drawer)
        self._hotkey_bridge.snap_screen.connect(self.start_snip)
        self._hotkey_bridge.paste_clip.connect(self.paste_from_clipboard)
        self._hotkey_listener: Any = None
        self._start_global_hotkeys()

        # System Tray icon
        self._tray = QSystemTrayIcon(_make_tray_icon("#00a884"), self._app)
        self._tray.setToolTip("WhatsApp IQ — Always-On-Top OS Sidekick")
        menu = QMenu()
        menu.addAction("Open / Toggle Sidebar", self.toggle_drawer)
        menu.addAction("Snap WhatsApp Region (Ctrl+Shift+S)", self.start_snip)
        menu.addAction("Paste Screenshot / Text", self.paste_from_clipboard)
        menu.addAction("Reset / Clear Sidebar", self.reset_sidebar)
        menu.addSeparator()
        menu.addAction("Open Full Web App", lambda: QDesktopServices.openUrl(QUrl(get_dashboard_url())))
        menu.addAction("Configure Server URL...", self.open_server_settings)
        menu.addAction("Restart Sidekick Overlay", self.restart_sidekick)
        menu.addAction("Quit WhatsApp IQ Sidekick", self.quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(
            lambda reason: self.toggle_drawer()
            if reason == QSystemTrayIcon.ActivationReason.Trigger
            else None
        )
        self._tray.show()

    def _start_global_hotkeys(self) -> None:
        try:
            from pynput import keyboard

            mapping = {
                "<ctrl>+<shift>+<space>": lambda: self._hotkey_bridge.toggle_drawer.emit(),
                "<ctrl>+<shift>+s": lambda: self._hotkey_bridge.snap_screen.emit(),
                "<ctrl>+<shift>+v": lambda: self._hotkey_bridge.paste_clip.emit(),
            }
            listener = keyboard.GlobalHotKeys(mapping)
            listener.start()
            self._hotkey_listener = listener
        except Exception:
            self._hotkey_listener = None

    def show(self) -> None:
        self.pill.position_default()
        self.pill.show()
        self.pill.raise_()

    def _ensure_pill_visible(self) -> None:
        if not self.snipper.isVisible() and not self.drawer.isVisible():
            if not self.pill.isVisible():
                self.pill.show()
            self.pill.raise_()

    def toggle_drawer(self) -> None:
        if self.drawer.isVisible():
            self.collapse_drawer()
        else:
            self.drawer.show_smooth()

    def collapse_drawer(self) -> None:
        self.drawer.hide()
        self.pill.show()
        self.pill.raise_()

    def reset_sidebar(self) -> None:
        """Reset sidebar UI back to fresh standby state and ignore any stale in-flight result."""
        self._generation += 1
        # Keep current clipboard image hash seeded so the cleared screenshot does not immediately re-upload
        cb = QApplication.clipboard()
        if cb.mimeData() and cb.mimeData().hasImage():
            img = cb.image()
            if not img.isNull():
                self._last_img_digest = _qimage_digest(img)
        self.drawer.reset_state()
        self.pill.set_status_color("#10b981", "WhatsApp IQ Ready (Reset)")
        self._tray.setIcon(_make_tray_icon("#00a884"))

    def open_server_settings(self) -> None:
        dlg = ServerConfigDialog(self.drawer if self.drawer.isVisible() else None)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            api = get_api_base()
            self.drawer.status_lbl.setText(f"Connected to {api}")
            self.pill.set_status_color("#10b981", f"WhatsApp IQ Ready ({api})")

    def restart_sidekick(self) -> None:
        """Spawn a brand-new Sidekick overlay process and cleanly close the current one."""
        try:
            if getattr(sys, "frozen", False):
                subprocess.Popen([sys.executable])
            else:
                subprocess.Popen([sys.executable, str(Path(__file__).resolve())])
        except Exception:
            pass
        self.quit()

    def start_snip(self) -> None:
        self.pill.hide()
        self.drawer.hide()
        QApplication.processEvents()
        QTimer.singleShot(80, self.snipper.begin_snip)

    def _on_snip_cancelled(self) -> None:
        self.pill.show()
        self.pill.raise_()

    def _on_region_snipped(self, img: QImage) -> None:
        self.pill.show()
        self.drawer.show_smooth()
        self._submit_image(img, "whatsapp_region_snip.png", "Running Gemini Vision + FE + HingMBERT on snipped region…")

    def _on_clipboard_changed(self) -> None:
        if time.time() < self._ignore_clipboard_until:
            return
        cb = QApplication.clipboard()
        md = cb.mimeData()
        if md is None or not md.hasImage():
            return
        img = cb.image()
        if img.isNull():
            return
        digest = _qimage_digest(img)
        if not digest or digest == self._last_img_digest:
            return
        self._last_img_digest = digest
        # Auto-expand drawer on screenshot trigger!
        self.drawer.show_smooth()
        self._submit_image(img, "whatsapp_screenshot.png", "Caught screenshot! Running Gemini Vision + Fact-Check…")

    def paste_from_clipboard(self) -> None:
        self.drawer.show_smooth()
        cb = QApplication.clipboard()
        md = cb.mimeData()
        if md is not None and md.hasImage():
            img = cb.image()
            if not img.isNull():
                self._last_img_digest = _qimage_digest(img)
                self._submit_image(img, "whatsapp_clipboard.png", "Scoring pasted screenshot on priority…")
                return
        txt = cb.text().strip() if cb.text() else ""
        if txt:
            self.analyze_text(txt)
        else:
            self.drawer.status_lbl.setText("Clipboard is empty. Take a screenshot (Win+Shift+S) or copy text first.")

    def copy_reply_to_clipboard(self, text: str, label: str) -> None:
        if not text:
            return
        self._ignore_clipboard_until = time.time() + 1.0
        QApplication.clipboard().setText(text)
        self.drawer.status_lbl.setText(f"Copied {label} — press Ctrl+V in your WhatsApp group!")

    def _submit_image(self, img: QImage, filename: str, status_msg: str) -> None:
        img_bytes, mime_type, ext = _qimage_to_upload_bytes(img)
        upload_name = str(Path(filename).with_suffix(ext))
        self.drawer.set_preview_image(img)
        self.drawer.set_busy(True, status_msg)
        self.pill.set_status_color("#38bdf8", "Analyzing screenshot…")
        self._start_worker(
            _AnalyzeWorker(
                mode="upload",
                file_bytes=img_bytes,
                filename=upload_name,
                mime_type=mime_type,
                run_factcheck=self.drawer.live_factcheck_enabled,
            )
        )

    def upload_file_path(self, path_str: str) -> None:
        p = Path(path_str)
        if not p.is_file():
            return
        raw = p.read_bytes()
        ext = p.suffix.lower()
        self.drawer.show_smooth()

        if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
            qimg = QImage(str(p))
            self.drawer.set_preview_image(qimg if not qimg.isNull() else None)
            mode = "upload"
            mime = f"image/{'jpeg' if ext in ('.jpg', '.jpeg') else ext.lstrip('.')}"
        elif ext in (".txt", ".zip", ".json", ".csv"):
            self.drawer.set_preview_image(None)
            mode = "batch_chat"
            mime_map = {
                ".zip": "application/zip",
                ".json": "application/json",
                ".csv": "text/csv",
                ".txt": "text/plain",
            }
            mime = mime_map.get(ext, "text/plain")
        else:
            self.drawer.set_preview_image(None)
            mode = "upload"
            mime = "application/octet-stream"

        self.drawer.set_busy(True, f"Uploading {p.name}…")
        self.pill.set_status_color("#38bdf8", f"Analyzing {p.name}…")
        self._start_worker(
            _AnalyzeWorker(
                mode=mode,
                file_bytes=raw,
                filename=p.name,
                mime_type=mime,
                run_factcheck=self.drawer.live_factcheck_enabled,
            )
        )

    def analyze_text(self, text: str) -> None:
        self.drawer.show_smooth()
        self.drawer.set_preview_image(None)
        self.drawer.set_busy(True, "Scoring forward with FE + HingMBERT + Gemini…")
        self.pill.set_status_color("#38bdf8", "Analyzing forward…")
        self._start_worker(
            _AnalyzeWorker(
                mode="text",
                text=text,
                run_factcheck=self.drawer.live_factcheck_enabled,
            )
        )

    def _start_worker(self, worker: _AnalyzeWorker) -> None:
        self._generation += 1
        gen = self._generation
        self._workers.append(worker)
        worker.completed.connect(lambda payload, mode, g=gen: self._on_worker_ok(payload, mode, g))
        worker.failed.connect(lambda msg, g=gen: self._on_worker_err(msg, g))
        worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
        worker.start()
        # Safety watchdog: guarantees the spinner can never revolve indefinitely
        watchdog_ms = 60000 if is_remote_url(get_api_base()) else 36000
        QTimer.singleShot(watchdog_ms, lambda g=gen: self._on_watchdog_timeout(g))

    def _on_watchdog_timeout(self, gen: int) -> None:
        if gen != self._generation:
            return
        if not self.drawer.working_bar.isVisible():
            return
        self._generation += 1
        self.drawer.render_error("The check took longer than expected. Click Snap, Paste, or Reset to try again.")
        self.pill.set_status_color("#f59e0b", "Timed out — ready to retry")

    def _cleanup_worker(self, worker: _AnalyzeWorker) -> None:
        if worker in self._workers:
            self._workers.remove(worker)
        worker.deleteLater()

    def _on_worker_ok(self, payload: dict[str, Any], mode: str, gen: int) -> None:
        if gen != self._generation:
            return
        if mode == "batch_chat":
            dot_color = self.drawer.render_batch_chat(payload)
        else:
            dot_color = self.drawer.render_analysis(payload)
        self.pill.set_status_color(dot_color, "Latest check complete — click WhatsApp IQ to view")
        self._tray.setIcon(_make_tray_icon(dot_color))

    def _on_worker_err(self, message: str, gen: int) -> None:
        if gen != self._generation:
            return
        self.drawer.render_error(message)
        self.pill.set_status_color("#f43f5e", f"Error: {message}")

    def quit(self) -> None:
        if self._hotkey_listener is not None:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
        self._tray.hide()
        self._app.quit()


def main() -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("WhatsApp IQ Sidekick")
    shell = WhatsAppIQSidekickApp(app)
    shell.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
