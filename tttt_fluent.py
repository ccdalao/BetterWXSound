import os
import sys
import time
import wave
import html
import configparser
import platform
import ctypes
import subprocess
import re
import json
from pathlib import Path

from PyQt6.QtCore import Qt, QSize, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon, QGuiApplication, QPixmap, QPainter
from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFileDialog,
    QTextEdit,
    QProgressBar,
    QLabel,
    QFrame,
)

from qfluentwidgets import (
    FluentWindow,
    FluentIcon as FIF,
    NavigationItemPosition,
    setTheme,
    Theme,
    CardWidget,
    SmoothScrollArea,
    SegmentedWidget,
    PrimaryPushButton,
    PushButton,
    LineEdit,
    ComboBox,
    BodyLabel,
    SubtitleLabel,
    CaptionLabel,
    StrongBodyLabel,
    InfoBar,
    InfoBarPosition,
    MessageBox,
    NavigationWidget,
)

import tttt as legacy


APP_DIR = Path(legacy.get_app_dir())
CONFIG_FILE = str(APP_DIR / "config.ini")
FIRST_RUN_SECTION = "TutorialPyQt"
FIRST_RUN_KEY = "first_run_completed_pyqt"
LIKED_RINGTONES_SECTION = "LikedRingtones"
APP_VERSION = "1.0.4"

ONLINE_RINGTONES_LIST_API_URL = "http://blog.ercer.cn/WTT/api/list_ringtones.php"
ONLINE_RINGTONE_LIKE_API_URL = "http://blog.ercer.cn/WTT/api/like_ringtone.php"
UPDATE_CHECK_API_URL = "http://blog.ercer.cn/WTT/api/check_update.php"
SIDEBAR_IMAGE_URL = "http://blog.ercer.cn/WTT/sidebar/img/my.png"
ABOUT_JSON_URL = "http://blog.ercer.cn/WTT/sidebar/about.json"
SIDEBAR_IMAGE_WIDTH = 136
SIDEBAR_WIDGET_WIDTH = 168

WEIXIN_SOUND_TARGETS = {
    "notify": {
        "index": 1,
        "length": 0x0001678C,
        "known_length": 0x0001678C,
        "name": "Notify",
        "label": "新消息通知",
        "default_file": "Default.wav",
    },
    "call_ring": {
        "index": 3,
        "length": 0x000857AE,
        "known_length": 0x000857AE,
        "name": "Call Ring",
        "label": "通话来电铃声",
        "default_file": "Default_Call_Ring.wav",
    },
}

WEIXIN_SOUND_INDEX_MAP = {
    info["index"]: target_key
    for target_key, info in WEIXIN_SOUND_TARGETS.items()
}


legacy.CONFIG_FILE = CONFIG_FILE
legacy.FIRST_RUN_SECTION = FIRST_RUN_SECTION
legacy.FIRST_RUN_KEY = FIRST_RUN_KEY
legacy.LIKED_RINGTONES_SECTION = LIKED_RINGTONES_SECTION
legacy.APP_VERSION = APP_VERSION
legacy.ONLINE_RINGTONES_LIST_API_URL = ONLINE_RINGTONES_LIST_API_URL
legacy.ONLINE_RINGTONE_LIKE_API_URL = ONLINE_RINGTONE_LIKE_API_URL
legacy.UPDATE_CHECK_API_URL = UPDATE_CHECK_API_URL
legacy.WEIXIN_SOUND_TARGETS = WEIXIN_SOUND_TARGETS
legacy.WEIXIN_SOUND_INDEX_MAP = WEIXIN_SOUND_INDEX_MAP


def resource_path(relative_path):
    return legacy.resource_path(relative_path)


SOUND_TYPE_LABELS = {
    "notify": "新消息通知",
    "call_ring": "通话来电铃声",
}

DEFAULT_BACKUP_DIR = "default_sounds"


class Page(QWidget):
    def __init__(self, object_name, title, desc, parent=None):
        super().__init__(parent)
        self.setObjectName(object_name)
        self.page_layout = QVBoxLayout(self)
        self.page_layout.setContentsMargins(0, 0, 0, 0)
        self.page_layout.setSpacing(0)

        self.scroll_area = SmoothScrollArea()
        self.scroll_area.setObjectName(f"{object_name}ScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.view = QWidget()
        self.view.setObjectName(f"{object_name}View")
        self.layout = QVBoxLayout(self.view)
        self.layout.setContentsMargins(24, 20, 24, 24)
        self.layout.setSpacing(14)

        header = CardWidget()
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(18, 16, 18, 16)
        header_layout.setSpacing(6)
        self.title_label = SubtitleLabel(title)
        self.desc_label = BodyLabel(desc)
        self.desc_label.setWordWrap(True)
        header_layout.addWidget(self.title_label)
        header_layout.addWidget(self.desc_label)
        self.layout.addWidget(header)

        self.scroll_area.setWidget(self.view)
        self.page_layout.addWidget(self.scroll_area, 1)

        self.footer = CardWidget()
        self.footer.setObjectName(f"{object_name}Footer")
        self.footer_layout = QHBoxLayout(self.footer)
        self.footer_layout.setContentsMargins(18, 10, 18, 10)
        self.footer_layout.setSpacing(10)
        self.page_layout.addWidget(self.footer, 0)


class StatusDot(QLabel):
    def __init__(self, text="检测中", parent=None):
        super().__init__(parent)
        self.setText(text)
        self.setMinimumHeight(28)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_status("unknown", text)

    def set_status(self, status, text):
        colors = {
            "ok": ("#107c10", "#e7f6e7", "#c9e8c9"),
            "bad": ("#c42b1c", "#fde7e9", "#f5c2c7"),
            "unknown": ("#8a5a00", "#fff4ce", "#f4d78b"),
        }
        fg, bg, border = colors.get(status, colors["unknown"])
        self.setText(f"● {text}")
        self.setStyleSheet(
            f"QLabel {{ color: {fg}; background: {bg}; border: 1px solid {border}; "
            "border-radius: 12px; padding: 4px 10px; font-weight: 600; }}"
        )


class StatusBarCompat:
    def __init__(self, labels):
        self.labels = labels

    def showMessage(self, message, timeout=0):
        for label in self.labels:
            label.setText(message)
        if timeout:
            QTimer.singleShot(timeout, lambda: [label.setText("就绪") for label in self.labels])


class RingtoneCard(CardWidget):
    playRequested = pyqtSignal(dict)
    applyRequested = pyqtSignal(dict)
    likeRequested = pyqtSignal(int)

    def __init__(self, ringtone, parent=None):
        super().__init__(parent)
        self.ringtone = ringtone
        self.setMinimumHeight(154)
        self.setMaximumHeight(220)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        title = StrongBodyLabel(str(ringtone.get("title", "未命名铃声")))
        title.setWordWrap(True)
        sound_type = CaptionLabel(SOUND_TYPE_LABELS.get(ringtone.get("sound_type", "notify"), "新消息通知"))
        uploader = ringtone.get("uploader", "N/A")
        like_count = ringtone.get("like_count", 0)
        meta = CaptionLabel(f"上传者：{uploader}    下载：{ringtone.get('download_count', 0)}    点赞：{like_count}")
        desc_text = ringtone.get("description", "")
        desc = BodyLabel(desc_text[:96] + ("..." if len(desc_text) > 96 else ""))
        desc.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(sound_type)
        layout.addWidget(meta)
        if desc_text:
            layout.addWidget(desc)
        layout.addStretch(1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        play_btn = PushButton("试听")
        apply_btn = PrimaryPushButton("应用")
        liked = ringtone.get("client_liked_simulated", False)
        like_btn = PushButton(f"{'已赞' if liked else '点赞'} ({like_count})")
        play_btn.clicked.connect(lambda: self.playRequested.emit(self.ringtone))
        apply_btn.clicked.connect(lambda: self.applyRequested.emit(self.ringtone))
        like_btn.clicked.connect(lambda: self.likeRequested.emit(int(self.ringtone.get("id", 0) or 0)))
        actions.addWidget(play_btn)
        actions.addWidget(apply_btn)
        actions.addWidget(like_btn)
        actions.addStretch(1)
        layout.addLayout(actions)


class SidebarImageWidget(NavigationWidget):
    def __init__(self, parent=None):
        super().__init__(False, parent)
        self.source_pixmap = QPixmap()
        self.display_width = SIDEBAR_IMAGE_WIDTH
        self.setFixedWidth(SIDEBAR_WIDGET_WIDTH)
        self.setMinimumHeight(72)
        self.setToolTip(f"侧边栏图片建议源图宽度 {SIDEBAR_IMAGE_WIDTH * 2}px 或 {SIDEBAR_IMAGE_WIDTH * 3}px，显示宽度 {SIDEBAR_IMAGE_WIDTH}px")

    def setImage(self, pixmap):
        self.source_pixmap = pixmap
        if pixmap.isNull():
            self.setMinimumHeight(72)
            self.setFixedHeight(72)
            self.update()
            return
        ratio = pixmap.height() / max(1, pixmap.width())
        display_height = max(72, int(self.display_width * ratio))
        self.setMinimumHeight(display_height + 12)
        self.setFixedHeight(display_height + 12)
        self.updateGeometry()
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        if self.source_pixmap.isNull():
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "🖼")
            return
        ratio = self.source_pixmap.height() / max(1, self.source_pixmap.width())
        display_height = int(self.display_width * ratio)
        x = (self.width() - self.display_width) // 2
        y = 6
        target_rect = self.rect().adjusted(x, y, -(self.width() - x - self.display_width), -(self.height() - y - display_height))
        painter.drawPixmap(target_rect, self.source_pixmap)


class FluentSoundEditor(FluentWindow):
    log_signal = pyqtSignal(str, str)
    online_ringtone_like_updated_signal = pyqtSignal(int, int, bool)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"微信提示音修改 {APP_VERSION} —— BetterWXSound")
        self.setWindowIcon(QIcon(resource_path("logo.png")))
        self.resize(980, 720)
        self.setMinimumSize(QSize(860, 620))
        self._did_initial_auto_detect = False

        self.dll_path = ""
        self.new_wav_path = ""
        self.resource_info = None
        self.weixin_sound_entries = {}
        self.detected_dll_candidates = []
        self.current_sound_target = "notify"
        self.online_ringtone_cache = {}
        self.last_online_fetch_key = None
        self.current_online_page = 1
        self.total_online_pages = 1
        self.status_message_labels = []
        self.default_wav_labels = []
        self.runtime_status_groups = []
        self._active_workers = set()
        self._playback_token = 0
        self.cache_dir = APP_DIR / "cache"
        self.cache_dir.mkdir(exist_ok=True)
        self.sidebar_image_path = self.cache_dir / "sidebar_my.png"
        self.default_backup_dir = APP_DIR / DEFAULT_BACKUP_DIR
        self.default_backup_dir.mkdir(exist_ok=True)
        self._ensure_default_notify_backup()

        self.current_sort_by_map = {
            "最新上传": "upload_date",
            "最多下载": "download_count",
            "最多点赞": "like_count",
            "标题排序": "title",
        }
        self.current_sort_order_map = {
            "降序": "desc",
            "升序": "asc",
        }

        self._create_pages()
        self._configure_navigation()
        self.status_bar = StatusBarCompat(self.status_message_labels)
        self._connect_signals()
        self._start_runtime_timer()
        self._update_button_states()
        QTimer.singleShot(250, lambda: self._fetch_online_ringtones(page=1))
        QTimer.singleShot(500, self._auto_detect_dll_path_if_empty)
        QTimer.singleShot(700, self._refresh_sidebar_image_cache)
        QTimer.singleShot(900, self._fetch_about_content)

    def _create_pages(self):
        self.local_page = Page("localPage", "本地替换", "选择微信资源文件和 WAV 文件，按当前声音类型执行替换。")
        self.online_page = Page("onlinePage", "在线铃声", "浏览、试听、下载社区在线铃声，并应用到对应本地替换页面。")
        self.about_page = Page("aboutPage", "关于", "程序版本、使用说明与维护信息。")

        self._build_local_page()
        self._build_online_page()
        self._build_about_page()

        self.addSubInterface(self.local_page, FIF.FOLDER, "本地替换")
        self.addSubInterface(self.online_page, FIF.MUSIC, "在线铃声")
        self.sidebar_image_widget = SidebarImageWidget()
        self.navigationInterface.addWidget(
            "sidebarImage",
            self.sidebar_image_widget,
            position=NavigationItemPosition.BOTTOM,
            tooltip="侧边栏图片",
        )
        self.addSubInterface(self.about_page, FIF.INFO, "关于", NavigationItemPosition.BOTTOM)

    def _configure_navigation(self):
        try:
            self.navigationInterface.setExpandWidth(SIDEBAR_WIDGET_WIDTH)
            self.navigationInterface.setMinimumExpandWidth(132)
            self.navigationInterface.expand(useAni=False)
        except TypeError:
            self.navigationInterface.setExpandWidth(SIDEBAR_WIDGET_WIDTH)
            self.navigationInterface.setMinimumExpandWidth(132)
            self.navigationInterface.expand()
        except Exception as exc:
            self.log_signal.emit("warning", f"侧边栏宽度设置失败：{exc}") if hasattr(self, "log_signal") else None

    def showEvent(self, event):
        super().showEvent(event)
        self._configure_navigation()
        self._center_window_once()

    def _center_window_once(self):
        if getattr(self, "_centered_once", False):
            return
        self._centered_once = True
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        available = screen.availableGeometry()
        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        self.move(frame.topLeft())

    def _refresh_sidebar_image_cache(self):
        url = f"{SIDEBAR_IMAGE_URL}?v={int(time.time())}"
        self.log_signal.emit("info", f"开始刷新侧边栏图片缓存：{url}")
        try:
            import requests
            response = requests.get(url, timeout=8)
            response.raise_for_status()
            self.sidebar_image_path.write_bytes(response.content)
            self.log_signal.emit("success", "侧边栏图片缓存已刷新。")
        except Exception as exc:
            self.log_signal.emit("warning", f"侧边栏图片刷新失败，尝试使用本地缓存：{exc}")
        self._load_sidebar_image()

    def _load_sidebar_image(self):
        if not self.sidebar_image_path.exists():
            self.sidebar_image_widget.setImage(QPixmap())
            return
        pixmap = QPixmap(str(self.sidebar_image_path))
        if pixmap.isNull():
            self.sidebar_image_widget.setImage(QPixmap())
            return
        self.sidebar_image_widget.setImage(pixmap)

    def _fetch_about_content(self):
        url = f"{ABOUT_JSON_URL}?v={int(time.time())}"
        self.log_signal.emit("info", f"开始获取在线关于内容：{url}")
        try:
            import requests
            response = requests.get(url, timeout=8)
            response.raise_for_status()
            data = response.json()
            self._apply_about_content(data)
            self.log_signal.emit("success", "在线关于内容已加载。")
        except Exception as exc:
            self.log_signal.emit("warning", f"在线关于内容加载失败，使用内置内容：{exc}")

    def _apply_about_content(self, data):
        title = str(data.get("title", f"作者留下的简介.."))
        body_items = data.get("body", [])
        if isinstance(body_items, str):
            body_text = body_items
        elif isinstance(body_items, list):
            body_text = "\n".join(str(item) for item in body_items)
        else:
            body_text = ""

        links = data.get("links", [])
        link_lines = []
        if isinstance(links, list):
            for item in links:
                if isinstance(item, dict):
                    label = item.get("label", "链接")
                    value = item.get("url", "")
                    link_lines.append(f"{label}：{value}")
        if data.get("footer"):
            link_lines.append(str(data["footer"]))

        self.about_title_label.setText(title)
        if body_text:
            self.about_body_label.setText(body_text)
        self.about_links_label.setText("\n".join(link_lines))

    def _section_card(self, parent_layout, title):
        card = CardWidget()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)
        layout.addWidget(SubtitleLabel(title))
        parent_layout.addWidget(card)
        return card, layout

    def _build_local_page(self):
        card, layout = self._section_card(self.local_page.layout, "🎯 替换目标")
        self.local_target_switcher = SegmentedWidget()
        self.local_target_switcher.addItem("notify", "🔔 新消息通知", lambda: self._set_local_sound_target("notify"))
        self.local_target_switcher.addItem("call_ring", "📞 通话来电铃声[实验性功能⚠️]", lambda: self._set_local_sound_target("call_ring"))
        self.local_target_switcher.setCurrentItem("notify")
        self.local_target_desc = QLabel()
        self.local_target_desc.setTextFormat(Qt.TextFormat.RichText)
        self.local_target_desc.setText('<span style="color:#0f6cbd;font-weight:600;">🔔 当前目标：新消息通知</span>')
        layout.addWidget(self.local_target_switcher)
        layout.addWidget(self.local_target_desc)

        card, layout = self._section_card(self.local_page.layout, "📦 微信资源文件")
        dll_row = QHBoxLayout()
        dll_row.setSpacing(10)
        self.dll_path_entry = LineEdit()
        self.dll_path_entry.setPlaceholderText("选择、拖入或自动检测微信资源文件")
        self.dll_path_entry.setAcceptDrops(True)
        self.browse_dll_button = PushButton("📂 浏览")
        self.auto_detect_dll_button = PushButton("🔎 自动检测")
        dll_row.addWidget(self.dll_path_entry, 1)
        dll_row.addWidget(self.browse_dll_button)
        dll_row.addWidget(self.auto_detect_dll_button)
        layout.addLayout(dll_row)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        self.mode_badge_label = QLabel()
        self.mode_badge_label.setTextFormat(Qt.TextFormat.RichText)
        self.detected_mode_label = QLabel()
        self.detected_mode_label.setTextFormat(Qt.TextFormat.RichText)
        self.sound_target_status_label = QLabel()
        self.sound_target_status_label.setTextFormat(Qt.TextFormat.RichText)
        self.mode_badge_label.setText('<span style="color:#8a5a00;background:#fff4ce;padding:3px 8px;border-radius:8px;">⏳ 未检测</span>')
        self.detected_mode_label.setText('<span style="color:#8a5a00;">🔍 模式：未检测</span>')
        self.sound_target_status_label.setText('<span style="color:#0f6cbd;">🎯 目标：新消息通知</span>')
        mode_row.addWidget(self.mode_badge_label)
        mode_row.addWidget(self.detected_mode_label)
        mode_row.addStretch(1)
        mode_row.addWidget(self.sound_target_status_label)
        layout.addLayout(mode_row)

        card, layout = self._section_card(self.local_page.layout, "🎵 新的 WAV 文件")
        wav_row = QHBoxLayout()
        wav_row.setSpacing(10)
        self.new_wav_path_entry = LineEdit()
        self.new_wav_path_entry.setPlaceholderText("选择新的 .wav 提示音文件")
        self.new_wav_path_entry.setAcceptDrops(True)
        self.browse_new_wav_button = PushButton("📂 浏览")
        self.play_new_wav_button = PushButton("▶ 试听")
        wav_row.addWidget(self.new_wav_path_entry, 1)
        wav_row.addWidget(self.browse_new_wav_button)
        wav_row.addWidget(self.play_new_wav_button)
        layout.addLayout(wav_row)

        wav_meta = QHBoxLayout()
        self.wav_meta_label = QLabel()
        self.wav_meta_label.setTextFormat(Qt.TextFormat.RichText)
        self.wav_check_badge = QLabel()
        self.wav_check_badge.setTextFormat(Qt.TextFormat.RichText)
        self.wav_meta_label.setText('<span style="color:#8a5a00;">⏳ 未加载 WAV 信息</span>')
        self.wav_check_badge.setText('<span style="color:#8a5a00;">🧪 未校验</span>')
        wav_meta.addWidget(self.wav_meta_label)
        wav_meta.addStretch(1)
        wav_meta.addWidget(self.wav_check_badge)
        layout.addLayout(wav_meta)

        card, layout = self._section_card(self.local_page.layout, "🚀 执行")
        self.replace_button = PrimaryPushButton("🚀 执行替换")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.replace_button)
        layout.addWidget(self.progress_bar)

        card, layout = self._section_card(self.local_page.layout, "🧾 操作日志")
        self.log_text_edit = QTextEdit()
        self.log_text_edit.setReadOnly(True)
        self.log_text_edit.setMinimumHeight(160)
        layout.addWidget(self.log_text_edit)

        self.restore_default_button = PushButton("🎵 恢复默认")

        self._attach_runtime_footer(self.local_page, include_restore=True)
        self.local_page.layout.addStretch(1)

    def _build_online_page(self):
        card, layout = self._section_card(self.online_page.layout, "🎧 铃声类型")
        self.online_target_switcher = SegmentedWidget()
        self.online_target_switcher.addItem("notify", "🔔 新消息通知", lambda: self._set_online_sound_target("notify"))
        self.online_target_switcher.addItem("call_ring", "📞 通话来电铃声", lambda: self._set_online_sound_target("call_ring"))
        self.online_target_switcher.setCurrentItem("notify")
        self.online_target_desc = QLabel()
        self.online_target_desc.setTextFormat(Qt.TextFormat.RichText)
        self.online_target_desc.setText('<span style="color:#0f6cbd;font-weight:600;">🔔 当前列表：新消息通知</span>')
        layout.addWidget(self.online_target_switcher)
        layout.addWidget(self.online_target_desc)

        card, layout = self._section_card(self.online_page.layout, "🔎 筛选")
        filter_row = QHBoxLayout()
        filter_row.setSpacing(10)
        self.sort_by_combo = ComboBox()
        self.sort_by_combo.addItems(["最新上传", "最多下载", "最多点赞", "标题排序"])
        self.sort_order_combo = ComboBox()
        self.sort_order_combo.addItems(["降序", "升序"])
        self.refresh_online_button = PrimaryPushButton("🔄 刷新")
        filter_row.addWidget(BodyLabel("📌 排序"))
        filter_row.addWidget(self.sort_by_combo)
        filter_row.addWidget(self.sort_order_combo)
        filter_row.addStretch(1)
        filter_row.addWidget(self.refresh_online_button)
        layout.addLayout(filter_row)

        list_card = CardWidget()
        list_layout = QVBoxLayout(list_card)
        list_layout.setContentsMargins(14, 14, 14, 14)
        list_layout.setSpacing(10)
        self.online_list_container = QWidget()
        self.online_list_grid_layout = QGridLayout(self.online_list_container)
        self.online_list_grid_layout.setContentsMargins(0, 0, 0, 0)
        self.online_list_grid_layout.setSpacing(12)
        self.online_list_grid_layout.setColumnStretch(0, 1)
        self.online_list_grid_layout.setColumnStretch(1, 1)
        list_layout.addWidget(self.online_list_container)
        self.online_page.layout.addWidget(list_card, 1)

        page_card = CardWidget()
        page_layout = QHBoxLayout(page_card)
        page_layout.setContentsMargins(14, 12, 14, 12)
        self.prev_page_button = PushButton("⬅ 上一页")
        self.next_page_button = PushButton("下一页 ➡")
        self.page_info_label = BodyLabel("页码：1/1")
        page_layout.addWidget(self.prev_page_button)
        page_layout.addStretch(1)
        page_layout.addWidget(self.page_info_label)
        page_layout.addStretch(1)
        page_layout.addWidget(self.next_page_button)
        self.online_page.layout.addWidget(page_card)
        self._attach_runtime_footer(self.online_page)

    def _build_about_page(self):
        card, layout = self._section_card(self.about_page.layout, f"微信提示音修改 {APP_VERSION} —— BetterWXSound")
        self.about_title_label = SubtitleLabel("正在加载在线关于内容...")
        self.about_body_label = BodyLabel(
            "本版本使用 PyQt6 + qfluentwidgets 重新实现 UI。\n"
            "功能逻辑复用 tttt.py：微信资源扫描、替换、恢复默认、在线铃声、试听、下载、点赞和状态检测。"
        )
        self.about_body_label.setWordWrap(True)
        self.about_links_label = BodyLabel("")
        self.about_links_label.setWordWrap(True)
        layout.addWidget(self.about_title_label)
        layout.addWidget(self.about_body_label)
        layout.addWidget(self.about_links_label)
        self._attach_runtime_footer(self.about_page)
        self.about_page.layout.addStretch(1)

    def _attach_runtime_footer(self, page, include_restore=False):
        status_label = CaptionLabel("就绪")
        status_label.setMinimumHeight(28)
        status_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        status_label.setStyleSheet("color: #5f6b7a; padding-left: 4px;")
        default_label = CaptionLabel("Default.wav：未检测")
        wechat_label = StatusDot("微信检测中")
        file_label = StatusDot("文件检测中")
        admin_label = StatusDot("权限检测中")

        self.status_message_labels.append(status_label)
        self.default_wav_labels.append(default_label)
        self.runtime_status_groups.append((wechat_label, file_label, admin_label))

        if include_restore:
            self.status_message_label = status_label
            self.default_wav_status_label = default_label
            self.wechat_runtime_label = wechat_label
            self.file_lock_runtime_label = file_label
            self.admin_runtime_label = admin_label

        page.footer_layout.addWidget(status_label, 1)
        page.footer_layout.addWidget(default_label)
        page.footer_layout.addWidget(wechat_label)
        page.footer_layout.addWidget(file_label)
        page.footer_layout.addWidget(admin_label)
        if include_restore:
            page.footer_layout.addWidget(self.restore_default_button)

    def _connect_signals(self):
        self.log_signal.connect(self._handle_log_message)
        self.dll_path_entry.textChanged.connect(self._dll_path_changed)
        self.new_wav_path_entry.textChanged.connect(self._new_wav_path_changed)
        self.dll_path_entry.dragEnterEvent = self._dll_drag_enter_event
        self.dll_path_entry.dropEvent = self._dll_drop_event
        self.new_wav_path_entry.dragEnterEvent = self._wav_drag_enter_event
        self.new_wav_path_entry.dropEvent = self._wav_drop_event
        self.browse_dll_button.clicked.connect(self._browse_dll_file)
        self.auto_detect_dll_button.clicked.connect(self._auto_detect_dll_path)
        self.browse_new_wav_button.clicked.connect(self._browse_new_wav_file)
        self.play_new_wav_button.clicked.connect(self._play_new_wav)
        self.replace_button.clicked.connect(self._start_replace_thread)
        self.restore_default_button.clicked.connect(self._restore_default_sound)

        self.refresh_online_button.clicked.connect(lambda: self._fetch_online_ringtones(page=1, force=True))
        self.prev_page_button.clicked.connect(lambda: self._fetch_online_ringtones(page=self.current_online_page - 1))
        self.next_page_button.clicked.connect(lambda: self._fetch_online_ringtones(page=self.current_online_page + 1))
        self.sort_by_combo.currentIndexChanged.connect(lambda: self._fetch_online_ringtones(page=1))
        self.sort_order_combo.currentIndexChanged.connect(lambda: self._fetch_online_ringtones(page=1))

        self.online_ringtone_like_updated_signal.connect(self._on_online_ringtone_like_updated)

    def _set_local_sound_target(self, target):
        if target == "call_ring" and self.dll_path and os.path.basename(self.dll_path).lower() != "weixin.dll":
            self._show_warning("📞 暂不支持", "微信 3.x 资源文件仅支持新消息通知，通话来电铃声需要微信 4.x。")
            self.log_signal.emit("warning", "微信 3.x 不支持通话来电铃声，已切回新消息通知。")
            self.local_target_switcher.setCurrentItem("notify")
            target = "notify"
        if self.local_target_switcher.currentRouteKey() != target:
            self.local_target_switcher.setCurrentItem(target)
        self.current_sound_target = target
        icon = "📞" if target == "call_ring" else "🔔"
        color = "#c50f1f" if target == "call_ring" else "#0f6cbd"
        self.local_target_desc.setText(f'<span style="color:{color};font-weight:600;">{icon} 当前目标：{SOUND_TYPE_LABELS[target]}</span>')
        self._update_sound_target_status()
        self._update_wav_meta_badge()
        self._update_button_states()

    def _set_online_sound_target(self, target):
        if self.online_target_switcher.currentRouteKey() != target:
            self.online_target_switcher.setCurrentItem(target)
        icon = "📞" if target == "call_ring" else "🔔"
        color = "#c50f1f" if target == "call_ring" else "#0f6cbd"
        self.online_target_desc.setText(f'<span style="color:{color};font-weight:600;">{icon} 当前列表：{SOUND_TYPE_LABELS[target]}</span>')
        self._fetch_online_ringtones(page=1)

    def _get_selected_sound_target(self):
        return self.current_sound_target

    def _get_selected_sound_target_label(self):
        return SOUND_TYPE_LABELS.get(self.current_sound_target, "新消息通知")

    def _get_selected_weixin_sound_entry(self):
        return self.weixin_sound_entries.get(self.current_sound_target)

    def _get_online_sound_target(self):
        return self.online_target_switcher.currentRouteKey()

    def _get_default_sound_path(self, target=None):
        target = target or self._get_selected_sound_target()
        file_name = WEIXIN_SOUND_TARGETS.get(target, {}).get("default_file", f"Default_{target}.wav")
        managed_default = self.default_backup_dir / file_name
        if managed_default.exists():
            return str(managed_default)
        if target == "notify":
            bundled_default = resource_path("Default.wav")
            if os.path.exists(bundled_default):
                return bundled_default
        return str(managed_default)

    def _ensure_default_notify_backup(self):
        bundled_default = Path(resource_path("Default.wav"))
        managed_default = self.default_backup_dir / "Default.wav"
        if managed_default.exists() or not bundled_default.exists():
            return
        try:
            managed_default.write_bytes(bundled_default.read_bytes())
        except Exception:
            pass

    def _get_default_sound_status_text(self):
        parts = []
        for target in ("notify", "call_ring"):
            label = SOUND_TYPE_LABELS.get(target, target)
            path = self._get_default_sound_path(target)
            parts.append(f"{label}默认：{'存在' if os.path.exists(path) else '未备份'}")
        return " | ".join(parts)

    def _show_success(self, title, content):
        InfoBar.success(title, content, duration=1800, position=InfoBarPosition.TOP_RIGHT, parent=self)

    def _show_warning(self, title, content):
        InfoBar.warning(title, content, duration=2600, position=InfoBarPosition.TOP_RIGHT, parent=self)

    def _show_error(self, title, content):
        InfoBar.error(title, content, duration=3000, position=InfoBarPosition.TOP_RIGHT, parent=self)

    def _show_fluent_message(self, title, content, kind="info"):
        box = MessageBox(title, content, self)
        if kind == "error":
            box.yesButton.setText("知道了")
            box.cancelButton.hide()
        elif kind == "warning":
            box.yesButton.setText("知道了")
            box.cancelButton.hide()
        else:
            box.yesButton.setText("确定")
            box.cancelButton.hide()
        return box.exec()

    def _handle_log_message(self, level, message):
        timestamp = time.strftime("%H:%M:%S")
        colors = {
            "error": "#c42b1c",
            "warning": "#8a5a00",
            "success": "#107c10",
            "info": "#323130",
        }
        color = colors.get(level.lower(), "#323130")
        # 日志正文按纯文本转义，路径/报错里出现 < > & 时不会被当成 HTML 吞掉
        safe_message = html.escape(str(message))
        self.log_text_edit.append(f'<span style="color:{color};">[{timestamp}] [{level.upper()}] {safe_message}</span>')
        self.log_text_edit.ensureCursorVisible()

    def _update_button_states(self):
        dll_exists = bool(self.dll_path and os.path.exists(self.dll_path) and self.dll_path.lower().endswith(".dll"))
        is_weixin_4x = bool(self.dll_path and os.path.basename(self.dll_path).lower() == "weixin.dll")
        target = self._get_selected_sound_target()
        selected_entry = self._get_selected_weixin_sound_entry()
        can_target = is_weixin_4x or target == "notify"
        has_resource = (self.resource_info is not None and not is_weixin_4x) or (selected_entry is not None and is_weixin_4x)
        wav_exists = bool(self.new_wav_path and os.path.exists(self.new_wav_path) and self.new_wav_path.lower().endswith(".wav"))
        can_operate = dll_exists and can_target and has_resource
        default_sound_path = self._get_default_sound_path(target)
        default_sound_exists = os.path.exists(default_sound_path)

        self.replace_button.setEnabled(can_operate and wav_exists)
        self.play_new_wav_button.setEnabled(wav_exists)
        self.restore_default_button.setEnabled(can_operate and default_sound_exists)
        for label_widget in self.default_wav_labels:
            label_widget.setText(self._get_default_sound_status_text())
        self._update_sound_target_status()
        if not dll_exists:
            self.status_bar.showMessage("请选择微信资源文件。")
        elif not can_target:
            self.status_bar.showMessage("通话来电铃声仅支持微信 4.x。")
        elif not has_resource:
            self.status_bar.showMessage("正在等待资源定位结果。")
        elif not wav_exists:
            self.status_bar.showMessage("请选择新的 WAV 文件。")
        else:
            self.status_bar.showMessage("可以执行替换。")

    def _update_sound_target_status(self):
        target = self._get_selected_sound_target()
        label = SOUND_TYPE_LABELS.get(target, target)
        is_weixin_4x = bool(self.dll_path and os.path.basename(self.dll_path).lower() == "weixin.dll")
        entry = self._get_selected_weixin_sound_entry()
        if not is_weixin_4x and target == "call_ring":
            self.sound_target_status_label.setText('<span style="color:#c50f1f;font-weight:600;">📞 目标：通话来电铃声仅支持微信 4.x</span>')
        elif entry:
            self.sound_target_status_label.setText(f'<span style="color:#107c10;font-weight:600;">✅ 目标：{label} 已定位 0x{entry.get("length", 0):08X}</span>')
        else:
            self.sound_target_status_label.setText(f'<span style="color:#8a5a00;">⏳ 目标：{label} 未定位</span>')

    def _dll_path_changed(self, text):
        self.dll_path = text.strip()
        self.resource_info = None
        self.weixin_sound_entries = {}
        self.log_signal.emit("info", f"资源文件路径变化：{self.dll_path or '已清空'}")
        if self.dll_path and os.path.exists(self.dll_path) and self.dll_path.lower().endswith(".dll"):
            base = os.path.basename(self.dll_path).lower()
            if base == "weixin.dll":
                self.detected_mode_label.setText('<span style="color:#107c10;font-weight:600;">✅ 模式：微信 4.x</span>')
                self.mode_badge_label.setText('<span style="color:#107c10;background:#e7f6e7;padding:3px 8px;border-radius:8px;">新版微信 4.x</span>')
                self.log_signal.emit("info", "检测到 Weixin.dll，进入微信 4.x 内嵌音频扫描流程。")
                self._start_weixin_silent_scan()
            else:
                self.detected_mode_label.setText('<span style="color:#0f6cbd;font-weight:600;">🔵 模式：微信 3.x</span>')
                self.mode_badge_label.setText('<span style="color:#0f6cbd;background:#e8f3ff;padding:3px 8px;border-radius:8px;">旧版微信 3.x</span>')
                self.log_signal.emit("info", "检测到传统 DLL，进入微信 3.x 资源提取流程。")
                self._start_silent_extract_thread()
        else:
            self.detected_mode_label.setText('<span style="color:#8a5a00;">🔍 模式：未检测</span>')
            self.mode_badge_label.setText('<span style="color:#8a5a00;background:#fff4ce;padding:3px 8px;border-radius:8px;">⏳ 未检测</span>')
            if self.dll_path:
                self.log_signal.emit("warning", "资源文件不存在或不是 DLL 文件。")
        self._update_button_states()

    def _new_wav_path_changed(self, text):
        self.new_wav_path = text.strip()
        self.log_signal.emit("info", f"WAV 文件路径变化：{self.new_wav_path or '已清空'}")
        self._update_wav_meta_badge()
        self._update_button_states()

    def _update_wav_meta_badge(self):
        try:
            if not self.new_wav_path or not os.path.exists(self.new_wav_path):
                self.wav_meta_label.setText('<span style="color:#8a5a00;">⏳ 未加载 WAV 信息</span>')
                self.wav_check_badge.setText('<span style="color:#8a5a00;">🧪 未校验</span>')
                return
            self.log_signal.emit("info", "开始解析 WAV 文件信息。")
            size_kb = os.path.getsize(self.new_wav_path) / 1024
            duration = 0
            rate = 0
            wav_info = None
            try:
                with open(self.new_wav_path, "rb") as wav_file:
                    wav_info = legacy.parse_wav_info(wav_file.read())
            except Exception:
                wav_info = None
            if wav_info and wav_info.get("ok"):
                rate = wav_info.get("sample_rate", 0)
                channels = max(1, wav_info.get("channels", 0))
                bits = max(1, wav_info.get("bits_per_sample", 0))
                data_size = wav_info.get("data_size") or 0
                bytes_per_second = rate * channels * max(1, bits // 8)
                duration = data_size / bytes_per_second if bytes_per_second else 0
            else:
                try:
                    with wave.open(self.new_wav_path, "rb") as wav_file:
                        frames = wav_file.getnframes()
                        rate = wav_file.getframerate()
                        duration = frames / rate if rate else 0
                except Exception:
                    pass
            rate_text = f"{rate}Hz" if rate else "未知"
            duration_text = f"{duration:.3f}秒" if duration else "未知"
            target = self._get_selected_sound_target()
            target_info = WEIXIN_SOUND_TARGETS.get(target, {})
            selected_entry = self._get_selected_weixin_sound_entry()
            target_limit = selected_entry.get("length") if selected_entry else target_info.get("length")
            limit_text = f"0x{target_limit:08X}" if target_limit else "按资源实际长度"
            self.wav_meta_label.setText(f'<span style="color:#323130;">📄 大小：</span><span style="color:#0f6cbd;">{size_kb:.1f} KB</span>    <span style="color:#323130;">⏱ 时长：</span><span style="color:#0f6cbd;">{duration_text}</span>    <span style="color:#323130;">🎚 采样率：</span><span style="color:#0f6cbd;">{rate_text}</span>    <span style="color:#323130;">📏 当前目标写入长度：</span><span style="color:#c50f1f;">{limit_text}</span>')
            is_wechat_format = bool(
                wav_info and wav_info.get("ok")
                and wav_info.get("audio_format") == 1
                and wav_info.get("sample_rate") == 44100
                and wav_info.get("channels") == 2
                and wav_info.get("bits_per_sample") == 16
                and wav_info.get("data_offset") == 44
            )
            if is_wechat_format:
                self.wav_check_badge.setText('<span style="color:#107c10;font-weight:600;">✅ 格式正确</span>')
                self.log_signal.emit("success", f"WAV 校验通过：{size_kb:.1f} KB，{duration_text}，{rate_text}")
            elif wav_info and wav_info.get("ok"):
                self.wav_check_badge.setText('<span style="color:#0f6cbd;font-weight:600;">🔧 替换时自动转换</span>')
                self.log_signal.emit("info", f"WAV 为 {rate_text} / {wav_info.get('channels')} 声道 / {wav_info.get('bits_per_sample')} 位，替换时会自动转换为微信要求的 44100Hz 双声道 16 位 PCM。")
            else:
                self.wav_check_badge.setText('<span style="color:#c50f1f;font-weight:600;">❌ 不是有效 WAV</span>')
                self.log_signal.emit("warning", f"无法解析 WAV 文件头：{(wav_info or {}).get('error') or '未知原因'}")
        except Exception:
            self.wav_meta_label.setText('<span style="color:#c50f1f;">❌ 解析失败</span>')
            self.wav_check_badge.setText('<span style="color:#c50f1f;">❌ 未校验</span>')
            self.log_signal.emit("error", "WAV 信息解析失败。")

    def _browse_dll_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择微信资源文件", self.dll_path or os.path.expanduser("~"), "DLL 文件 (*.dll);;所有文件 (*)")
        if path:
            self.dll_path_entry.setText(path)

    def _browse_new_wav_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择新的 WAV 提示音", os.path.dirname(self.dll_path) if self.dll_path else os.path.expanduser("~"), "WAV 文件 (*.wav);;所有文件 (*)")
        if path:
            self.new_wav_path_entry.setText(path)

    def _base_drag_enter_event(self, event, expected_suffix_lower):
        if event.mimeData().hasUrls():
            url = event.mimeData().urls()[0]
            if url.isLocalFile() and url.toLocalFile().lower().endswith(expected_suffix_lower):
                event.acceptProposedAction()
                return
        event.ignore()

    def _dll_drag_enter_event(self, event):
        self._base_drag_enter_event(event, ".dll")

    def _wav_drag_enter_event(self, event):
        self._base_drag_enter_event(event, ".wav")

    def _dll_drop_event(self, event):
        if event.mimeData().hasUrls():
            file_path = event.mimeData().urls()[0].toLocalFile()
            if file_path.lower().endswith(".dll"):
                self.dll_path_entry.setText(file_path)
                event.acceptProposedAction()
                return
        event.ignore()

    def _wav_drop_event(self, event):
        if event.mimeData().hasUrls():
            file_path = event.mimeData().urls()[0].toLocalFile()
            if file_path.lower().endswith(".wav"):
                self.new_wav_path_entry.setText(file_path)
                event.acceptProposedAction()
                return
        event.ignore()

    def _auto_detect_dll_path(self):
        if getattr(self, "_auto_detect_running", False):
            return
        self._auto_detect_running = True
        self.log_signal.emit("info", "开始自动检测微信资源文件。")
        self.status_bar.showMessage("正在自动检测微信资源文件...")
        self.auto_detect_dll_button.setEnabled(False)

        program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:/Program Files (x86)")
        program_files = os.environ.get("ProgramFiles", r"C:/Program Files")
        user_home = Path(os.path.expanduser("~"))
        self.detected_dll_candidates = []

        base_paths_to_check = [
            Path(program_files_x86) / "Tencent" / "WeChat",
            Path(program_files) / "Tencent" / "WeChat",
            Path(program_files) / "Tencent" / "Weixin",
            user_home / "AppData" / "Local" / "Programs" / "WeChat",
            user_home / "AppData" / "Roaming" / "Tencent" / "WeChat",
        ]

        def remember(path):
            if path and path not in self.detected_dll_candidates:
                self.detected_dll_candidates.append(path)
                self.log_signal.emit("success", f"发现资源文件候选：{path}")

        def find_dll_in_tree(base_dir: Path) -> str | None:
            try:
                self.log_signal.emit("info", f"扫描目录：{base_dir}")
                if not base_dir.exists():
                    self.log_signal.emit("info", f"目录不存在：{base_dir}")
                    return None
                max_depth = 3
                queue = [(base_dir, 0)]
                while queue:
                    current_dir, depth = queue.pop(0)
                    try:
                        for child in current_dir.iterdir():
                            if child.is_file() and child.name in ("WeChatResource.dll", "Weixin.dll"):
                                found = str(child)
                                remember(found)
                                return found
                            if child.is_dir() and depth < max_depth:
                                queue.append((child, depth + 1))
                    except PermissionError:
                        self.log_signal.emit("warning", f"无权限访问目录：{current_dir}")
                        continue
            except Exception as exc:
                self.log_signal.emit("warning", f"扫描目录失败：{base_dir}，原因：{exc}")
                return None
            return None

        def resolve_shortcut_target(lnk_path: str) -> str | None:
            try:
                import win32com.client
                shell = win32com.client.Dispatch("WScript.Shell")
                shortcut = shell.CreateShortcut(lnk_path)
                target = shortcut.TargetPath
                if target:
                    self.log_signal.emit("info", f"快捷方式目标：{target}")
                return target
            except Exception:
                pass
            try:
                cmd = [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"(New-Object -COM WScript.Shell).CreateShortcut('{lnk_path}').TargetPath",
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
                if proc.returncode == 0:
                    target = proc.stdout.strip()
                    if target:
                        self.log_signal.emit("info", f"快捷方式目标：{target}")
                    return target if target else None
            except Exception as exc:
                self.log_signal.emit("warning", f"解析快捷方式失败：{lnk_path}，原因：{exc}")
            return None

        def search_from_exe_folder(exe_path: str) -> str | None:
            try:
                exe = Path(exe_path)
                base = exe.parent
                self.log_signal.emit("info", f"从微信程序目录探测：{base}")
                direct_old = base / "WeChatResource.dll"
                direct_new = base / "Weixin.dll"
                if direct_old.exists():
                    remember(str(direct_old))
                    return str(direct_old)
                if direct_new.exists():
                    remember(str(direct_new))
                    return str(direct_new)
                version_like = []
                for d in base.iterdir():
                    if d.is_dir() and re.match(r"^\[?\d+(?:\.\d+){1,4}\]?$", d.name.strip()):
                        version_like.append(d)
                for version_dir in version_like:
                    found = find_dll_in_tree(version_dir)
                    if found:
                        return found
                return find_dll_in_tree(base)
            except Exception as exc:
                self.log_signal.emit("warning", f"从程序目录探测失败：{exc}")
                return None

        found_dll_path = None

        try:
            self.log_signal.emit("info", "尝试读取注册表：HKEY_CURRENT_USER\\Software\\Tencent\\Weixin")
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Tencent\Weixin") as key:
                install_path, _ = winreg.QueryValueEx(key, "InstallPath")
                if install_path:
                    self.log_signal.emit("info", f"注册表安装路径：{install_path}")
                    found_dll_path = find_dll_in_tree(Path(install_path))
        except Exception as exc:
            self.log_signal.emit("warning", f"注册表探测未命中：{exc}")

        if not found_dll_path:
            self.log_signal.emit("info", "开始扫描常见安装目录。")
            for base in base_paths_to_check:
                found_dll_path = find_dll_in_tree(base)
                if found_dll_path:
                    break

        if not found_dll_path:
            self.log_signal.emit("info", "开始解析桌面微信快捷方式。")
            desktop_candidates = [
                user_home / "Desktop",
                Path(os.environ.get("Public", r"C:/Users/Public")) / "Desktop",
            ]
            lnk_paths = []
            for desktop in desktop_candidates:
                try:
                    if desktop.exists():
                        for p in desktop.glob("*.lnk"):
                            name = p.name.lower()
                            if "wechat" in name or "微信" in name:
                                self.log_signal.emit("info", f"发现微信快捷方式：{p}")
                                lnk_paths.append(p)
                except Exception as exc:
                    self.log_signal.emit("warning", f"读取桌面快捷方式失败：{desktop}，原因：{exc}")

            for lnk in lnk_paths:
                target = resolve_shortcut_target(str(lnk))
                if target and os.path.exists(target):
                    found_dll_path = search_from_exe_folder(target)
                    if found_dll_path:
                        break

        self.auto_detect_dll_button.setEnabled(True)
        self._auto_detect_running = False
        if found_dll_path:
            self.dll_path_entry.setText(found_dll_path)
            self.log_signal.emit("success", "自动检测微信资源文件成功。")
            self.status_bar.showMessage("自动检测成功。", 3000)
            self._show_success("🔎 自动检测成功", "已找到微信资源文件。")
        else:
            self.log_signal.emit("warning", "自动检测未找到微信资源文件，请手动选择。")
            self.status_bar.showMessage("自动检测失败。", 3000)
            self._show_warning("🔎 自动检测失败", "未能定位微信资源文件，请手动选择。")

    def _auto_detect_dll_path_if_empty(self):
        if self.dll_path_entry.text().strip():
            self.log_signal.emit("info", "资源文件路径已存在，跳过启动自动检测。")
            return
        self._auto_detect_dll_path()

    def _track_worker(self, worker):
        """持有后台线程引用直到线程真正结束，避免线程还在运行时被垃圾回收导致程序崩溃。"""
        self._active_workers.add(worker)
        worker.finished.connect(lambda w=worker: self._active_workers.discard(w))
        return worker

    def _start_silent_extract_thread(self):
        self.progress_bar.setVisible(True)
        self.log_signal.emit("info", f"开始后台提取资源信息：{os.path.basename(self.dll_path)}")
        worker = legacy.ExtractThread(self.dll_path, self)
        worker.extract_finished.connect(lambda resource_info, w=worker: self._on_silent_extract_finished(resource_info, w.dll_path))
        worker.log_signal.connect(self.log_signal.emit)
        self.extract_worker = self._track_worker(worker)
        self.extract_worker.start()

    def _start_weixin_silent_scan(self):
        self.progress_bar.setVisible(True)
        self.log_signal.emit("info", f"开始后台扫描微信 4.x 内嵌音频：{os.path.basename(self.dll_path)}")
        worker = legacy.WeixinScanThread(self.dll_path, self)
        worker.scan_finished.connect(lambda sound_entries, w=worker: self._on_weixin_scan_finished(sound_entries, w.dll_path))
        worker.log_signal.connect(self.log_signal.emit)
        self.weixin_scan_worker = self._track_worker(worker)
        self.weixin_scan_worker.start()

    def _on_silent_extract_finished(self, resource_info, dll_path=None):
        if dll_path is not None and dll_path != self.dll_path:
            return  # 用户已经换了别的资源文件，丢弃过期结果
        self.resource_info = resource_info
        self.progress_bar.setVisible(False)
        self._update_button_states()
        if resource_info:
            self.log_signal.emit("success", "旧版微信资源信息已加载。")
            self._show_success("资源分析完成", "旧版微信资源信息已加载。")
        else:
            self.log_signal.emit("error", "未能加载旧版微信资源信息。")
            self._show_error("资源分析失败", "未能加载资源信息。")

    def _on_weixin_scan_finished(self, sound_entries, dll_path=None):
        if dll_path is not None and dll_path != self.dll_path:
            return  # 用户已经换了别的资源文件，丢弃过期结果
        self.weixin_sound_entries = sound_entries if isinstance(sound_entries, dict) else {}
        self._backup_weixin_default_sounds()
        self.progress_bar.setVisible(False)
        self._update_button_states()
        if self.weixin_sound_entries:
            located = []
            for target, entry in self.weixin_sound_entries.items():
                located.append(f"{SOUND_TYPE_LABELS.get(target, target)} Sound {entry.get('index')} 0x{entry.get('length', 0):08X}")
            self.log_signal.emit("success", "微信 4.x 声音定位完成：" + "；".join(located))
            self._show_success("扫描完成", "新版微信内置音频已定位。")
        else:
            self.log_signal.emit("error", "未找到微信 4.x 可替换声音。")
            self._show_error("扫描失败", "未找到可替换声音。")

    def _backup_weixin_default_sounds(self):
        if not self.dll_path or os.path.basename(self.dll_path).lower() != "weixin.dll":
            return
        if not self.weixin_sound_entries:
            return
        pending = []
        for target, entry in self.weixin_sound_entries.items():
            file_name = WEIXIN_SOUND_TARGETS.get(target, {}).get("default_file", f"Default_{target}.wav")
            backup_path = self.default_backup_dir / file_name
            if backup_path.exists():
                self.log_signal.emit("info", f"{SOUND_TYPE_LABELS.get(target, target)} 默认备份已存在：{backup_path}")
                continue

            offset = int(entry.get("data_offset", 0))
            length = int(entry.get("length", 0))
            if offset <= 0 or length <= 0:
                self.log_signal.emit("warning", f"{SOUND_TYPE_LABELS.get(target, target)} 默认备份跳过：资源边界异常。")
                continue
            pending.append((target, backup_path, offset, length))
        if not pending:
            return

        # 只按偏移读取需要的那两段声音数据，不再把整个 Weixin.dll 读进内存（避免界面卡顿）。
        try:
            with open(self.dll_path, "rb") as source_file:
                file_size = os.fstat(source_file.fileno()).st_size
                for target, backup_path, offset, length in pending:
                    label = SOUND_TYPE_LABELS.get(target, target)
                    if offset + length > file_size:
                        self.log_signal.emit("warning", f"{label} 默认备份跳过：资源边界异常。")
                        continue
                    source_file.seek(offset)
                    wav_data = source_file.read(length)
                    if not legacy.parse_wav_info(wav_data)["ok"]:
                        self.log_signal.emit("warning", f"{label} 默认备份跳过：不是有效 WAV。")
                        continue
                    try:
                        backup_path.write_bytes(wav_data)
                        self.log_signal.emit("success", f"已备份 {label} 默认声音：{backup_path}，大小 0x{length:08X}")
                    except Exception as exc:
                        self.log_signal.emit("warning", f"{label} 默认备份写入失败：{exc}")
        except Exception as exc:
            self.log_signal.emit("warning", f"默认声音备份失败，无法读取 Weixin.dll：{exc}")

    def _start_replace_thread(self):
        self._start_replace_with_wav(self.new_wav_path)

    def _start_replace_with_wav(self, wav_path):
        if legacy.check_wechat_running(self):
            self._show_fluent_message("🚫 操作被阻止", "检测到微信正在运行，请先完全关闭微信。", "error")
            return
        if not wav_path or not os.path.exists(wav_path):
            self._show_fluent_message("⚠ 缺少 WAV 文件", "请先选择有效的 WAV 文件。", "warning")
            return
        base = os.path.basename(self.dll_path).lower() if self.dll_path else ""
        if base == "weixin.dll":
            entry = self._get_selected_weixin_sound_entry()
            if not entry:
                self._show_fluent_message("⚠ 资源未定位", f"未定位到 {self._get_selected_sound_target_label()}。", "warning")
                return
            worker = legacy.WeixinReplaceThread(self.dll_path, entry, wav_path, self, self._get_selected_sound_target_label())
        else:
            if self._get_selected_sound_target() == "call_ring":
                self._show_fluent_message("📞 暂不支持", "旧版微信仅支持新消息通知。", "warning")
                return
            if not self.resource_info:
                self._show_fluent_message("⚠ 资源未加载", "资源信息尚未加载。", "warning")
                return
            worker = legacy.ReplaceThread(self.dll_path, self.resource_info, wav_path, self)
        self.progress_bar.setVisible(True)
        self.replace_button.setEnabled(False)
        worker.replace_finished.connect(self._on_replace_finished)
        worker.log_signal.connect(self.log_signal.emit)
        self.replace_worker = self._track_worker(worker)
        self.replace_worker.start()

    def _on_replace_finished(self, success):
        self.progress_bar.setVisible(False)
        self._update_button_states()
        if success:
            self._show_success("替换成功", "请重启微信生效。")
        else:
            self._show_error("替换失败", "请查看操作日志。")

    def _restore_default_sound(self):
        target_label = self._get_selected_sound_target_label()
        default_path = self._get_default_sound_path()
        if not os.path.exists(default_path):
            self._show_fluent_message(
                "⚠ 默认备份缺失",
                f"未找到 {target_label} 的默认备份文件。\n请先选择微信 4.x 的 Weixin.dll 完成自动扫描，程序会自动备份默认声音。",
                "warning",
            )
            return
        self.log_signal.emit("info", f"准备使用默认备份恢复 {target_label}：{default_path}")
        # 直接用默认备份作为替换源，不改动“新的 WAV 文件”输入框，避免被阻止时输入框和内部状态不一致。
        self._start_replace_with_wav(default_path)

    def _play_new_wav(self):
        if self.new_wav_path and os.path.exists(self.new_wav_path):
            self._start_play_sound_thread(self.new_wav_path)
        else:
            self._show_fluent_message("⚠ 播放失败", "请先选择有效的 WAV 文件。", "warning")

    def _start_play_sound_thread(self, file_path):
        self._playback_token += 1
        token = self._playback_token
        self.play_new_wav_button.setEnabled(False)
        worker = legacy.SoundPlayerThread(file_path, self)
        worker.playback_finished.connect(lambda played_path, ok, t=token: self._on_sound_playback_finished(played_path, ok, t))
        worker.log_signal.connect(self.log_signal.emit)
        self.sound_player_thread = self._track_worker(worker)
        self.sound_player_thread.start()

    def _on_sound_playback_finished(self, file_path, success, token=None):
        if token is not None and token != self._playback_token:
            return  # 已经有更新的试听请求，旧播放被顶掉时不再提示“播放失败”
        self.play_new_wav_button.setEnabled(True)
        self._show_success("播放完成", os.path.basename(file_path)) if success else self._show_error("播放失败", os.path.basename(file_path))

    def _fetch_online_ringtones(self, page=None, force=False):
        if page is None:
            page = self.current_online_page
        page = max(1, page)
        self.current_online_page = page
        sound_type = self._get_online_sound_target()
        sort_by = self.current_sort_by_map.get(self.sort_by_combo.currentText(), "upload_date")
        sort_order = self.current_sort_order_map.get(self.sort_order_combo.currentText(), "desc")
        key = (sound_type, page, sort_by, sort_order)
        self.last_online_fetch_key = key
        if not force and key in self.online_ringtone_cache:
            ringtones, pagination = self.online_ringtone_cache[key]
            self._on_online_ringtones_fetched(ringtones, pagination)
            return
        self._clear_online_list()
        self.online_list_grid_layout.addWidget(BodyLabel("正在加载铃声列表..."), 0, 0, 1, 2)
        self.refresh_online_button.setEnabled(False)
        worker = legacy.OnlineRingtoneFetchThread(page, sort_by, sort_order, sound_type, parent_app=self)
        worker.request_key = key
        worker.fetch_finished.connect(lambda ringtones, pagination, w=worker: self._on_online_fetch_result(w, ringtones, pagination))
        worker.log_signal.connect(self.log_signal.emit)
        self.online_fetch_worker = self._track_worker(worker)
        self.online_fetch_worker.start()

    def _on_online_fetch_result(self, worker, ringtones, pagination_info):
        # 快速切换排序/翻页时先发出的请求可能后返回，过期结果直接丢弃，避免列表和缓存错位
        if getattr(worker, "request_key", None) != self.last_online_fetch_key:
            return
        self._on_online_ringtones_fetched(ringtones, pagination_info)

    def _clear_online_list(self):
        while self.online_list_grid_layout.count():
            item = self.online_list_grid_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def _on_online_ringtones_fetched(self, ringtones, pagination_info):
        if self.last_online_fetch_key and not pagination_info.get("error"):
            self.online_ringtone_cache[self.last_online_fetch_key] = (ringtones, pagination_info.copy())
        self._clear_online_list()
        if pagination_info.get("error"):
            self.online_list_grid_layout.addWidget(BodyLabel(f"加载失败：{pagination_info.get('error')}"), 0, 0, 1, 2)
        elif not ringtones:
            self.online_list_grid_layout.addWidget(BodyLabel("没有找到符合条件的在线铃声。"), 0, 0, 1, 2)
        else:
            for index, ringtone in enumerate(ringtones):
                card = RingtoneCard(ringtone)
                card.playRequested.connect(self._play_online_ringtone)
                card.applyRequested.connect(self._download_and_apply_online_ringtone)
                card.likeRequested.connect(self._like_online_ringtone)
                self.online_list_grid_layout.addWidget(card, index // 2, index % 2)
        if not pagination_info.get("error"):
            self.current_online_page = pagination_info.get("page", 1)
            self.total_online_pages = pagination_info.get("total_pages", 1)
        self.page_info_label.setText(f"页码：{self.current_online_page}/{self.total_online_pages}")
        self.prev_page_button.setEnabled(self.current_online_page > 1)
        self.next_page_button.setEnabled(self.current_online_page < self.total_online_pages)
        self.refresh_online_button.setEnabled(True)

    def _play_online_ringtone(self, ringtone_data):
        url = ringtone_data.get("full_filepath")
        title = ringtone_data.get("title", "在线铃声")
        if not url:
            self._show_error("播放失败", "文件地址无效。")
            return
        worker = legacy.OnlineRingtoneDownloadThread(url, title, is_for_playback=True, parent_app=self)
        worker.download_finished.connect(self._on_temp_ringtone_for_playback_downloaded)
        worker.log_signal.connect(self.log_signal.emit)
        self.temp_download_worker = self._track_worker(worker)
        self.temp_download_worker.start()

    def _on_temp_ringtone_for_playback_downloaded(self, temp_file_path, title, success):
        if success and temp_file_path:
            self._start_play_sound_thread(temp_file_path)
        else:
            self._show_error("试听失败", title)

    def _download_and_apply_online_ringtone(self, ringtone_data):
        url = ringtone_data.get("full_filepath")
        title = ringtone_data.get("title", "在线铃声")
        sound_type = ringtone_data.get("sound_type", "notify")
        if not url:
            self._show_error("下载失败", "文件地址无效。")
            return
        worker = legacy.OnlineRingtoneDownloadThread(url, title, is_for_playback=False, parent_app=self)
        # 把铃声类型随本次下载绑定，连续点多个“应用”时不会串到别的铃声上
        worker.download_finished_for_apply.connect(
            lambda temp_file_path, original_title, st=sound_type: self._on_online_ringtone_downloaded(temp_file_path, original_title, st)
        )
        worker.log_signal.connect(self.log_signal.emit)
        self.apply_download_worker = self._track_worker(worker)
        self.apply_download_worker.start()

    def _on_online_ringtone_downloaded(self, temp_file_path, original_title, sound_type="notify"):
        if temp_file_path and os.path.exists(temp_file_path):
            sound_type = sound_type or "notify"
            self.local_target_switcher.setCurrentItem(sound_type)
            self._set_local_sound_target(sound_type)
            self.new_wav_path_entry.setText(temp_file_path)
            self.stackedWidget.setCurrentWidget(self.local_page)
            self._show_success("已设置替换文件", f"{original_title} 已设置到本地替换页。")
        else:
            self._show_error("下载失败", original_title)

    def _like_online_ringtone(self, ringtone_id):
        if not ringtone_id:
            return
        worker = legacy.OnlineLikeRingtoneThread(ringtone_id, parent_app=self)
        worker.like_update_finished.connect(self.online_ringtone_like_updated_signal.emit)
        worker.log_signal.connect(self.log_signal.emit)
        self.like_worker = self._track_worker(worker)
        self.like_worker.start()

    def _on_online_ringtone_like_updated(self, ringtone_id, new_like_count, is_liked):
        legacy.record_ringtone_like(ringtone_id, is_liked)
        self._fetch_online_ringtones(page=self.current_online_page, force=True)

    def _start_runtime_timer(self):
        self.runtime_status_timer = QTimer(self)
        self.runtime_status_timer.setInterval(2500)
        self.runtime_status_timer.timeout.connect(self._refresh_runtime_status_indicators)
        self.runtime_status_timer.start()
        self._refresh_runtime_status_indicators()

    def _refresh_runtime_status_indicators(self):
        wechat_running = legacy.is_wechat_running_quiet()
        admin = legacy.is_admin_quiet()
        dll_exists = bool(self.dll_path and os.path.exists(self.dll_path))
        occupied = legacy.is_file_occupied_quiet(self.dll_path) if dll_exists else False
        for wechat_label, file_label, admin_label in self.runtime_status_groups:
            wechat_label.set_status("ok" if not wechat_running else "bad", "微信已关" if not wechat_running else "微信运行中")
            file_label.set_status("unknown" if not dll_exists else ("ok" if not occupied else "bad"), "未选文件" if not dll_exists else ("文件空闲" if not occupied else "文件占用"))
            admin_label.set_status("ok" if admin else "bad", "管理员" if admin else "非管理员")


def main():
    if platform.system() == "Windows":
        try:
            is_admin = ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            is_admin = False

        if not is_admin:
            try:
                # 打包后 sys.argv[0] 就是 exe 本身，不需要再作为参数传一遍
                script_and_args = subprocess.list2cmdline(sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv)
                ret = ctypes.windll.shell32.ShellExecuteW(
                    None,
                    "runas",
                    sys.executable,
                    script_and_args,
                    None,
                    1,
                )
                if ret > 32:
                    sys.exit(0)
                app_for_error = QApplication.instance() or QApplication(sys.argv)
                box = MessageBox("权限错误", f"无法获取管理员权限，错误码：{ret}。请手动以管理员身份运行。")
                box.cancelButton.hide()
                box.yesButton.setText("知道了")
                box.exec()
                sys.exit(1)
            except Exception as exc:
                app_for_error = QApplication.instance() or QApplication(sys.argv)
                box = MessageBox("错误", f"尝试提升权限时出错：{exc}\n请手动以管理员身份运行。")
                box.cancelButton.hide()
                box.yesButton.setText("知道了")
                box.exec()
                sys.exit(1)

    app = QApplication.instance() or QApplication(sys.argv)
    setTheme(Theme.LIGHT)
    app.setApplicationName("WeChatSoundChangerFluent")
    app.setApplicationVersion(APP_VERSION)
    if not legacy.handle_update_check(app):
        sys.exit(1)
    window = FluentSoundEditor()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
