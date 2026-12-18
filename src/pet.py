# -*- coding: utf-8 -*-
"""
照顧員桌寵（PyQt6）
============================
從 ZanyZebra 的 Little-Remielle 打包版反編譯還原的開源實現。

注意：原版使用 PyQt5（Qt 5.15.2），在較新的 Windows 11 上會出現
"無法初始化 Qt 平臺外掛" 而無法啟動；本版改用 PyQt6（Qt 6），相容新系統。

執行方式：
    pip install PyQt6
    python src/pet.py

互動：
    左鍵拖拽  = 移動位置
    左鍵單擊  = 隨機表情互動（2 秒後恢復）
    左鍵雙擊  = 切換待機與自選動作
    滑鼠滾輪  = 縮放（0.5x ~ 2x）
    右鍵選單  = 聊天 / 定時提醒 / 設定（配色／雙擊動作／稱呼／開機自啟／輸入計數／剪貼簿轉譯／重置位置大小） / 退出

AI 聊天：
    在程式目錄 config/ai_config.json 中填入 AI api_key，
    右鍵選單點"和照顧員聊天"即可開聊；收到回覆時桌寵右上方會彈出短氣泡，
    點氣泡可開啟完整聊天視窗。

模組結構：
    src/constants.py        常量配置（GIF 列表、AI 配置模板）
    src/ai.py               AI 後臺請求執行緒 + 訊息歷史裁剪
    src/ai_tools.py         AI 工具註冊處（預留，目前為空）
    src/chat.py             AI 聊天（短氣泡 + 聊天視窗）
    src/alarm.py            定時提醒（鬧鐘 + 倒計時）
    src/clipboard_hex.py    剪貼簿網址／十六進制自動轉譯監聽器
    src/settings_window.py  桌寵設定面板（主題配色 + 原右鍵設定項）
    src/pet.py              桌寵主視窗（本檔案）
"""

import glob
import json
import os
import random
import sys

import time
import traceback

if sys.platform.startswith("win"):
    import winreg
from PyQt6.QtCore import QObject, QPoint, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QMovie, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QLabel, QMenu, QMessageBox, QWidget

from ai import AIWorker, trim_history
from alarm import AlarmManager, AlarmPopup, AlarmWindow
from chat import AIChatWindow, SpeechBubble
from clipboard_hex import ClipboardHexWatcher
from dialogs import show_topmost_message
from constants import (
    AI_CONFIG_FILE,
    AI_CONFIG_EXAMPLE_FILE,
    AI_CONFIG_TEMPLATE,
    CLICK_REACTION_OPTIONS,
    GENDER_ADDRESS,
    GENDER_FILE,
    GIF_NAMES,
)

# [AI-NOTE][功能區塊] 匿名輸入計數與全域監聽模組：只計算鍵盤／滑鼠按下次數（不記錄按鍵內容或座標），滿 50 次觸發插圖獎勵
INPUTS_PER_ILLUSTRATION = 50


def advance_input_count(count, threshold=INPUTS_PER_ILLUSTRATION):
    """增加一次匿名輸入事件，達到門檻時重設本輪計數。"""
    count += 1
    if count >= threshold:
        return 0, True
    return count, False


class InputEventBridge(QObject):
    input_detected = pyqtSignal()


class InputMonitor:
    """只計算鍵盤與滑鼠按下事件，不讀取或保存事件內容。"""

    def __init__(self, event_bridge):
        self._event_bridge = event_bridge
        self._keyboard_listener = None
        self._mouse_listener = None

    def start(self):
        if self._keyboard_listener is not None or self._mouse_listener is not None:
            return True
        try:
            from pynput import keyboard, mouse

            self._keyboard_listener = keyboard.Listener(on_press=self._on_key_press)
            self._mouse_listener = mouse.Listener(on_click=self._on_mouse_click)
            self._keyboard_listener.start()
            self._mouse_listener.start()
            return True
        except Exception:
            self.stop()
            return False

    def _on_key_press(self, _key):
        self._event_bridge.input_detected.emit()

    def _on_mouse_click(self, _x, _y, _button, pressed):
        if pressed:
            self._event_bridge.input_detected.emit()

    def stop(self):
        for listener in (self._keyboard_listener, self._mouse_listener):
            if listener is not None:
                try:
                    listener.stop()
                except Exception:
                    pass
            self._keyboard_listener = None
            self._mouse_listener = None


# [AI-NOTE][功能區塊] 思考／驚訝符號底色徽章與計數膠囊（CounterStrip）：定義符號底色區域並以透明容器＋圓角 QLabel 同步主題配色
# 觸發 思考(2) / 驚訝(4) 時，在「?」與「!!」符號後方畫上與對話框同步的圓角底色
# 格式: (x, y, w, h, 圓角半徑)，座標對應 400x400 原圖
# （若你偏好「整隻角色背後」都有底色，把兩組都改成 (70, 30, 260, 345, 24) 即可）
GIF_BG_BADGES = {
    2: (265, 57, 68, 24, 12),  # 思考.gif 的橫排「....」後方
    4: (274, 60, 42, 78, 12),  # 驚訝.gif 的「!」後方
}


class CounterStrip(QWidget):
    """人物下方的輸入計數膠囊（外層透明 + 內層圓角 QLabel，確保底色與換色正常顯示）"""

    def __init__(
        self,
        bg_color="#ffffff",
        border_color="#cccccc",
        text_color="#000000",
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._label = QLabel("0", self)
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.apply_colors(bg_color, border_color, text_color)

    def text(self):
        return self._label.text()

    def setText(self, text):
        self._label.setText(str(text))
        self._sync_size()

    def apply_colors(self, bg_color, border_color, text_color):
        self._label.setStyleSheet(
            f"background: {bg_color}; color: {text_color};"
            f"border: 1px solid {border_color}; border-radius: 10px;"
            "padding: 2px 10px; font-size: 12px;"
        )
        self._sync_size()

    def _sync_size(self):
        self._label.adjustSize()
        w = max(44, self._label.width())
        h = max(24, self._label.height())
        self._label.setFixedSize(w, h)
        self._label.move(0, 0)
        self.setFixedSize(w, h)


# [AI-NOTE][功能區塊] 桌寵主視窗（DesktopPet）：初始化資源／設定路徑、透明置頂視窗、計數膠囊、鬧鐘與剪貼簿監聽器及預設 GIF 播放
class DesktopPet(QLabel):
    """桌寵主視窗：一個置頂透明、播放 GIF 的 QLabel"""

    def __init__(self):
        super().__init__()
        if getattr(sys, "frozen", False):
            self._resource_path = sys._MEIPASS
            self._data_dir = os.path.dirname(sys.executable)
        else:
            self._resource_path = os.path.dirname(
                os.path.dirname(os.path.abspath(__file__))
            )
            self._data_dir = self._resource_path
        self._asset_path = os.path.join(self._resource_path, "assets")
        self._config_dir = os.path.join(self._data_dir, "config")
        os.makedirs(self._config_dir, exist_ok=True)
        self._error_log_path = os.path.join(self._data_dir, "error.txt")

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self.gif_files = [
            os.path.join(self._asset_path, "gif", name) for name in GIF_NAMES
        ]
        self.current_gif_index = 0
        self.config_file = os.path.join(self._config_dir, "offsets.json")
        self.offsets = self.load_offsets()
        self.settings_file = os.path.join(self._config_dir, "settings.json")
        self.clipboard_hex_enabled = False
        self.bubble_bg_color = "#ffffff"
        self.bubble_border_color = "#cccccc"
        self.bubble_text_color = "#000000"
        self.load_settings()
        self.gender_file = os.path.join(self._config_dir, GENDER_FILE)
        self.gender = self._load_gender()
        self.scale_factor = 1.0
        self.original_size = None
        self.drag_position = QPoint()
        self.press_position = QPoint()
        self.is_dragging = False
        self.pre_drag_gif_index = 0
        self.drag_threshold = 5
        self.click_recovery_timer = QTimer(self)
        self.click_recovery_timer.setSingleShot(True)
        self.click_recovery_timer.timeout.connect(self.recover_from_click)
        self.single_click_timer = QTimer(self)
        self.single_click_timer.setSingleShot(True)
        self.single_click_timer.timeout.connect(self._handle_single_click)
        self.input_count = 0
        self._input_event_bridge = InputEventBridge(self)
        self._input_event_bridge.input_detected.connect(self.record_input_event)
        self._input_monitor = InputMonitor(self._input_event_bridge)
        self._input_monitor_available = self._input_monitor.start()
        self._input_monitor_enabled = self._input_monitor_available
        self._input_counter_strip = CounterStrip(
            self.bubble_bg_color, self.bubble_border_color, self.bubble_text_color
        )
        self._input_reward_popup = None
        self._input_illustration_active = False
        self._input_illustration_previous_gif = 0
        self._input_illustration_timer = QTimer(self)
        self._input_illustration_timer.setSingleShot(True)
        self._input_illustration_timer.timeout.connect(self._finish_input_illustration)
        self._busy_thinking = False
        self.click_reaction_options = CLICK_REACTION_OPTIONS
        self.double_click_index = getattr(self, "_saved_double_click", 0)
        self._double_click_on = False
        self._suppress_next_release = False
        self.ai_config = self.load_ai_config()
        self._base_prompt = str(self.ai_config.get("system_prompt", ""))
        self.chat_window = None
        self._bubble = None
        self.alarm_window = None
        if not (0 <= self.double_click_index < len(self.gif_files)):
            self.double_click_index = 0
        self.settings_window = None
        self.alarm_manager = AlarmManager(self)
        self._clipboard_watcher = ClipboardHexWatcher(self)
        self._clipboard_watcher.decoded_ready.connect(self._on_clipboard_hex_decoded)
        if self.clipboard_hex_enabled:
            self._clipboard_watcher.start()
        self.movie = QMovie(self.gif_files[self.current_gif_index])
        self.movie.frameChanged.connect(self.update_frame)
        self.setMovie(self.movie)
        self.movie.start()
        self.adjustSize()
        self.scale_factor = getattr(self, "_saved_scale", 1.0)
        self.update_frame(self.movie.currentFrameNumber())
        self.move_to_corner()
        self._refresh_input_counter_strip()

    def _refresh_input_counter_strip(self):
        self._input_counter_strip.setText(str(self.input_count))
        pet_pos = self.pos()
        strip_x = pet_pos.x() + (self.width() - self._input_counter_strip.width()) // 2
        # 人物腳底約在畫布 82% 處，放在 85% 剛好緊貼腳下
        strip_y = pet_pos.y() + int(self.height() * 0.85)
        self._input_counter_strip.move(strip_x, strip_y)
        if not (hasattr(self._input_counter_strip, "isVisible") and self._input_counter_strip.isVisible()):
            self._input_counter_strip.show()

    # [AI-NOTE][功能區塊] 輸入計數與 50 次插圖獎勵流程：累計次數、刷新計數膠囊、達門檻切端茶 GIF 並在桌寵頭頂顯示插圖 5 秒
    def record_input_event(self):
        """只增加輸入次數，不接觸鍵值、滑鼠座標或按鍵種類。"""
        self.input_count, reward_due = advance_input_count(self.input_count)
        self._refresh_input_counter_strip()
        if reward_due:
            self.show_input_illustration()

    def show_input_illustration(self):
        """每 50 次輸入播放端茶動作並從 pics 隨機顯示一張插圖。"""
        pics_dir = os.path.join(self._asset_path, "pics")
        image_paths = glob.glob(os.path.join(pics_dir, "*.png"))
        if not image_paths:
            return
        pixmap = QPixmap(random.choice(image_paths))
        if pixmap.isNull():
            return
        if not self._input_illustration_active:
            self._input_illustration_previous_gif = self.current_gif_index
            self._input_illustration_active = True
        self.switch_to_gif(3)
        self._input_illustration_timer.start(5000)
        popup = QLabel()
        popup.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        popup._source_pixmap = pixmap
        self._input_reward_popup = popup
        self._refresh_input_illustration_popup()
        popup.show()
        QTimer.singleShot(5000, popup.close)

    def _refresh_input_illustration_popup(self):
        popup = self._input_reward_popup
        if popup is None:
            return

        target_size = max(1, round(240 * self.scale_factor))
        popup.setPixmap(
            popup._source_pixmap.scaled(
                target_size,
                target_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        popup.adjustSize()
        self._position_input_illustration_popup()

    def _position_input_illustration_popup(self):
        popup = self._input_reward_popup
        if popup is None:
            return

        pet_pos = self.pos()
        popup_width = popup.width()
        popup_height = popup.height()
        x = pet_pos.x() + (self.width() - popup_width) // 2
        y = pet_pos.y() - popup_height - 8

        screen_left, screen_top, screen_right, screen_bottom = (
            self._get_current_screen_bounds()
        )
        x = max(screen_left + 8, min(x, screen_right - popup_width - 7))
        y = max(screen_top + 8, min(y, screen_bottom - popup_height - 7))
        popup.move(x, y)

    def _finish_input_illustration(self):
        self._input_illustration_active = False
        if self._busy_thinking or self.current_gif_index != 3:
            return
        self.switch_to_gif(self._input_illustration_previous_gif)

    def toggle_input_monitoring(self, enabled):
        """切換本機輸入計數；停用時停止全域事件監聽。"""
        if enabled:
            self._input_monitor_available = self._input_monitor.start()
            self._input_monitor_enabled = self._input_monitor_available
        else:
            self._input_monitor.stop()
            self._input_monitor_enabled = False
        self._refresh_input_counter_strip()

    def moveEvent(self, event):
        super().moveEvent(event)
        self._refresh_input_counter_strip()
        self._position_input_illustration_popup()

    # [AI-NOTE][功能區塊] 座標偏移與個人設定持久化：讀寫 config/offsets.json 與 config/settings.json（位置、縮放、雙擊動作、剪貼簿轉譯與主題配色）
    def load_offsets(self):
        """載入座標配置（每個 GIF 的繪製偏移）"""
        if os.path.exists(self.config_file):
            with open(self.config_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {name: {"x": 0, "y": 0} for name in GIF_NAMES}

    def load_settings(self):
        """載入上次儲存的位置和大小"""
        if os.path.exists(self.settings_file):
            with open(self.settings_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._saved_pos = QPoint(data.get("x", 0), data.get("y", 0))
            self._saved_scale = data.get("scale", 1)
            self._saved_double_click = int(data.get("double_click", 0))
            self.clipboard_hex_enabled = bool(data.get("clipboard_hex_enabled", False))
            self.bubble_bg_color = str(data.get("bubble_bg_color", "#ffffff"))
            self.bubble_border_color = str(data.get("bubble_border_color", "#cccccc"))
            self.bubble_text_color = str(data.get("bubble_text_color", "#000000"))
        self._autostart = self._check_autostart()

    def save_settings(self):
        """儲存當前位置和大小"""
        pos = self.pos()
        data = {
            "x": pos.x(),
            "y": pos.y(),
            "scale": self.scale_factor,
            "double_click": self.double_click_index,
            "clipboard_hex_enabled": self.clipboard_hex_enabled,
            "bubble_bg_color": self.bubble_bg_color,
            "bubble_border_color": self.bubble_border_color,
            "bubble_text_color": self.bubble_text_color,
        }
        with open(self.settings_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # [AI-NOTE][功能區塊] Windows 開機自啟管理：讀寫登錄檔 HKCU\...\Run 的「照顧員AI助理」鍵值
    def _check_autostart(self):
        """檢查是否已設定開機自啟"""
        if not sys.platform.startswith("win"):
            return False
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_READ,
            ) as key:
                value, _ = winreg.QueryValueEx(key, "照顧員AI助理")
                exe = value.strip().strip('"')
                return os.path.exists(exe)
        except OSError:
            return False

    def _set_autostart(self, enable):
        """設定或取消開機自啟（登錄檔 Run 鍵）"""
        if not sys.platform.startswith("win"):
            return False
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                if enable:
                    # [AI-NOTE][2.4 檢查] 原始碼模式開機自啟不完整：非 exe 凍結模式下只寫入 sys.executable（python.exe），未附帶 src/pet.py 腳本路徑
                    if getattr(sys, "frozen", False):
                        exe = os.path.abspath(sys.argv[0])
                    else:
                        exe = sys.executable
                    winreg.SetValueEx(
                        key, "照顧員AI助理", 0, winreg.REG_SZ, '"%s"' % exe
                    )
                else:
                    try:
                        winreg.DeleteValue(key, "照顧員AI助理")
                    except OSError:
                        pass
            self._autostart = enable
            return True
        except OSError:
            return False

    def toggle_autostart(self):
        """切換開機自啟狀態"""
        if not self._set_autostart(not self._autostart):
            show_topmost_message(
                self,
                "開機自啟",
                "設定開機自啟失敗（僅支援 Windows）",
                QMessageBox.Icon.Warning,
            )
        else:
            show_topmost_message(
                self,
                "開機自啟",
                "已%s開機自啟" % ("開啟" if self._autostart else "關閉"),
                QMessageBox.Icon.Information,
            )

    # [AI-NOTE][功能區塊] 視窗重置、雙擊動作設定與角落定位
    def reset_position_and_size(self):
        """重置位置和大小到預設"""
        self.scale_factor = 1
        self.update_frame(self.movie.currentFrameNumber())
        self.move_to_corner()
        self._refresh_input_illustration_popup()
        self.save_settings()

    def set_double_click_action(self, index):
        """設定雙擊動作（從 GIF_NAMES 中自選）"""
        self.double_click_index = index
        self.save_settings()

    def move_to_corner(self):
        """移動到螢幕右下角"""
        screen_left, screen_top, screen_right, screen_bottom = (
            self._get_current_screen_bounds()
        )
        x = max(screen_left, screen_right - self.width() - 99)
        y = max(screen_top, screen_bottom - self.height() - 99)
        self.move(x, y)

    def _keep_window_on_screen(self):
        """將縮放後的桌寵限制在目前螢幕可用範圍內。"""
        screen_left, screen_top, screen_right, screen_bottom = (
            self._get_current_screen_bounds()
        )
        current_pos = self.pos()
        max_x = max(screen_left, screen_right - self.width() + 1)
        max_y = max(screen_top, screen_bottom - self.height() + 1)
        x = min(max(current_pos.x(), screen_left), max_x)
        y = min(max(current_pos.y(), screen_top), max_y)
        self.move(x, y)

    # [AI-NOTE][功能區塊] GIF 幀渲染與滾輪縮放：繪製思考／驚訝同步底色徽章、套用每張 GIF 像素偏移並依 scale_factor（0.5x~2.0x）平滑縮放
    def update_frame(self, frame_number):
        """更新每一幀：應用座標偏移並縮放"""
        current_frame = self.movie.currentPixmap()
        if current_frame.isNull():
            return
        gif_name = os.path.basename(self.gif_files[self.current_gif_index])
        offset = self.offsets.get(gif_name, {"x": 0, "y": 0})
        pad = 50
        canvas_w = current_frame.width() + pad * 2
        canvas_h = current_frame.height() + pad * 2
        canvas = QPixmap(canvas_w, canvas_h)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        badge = GIF_BG_BADGES.get(self.current_gif_index)
        if badge is not None and hasattr(painter, "drawRoundedRect"):
            from PyQt6.QtGui import QBrush, QColor, QPen

            bx, by, bw, bh, br = badge
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setBrush(QBrush(QColor(self.bubble_bg_color)))
            painter.setPen(QPen(QColor(self.bubble_border_color), 1.5))
            painter.drawRoundedRect(
                pad + offset["x"] + bx, pad + offset["y"] + by, bw, bh, br, br
            )
        painter.drawPixmap(pad + offset["x"], pad + offset["y"], current_frame)
        painter.end()
        current_frame = canvas
        new_w = int(canvas_w * self.scale_factor)
        new_h = int(canvas_h * self.scale_factor)
        scaled_frame = current_frame.scaled(
            new_w,
            new_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled_frame)
        self.setFixedSize(new_w, new_h)
        if hasattr(self, "_input_counter_strip"):
            self._refresh_input_counter_strip()

    def wheelEvent(self, event):
        """滑鼠滾輪：縮放桌寵"""
        delta = event.angleDelta().y()
        if delta > 0:
            self.scale_factor *= 1.1
        else:
            self.scale_factor /= 1.1
        self.scale_factor = max(0.5, min(2, self.scale_factor))
        self.update_frame(self.movie.currentFrameNumber())
        self._keep_window_on_screen()
        self._refresh_input_illustration_popup()
        event.accept()

    # [AI-NOTE][功能區塊] AI 設定載入與多層備援：依序讀取 config/ai_config.json、開發模式上層目錄 ../ai_config.json、範本檔與內建範本
    def load_ai_config(self):
        """載入 AI 配置，缺失時優先用 ai_config.example.json 生成，否則用內建模板"""
        path = os.path.join(self._config_dir, AI_CONFIG_FILE)
        cfg = dict(AI_CONFIG_TEMPLATE)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    cfg.update(json.load(f))
            except Exception:
                pass
        if cfg.get("api_key"):
            return cfg

        if not getattr(sys, "frozen", False):
            parent_config = os.path.join(
                os.path.dirname(self._resource_path), AI_CONFIG_FILE
            )
            if os.path.abspath(parent_config) != os.path.abspath(path):
                try:
                    with open(parent_config, "r", encoding="utf-8") as f:
                        parent_cfg = dict(AI_CONFIG_TEMPLATE)
                        parent_cfg.update(json.load(f))
                    if parent_cfg.get("api_key"):
                        return parent_cfg
                except (OSError, ValueError):
                    pass

        if not os.path.exists(path):
            for base in (self._config_dir, os.path.join(self._resource_path, "config")):
                example = os.path.join(base, AI_CONFIG_EXAMPLE_FILE)
                if os.path.exists(example):
                    try:
                        with open(example, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        cfg.update(data)
                    except Exception:
                        pass
                    break
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(cfg, f, ensure_ascii=False, indent=2)
            except Exception:
                pass
            return cfg
        return cfg

    # [AI-NOTE][功能區塊] 使用者性別與稱謂管理：讀寫 config/user.json、動態拼接系統提示詞稱謂，並於首次顯示時彈窗詢問
    def _load_gender(self):
        """讀取使用者性別，未設定返回 None"""
        try:
            with open(self.gender_file, "r", encoding="utf-8") as f:
                return json.load(f).get("gender")
        except Exception:
            return None

    def _save_gender(self):
        """儲存使用者性別"""
        try:
            with open(self.gender_file, "w", encoding="utf-8") as f:
                json.dump({"gender": self.gender}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def set_gender(self, gender):
        """設定性別並立即生效（更新稱謂提示詞）"""
        self.gender = gender
        self._save_gender()
        self.ai_config["system_prompt"] = self._build_system_prompt()
        if self.chat_window is not None and self.chat_window._history:
            self.chat_window._history[0]["content"] = self.ai_config["system_prompt"]

    def _build_system_prompt(self):
        """根據性別生成完整系統提示詞（追加稱謂，未設定時叫"主人"）"""
        base = self._base_prompt
        address = GENDER_ADDRESS.get(self.gender, "主人")
        return base + "稱呼對方為{}。".format(address)

    def _ask_gender(self):
        """選擇/修改性別，決定照顧員對你的稱謂"""
        box = QMessageBox(None)
        box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        box.setWindowModality(Qt.WindowModality.ApplicationModal)
        box.setWindowTitle("你好呀，主人" if not self.gender else "更換稱呼")
        box.setText(
            '照顧員想知道怎麼稱呼比較好呢～\n男生會叫"{}"，女生會叫"{}"哦。'.format(
                GENDER_ADDRESS.get("男"), GENDER_ADDRESS.get("女")
            )
        )
        male = box.addButton("我是男生", QMessageBox.ButtonRole.AcceptRole)
        female = box.addButton("我是女生", QMessageBox.ButtonRole.AcceptRole)
        if hasattr(box, "adjustSize"):
            box.adjustSize()
        screen_left, screen_top, screen_right, screen_bottom = (
            self._get_current_screen_bounds()
        )
        screen_width = max(1, screen_right - screen_left + 1)
        screen_height = max(1, screen_bottom - screen_top + 1)
        box_rect = box.rect()
        x = screen_left + max(0, (screen_width - box_rect.width()) // 2)
        y = screen_top + max(0, (screen_height - box_rect.height()) // 2)
        box.move(x, y)

        def _bring_to_front():
            if hasattr(box, "raise_"):
                box.raise_()
            if hasattr(box, "activateWindow"):
                box.activateWindow()

        QTimer.singleShot(0, _bring_to_front)
        box.exec()
        if box.clickedButton() is male:
            self.set_gender("男")
        elif box.clickedButton() is female:
            self.set_gender("女")

    def showEvent(self, event):
        """首次使用彈窗確認性別"""
        super().showEvent(event)
        if self.gender is None and not getattr(self, "_gender_prompt_scheduled", False):
            self._gender_prompt_scheduled = True
            QTimer.singleShot(150, self._ask_gender)

    # [AI-NOTE][功能區塊] 子視窗單例開啟、主題配色同步與多螢幕短氣泡：管理聊天／提醒／設定視窗、AI 思考表情、主題配色同步與多螢幕氣泡定位
    def open_chat(self):
        """開啟/聚焦 AI 聊天視窗"""
        if self.chat_window is not None:
            self.chat_window.show()
            self.chat_window.raise_()
            self.chat_window.activateWindow()
            return
        self.ai_config = self.load_ai_config()
        if not self.ai_config.get("api_key"):
            show_topmost_message(
                self,
                "AI 未配置",
                "請先編輯程式目錄下 config/ai_config.json，\n"
                "填入 api_key 和 base_url（任意 OpenAI 相容介面）後重試。",
                QMessageBox.Icon.Information,
            )
            return
        self._base_prompt = str(self.ai_config.get("system_prompt", ""))
        self.ai_config["system_prompt"] = self._build_system_prompt()
        self.chat_window = AIChatWindow(self, self.ai_config)
        self.chat_window.show()

    def open_alarm_window(self):
        """開啟/聚焦定時提醒視窗"""
        if self.alarm_window is not None:
            self.alarm_window.show()
            self.alarm_window.raise_()
            self.alarm_window.activateWindow()
            return
        self.alarm_window = AlarmWindow(self)
        self.alarm_window.show()

    def open_settings_window(self):
        """開啟/聚焦設定視窗（延遲匯入，不影響 test_logic.py 的 mock）"""
        if self.settings_window is not None:
            self.settings_window.sync_from_pet()
            self.settings_window.show()
            self.settings_window.raise_()
            self.settings_window.activateWindow()
            return
        from settings_window import SettingsWindow

        self.settings_window = SettingsWindow(self)
        self.settings_window.show()

    def set_thinking(self, thinking):
        """AI 請求進行中切到思考表情，結束後恢復"""
        self._busy_thinking = thinking
        if thinking:
            self._pre_think_index = (
                self._input_illustration_previous_gif
                if self._input_illustration_active
                else self.current_gif_index
            )
            self.switch_to_gif(2)
        elif self.current_gif_index == 2:
            self.switch_to_gif(self._pre_think_index)

    def set_bubble_colors(self, bg_color, border_color, text_color, preview=True):
        """統一更新對話框、計數器與思考/驚訝底色並存檔"""
        self.bubble_bg_color = bg_color
        self.bubble_border_color = border_color
        self.bubble_text_color = text_color
        if hasattr(self, "_input_counter_strip"):
            self._input_counter_strip.apply_colors(bg_color, border_color, text_color)
            self._refresh_input_counter_strip()
        if self._bubble is not None:
            try:
                self._bubble.apply_colors(bg_color, border_color, text_color)
            except RuntimeError:
                pass
        if hasattr(self, "movie"):
            self.update_frame(self.movie.currentFrameNumber())
        self.save_settings()
        if preview:
            self.show_bubble("配色已更新囉～", hold_ms=3000)

    def _get_current_screen_bounds(self):
        """取得桌寵目前所在螢幕的可見範圍 (left, top, right, bottom)，支援副螢幕並相容 test_logic"""
        top_left = self.frameGeometry().topLeft()
        center = QPoint(
            top_left.x() + self.width() // 2,
            top_left.y() + self.height() // 2,
        )
        screen_obj = None
        if hasattr(QApplication, "screenAt"):
            screen_obj = QApplication.screenAt(center)
        if screen_obj is None and hasattr(self, "screen"):
            screen_obj = self.screen()
        if screen_obj is None:
            screen_obj = QApplication.primaryScreen()

        rect = (
            screen_obj.availableGeometry()
            if hasattr(screen_obj, "availableGeometry")
            else screen_obj.geometry()
        )
        left = rect.left() if hasattr(rect, "left") else 0
        top = rect.top() if hasattr(rect, "top") else 0
        right = rect.right() if hasattr(rect, "right") else left + rect.width() - 1
        bottom = rect.bottom() if hasattr(rect, "bottom") else top + rect.height() - 1
        return left, top, right, bottom

    def _calc_bubble_pos(self, bubble_w, bubble_h):
        """計算桌寵右上方（約在『?』符號右側一點）座標，支援副螢幕並避免壓到角色"""
        top_left = self.frameGeometry().topLeft()
        w, h = self.width(), self.height()
        x = top_left.x() + int(w * 0.76)
        y = top_left.y() + int(h * 0.29) - bubble_h // 2

        s_left, s_top, s_right, s_bottom = self._get_current_screen_bounds()
        # 靠螢幕最右緣放不下時，自動翻到角色左側
        if x + bubble_w > s_right - 8:
            alt_x = top_left.x() + int(w * 0.24) - bubble_w
            if alt_x >= s_left + 8:
                x = alt_x
        x = max(s_left + 8, min(x, s_right - bubble_w - 8))
        y = max(s_top + 8, min(y, s_bottom - bubble_h - 8))
        return QPoint(x, y)

    def show_bubble(self, text, on_click=None, hold_ms=6000):
        """在桌寵右上方彈出短氣泡，點選執行 on_click（預設開啟聊天視窗）"""
        text = text.strip()
        if not text:
            return
        if len(text) > 120:
            text = text[:120] + "…"
        if self._bubble is not None:
            try:
                self._bubble.close()
            except Exception:
                pass
        bubble = SpeechBubble(
            text,
            self.frameGeometry().topRight(),
            on_click=self.open_chat if on_click is None else on_click,
            bg_color=self.bubble_bg_color,
            border_color=self.bubble_border_color,
            text_color=self.bubble_text_color,
            hold_ms=hold_ms,
        )
        pos = self._calc_bubble_pos(bubble.width(), bubble.height())
        bubble._base_x = pos.x()
        bubble._base_y = pos.y()
        bubble.move(pos)
        self._bubble = bubble

    # [AI-NOTE][功能區塊] 剪貼簿亂碼轉譯開關與回呼：切換監聽器並將譯文顯示於氣泡，點擊氣泡可複製完整譯文
    def toggle_clipboard_hex(self, enabled):
        """開關剪貼簿網址／十六進制自動轉譯（供設定面板同步呼叫）"""
        self.clipboard_hex_enabled = bool(enabled)
        if self.clipboard_hex_enabled:
            self._clipboard_watcher.start()
        else:
            self._clipboard_watcher.stop()
        self.save_settings()

    def _copy_decoded_text(self, text):
        """點氣泡時將完整譯文複製回剪貼簿"""
        self._clipboard_watcher.write_text(text)

    def _on_clipboard_hex_decoded(self, raw, decoded):
        """收到轉譯結果後用桌寵對話框顯示，點擊氣泡可複製完整譯文"""
        self.show_bubble(
            f"已轉譯（點擊氣泡複製）：\n{decoded}",
            on_click=lambda d=decoded: self._copy_decoded_text(d),
            hold_ms=8000,
        )

    # [AI-NOTE][功能區塊] 滑鼠互動狀態機：處理左鍵拖曳移動（切驚訝表情）、單擊隨機表情（2 秒恢復）、雙擊切換自選動作與右鍵選單
    def recover_from_click(self):
        """單擊互動後恢復"""
        self.switch_to_gif(0)

    def _handle_single_click(self):
        """超過系統雙擊時間窗後才播放單擊表情。"""
        reaction_gif = random.choice(self.click_reaction_options)
        self.switch_to_gif(reaction_gif)
        self.click_recovery_timer.start(2000)

    def mousePressEvent(self, event):
        """滑鼠按下事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.press_position = event.globalPosition().toPoint()
            self.drag_position = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            self.is_dragging = False
            self.pre_drag_gif_index = self.current_gif_index
            event.accept()

    def mouseMoveEvent(self, event):
        """滑鼠移動事件（拖拽）"""
        if event.buttons() & Qt.MouseButton.LeftButton:
            current_pos = event.globalPosition().toPoint()
            distance = (current_pos - self.press_position).manhattanLength()
            if distance > self.drag_threshold:
                if not self.is_dragging:
                    self.is_dragging = True
                self.switch_to_gif(4)
                self.move(current_pos - self.drag_position)
                event.accept()

    def mouseReleaseEvent(self, event):
        """滑鼠釋放事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            current_pos = event.globalPosition().toPoint()
            distance = (current_pos - self.press_position).manhattanLength()
            if getattr(self, "_suppress_next_release", False):
                self._suppress_next_release = False
                event.accept()
                return
            if self.is_dragging:
                self.is_dragging = False
                self.switch_to_gif(self.pre_drag_gif_index)
            elif distance <= self.drag_threshold:
                delay = QApplication.doubleClickInterval() + 50
                self.single_click_timer.start(delay)
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.show_context_menu(event.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, event):
        """滑鼠雙擊：在預設動作與選定的雙擊動作之間切換"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.single_click_timer.stop()
            self.click_recovery_timer.stop()
            self._suppress_next_release = True
            if self._double_click_on:
                self._double_click_on = False
                self.switch_to_gif(0)
            else:
                self._double_click_on = True
                self.switch_to_gif(self.double_click_index)
            event.accept()

    # [AI-NOTE][功能區塊] 右鍵選單建構、安全退出與 GIF 切換：提供聊天／提醒／設定／退出入口，退出時釋放監聽器與各子視窗並存檔
    def show_context_menu(self, position):
        """顯示右鍵選單"""
        menu = QMenu(self)
        chat_action = QAction("和照顧員聊天", self)
        chat_action.triggered.connect(self.open_chat)
        menu.addAction(chat_action)
        menu.addSeparator()
        alarm_action = QAction("⏰ 定時提醒", self)
        alarm_action.triggered.connect(self.open_alarm_window)
        menu.addAction(alarm_action)
        menu.addSeparator()
        settings_action = QAction("⚙️ 設定", self)
        settings_action.triggered.connect(self.open_settings_window)
        menu.addAction(settings_action)
        menu.addSeparator()
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.do_quit)
        menu.addAction(quit_action)
        menu.exec(position)

    def do_quit(self):
        """退出前儲存設定"""
        self._input_monitor.stop()
        self._clipboard_watcher.stop()
        self._input_illustration_timer.stop()
        self._input_counter_strip.close()
        if self._input_reward_popup is not None:
            self._input_reward_popup.close()
        if self.chat_window is not None:
            self.chat_window.close()
        if self.alarm_window is not None:
            self.alarm_window.close()
        if self.settings_window is not None:
            self.settings_window.close()
        self.save_settings()
        QApplication.quit()

    def switch_to_gif(self, index):
        """切換到指定索引的 GIF"""
        if index != self.current_gif_index:
            self.current_gif_index = index
            self.movie.stop()
            self.movie = QMovie(self.gif_files[self.current_gif_index])
            self.movie.frameChanged.connect(self.update_frame)
            self.setMovie(self.movie)
            self.movie.start()
            self.adjustSize()


# [AI-NOTE][功能區塊] 程式進入點與全域例外記錄：註冊 excepthook 攔截未捕獲異常並啟動 PyQt6 主事件迴圈
if __name__ == "__main__":

    def _excepthook(tp, val, tb):
        # Ctrl+C 正常停止程式，不當作錯誤記錄
        if tp is KeyboardInterrupt:
            return
        try:
            data_dir = (
                os.path.dirname(sys.executable)
                if getattr(sys, "frozen", False)
                else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            )
            log_path = os.path.join(data_dir, "error_log.txt")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write("\n[%s]\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
                traceback.print_exception(tp, val, tb, file=f)
        except Exception:
            pass
        traceback.print_exception(tp, val, tb)

    sys.excepthook = _excepthook
    app = QApplication(sys.argv)
    # 桌寵是 Tool 視窗，關閉其他視窗時不要退出整個程式
    app.setQuitOnLastWindowClosed(False)
    pet = DesktopPet()
    pet.show()
    sys.exit(app.exec())
