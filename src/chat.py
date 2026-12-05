# -*- coding: utf-8 -*-
"""AI 聊天：短氣泡 + 完整聊天視窗"""

import base64
import os
import time
import xml.etree.ElementTree as ET
import zipfile

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QFileDialog,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ai import AIWorker, trim_history
from dialogs import show_topmost_message

MAX_ATTACHMENT_BYTES = 15 * 1024 * 1024
IMAGE_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".bmp": "image/bmp",
    ".gif": "image/gif",
}
TEXT_ATTACHMENT_EXTENSIONS = {".txt", ".md", ".csv", ".json"}
SUPPORTED_ATTACHMENT_EXTENSIONS = set(IMAGE_MIME_TYPES) | {
    ".pdf",
    ".docx",
} | TEXT_ATTACHMENT_EXTENSIONS


# [AI-NOTE][功能區塊] 桌寵回覆短氣泡（SpeechBubble）：於桌寵右上方顯示可自訂配色的短訊（預設白底），支援自訂停留時間、即時換色、淡入淡出與點擊回呼
class SpeechBubble(QWidget):
    """AI 回覆短氣泡：在桌寵上方短暫顯示，點選可開啟聊天視窗"""

    def __init__(
        self,
        text,
        start_pos,
        on_click=None,
        bg_color="#ffffff",
        border_color="#cccccc",
        text_color="#000000",
        hold_ms=6000,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._on_click = on_click

        label = QLabel(text, self)
        label.setWordWrap(True)
        label.setMaximumWidth(240)
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        label.setStyleSheet(
            f"background: {bg_color};"
            f"color: {text_color};"
            f"border: 1px solid {border_color}; border-radius: 10px; padding: 8px;"
        )
        label.adjustSize()
        margin = 12
        w = min(label.width() + margin * 2, 270)
        label.setFixedWidth(w - margin * 2)
        label.adjustSize()
        self.setFixedSize(w, label.height() + margin * 2)
        label.move(margin, margin)
        self._label = label

        self._base_x = start_pos.x()
        self._base_y = start_pos.y()
        self.move(start_pos)
        self._opacity_effect = QGraphicsOpacityEffect(self)
        self._opacity_effect.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity_effect)
        self.show()

        self._anim_step = 0
        self._anim_start = 0.0
        self._hold_ms = hold_ms
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.start(30)

    def apply_colors(self, bg_color, border_color, text_color):
        """即時更新氣泡顏色（預留給階段 ④ 設定面板）"""
        self._label.setStyleSheet(
            f"background: {bg_color};"
            f"color: {text_color};"
            f"border: 1px solid {border_color}; border-radius: 10px; padding: 8px;"
        )

    def _tick(self):
        if self._anim_start == 0:
            self._anim_start = time.time()
        elapsed = (time.time() - self._anim_start) * 1000
        if self._anim_step == 0:
            t = min(elapsed / 250, 1)
            eased = 1 - (1 - t) ** 3
            self._opacity_effect.setOpacity(eased)
            self.move(self._base_x, self._base_y - int(10 * eased))
            if t >= 1:
                self._anim_step = 1
                self._anim_start = time.time()
        elif self._anim_step == 1:
            if elapsed >= self._hold_ms:
                self._anim_step = 2
                self._anim_start = time.time()
        elif self._anim_step == 2:
            t = min(elapsed / 400, 1)
            eased = t**3
            self._opacity_effect.setOpacity(1 - eased)
            if t >= 1:
                self._anim_timer.stop()
                self.close()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._on_click:
                self._on_click()
            self.close()
        event.accept()


# [AI-NOTE][功能區塊] AI 聊天主視窗（AIChatWindow）：建立可捲動對話區、圖片附加、輸入框與傳送列
class AIChatWindow(QWidget):
    """AI 聊天視窗：訊息列表 + 輸入框（呼叫 OpenAI 相容介面）"""

    def __init__(self, pet, config, parent=None):
        super().__init__(parent)
        self._pet = pet
        self._config = config
        self._history = [{"role": "system", "content": config.get("system_prompt", "")}]
        self._busy = False
        self._worker = None
        # [AI-NOTE][功能區塊] 串流回覆暫存：目前正在逐字更新的助理訊息標籤與已收到的文字
        self._stream_label = None
        self._stream_text = ""

        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowTitle("🍵 和照顧員聊天")
        self.setFixedSize(360, 480)
        self.setAcceptDrops(True)
        self.setStyleSheet("font-size: 13px; background: #ffe4f1; color: black;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setAcceptDrops(False)
        self._scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
        )
        self._messages_host = QWidget()
        self._messages_host.setAcceptDrops(False)
        self._messages_layout = QVBoxLayout(self._messages_host)
        self._messages_layout.setContentsMargins(4, 4, 4, 4)
        self._messages_layout.setSpacing(6)
        self._messages_layout.addStretch()
        self._scroll.setWidget(self._messages_host)
        layout.addWidget(self._scroll, 1)

        input_row = QWidget(self)
        input_layout = QHBoxLayout(input_row)
        input_layout.setContentsMargins(0, 0, 0, 0)
        input_layout.setSpacing(6)
        self._attach_btn = QPushButton("附件", input_row)
        self._attach_btn.setStyleSheet("color: black;")
        self._attach_btn.clicked.connect(self.attach_image)
        input_layout.addWidget(self._attach_btn)
        self._input = QLineEdit(input_row)
        self._input.setAcceptDrops(False)
        self._input.setPlaceholderText("輸入問題，回車傳送…")
        self._input.setStyleSheet("placeholder-text-color: black; color: black;")
        self._input.returnPressed.connect(self.send)
        input_layout.addWidget(self._input, 1)
        self._send_btn = QPushButton("傳送", input_row)
        self._send_btn.setStyleSheet("color: black;")
        self._send_btn.clicked.connect(self.send)
        input_layout.addWidget(self._send_btn)
        layout.addWidget(input_row)

        self._pending_attachment = None
        self._add_message(
            "assistant",
            "✨ 你好呀，慢慢來沒關係喔～有什麼想聊的或需要幫忙的，都可以告訴我。",
        )

    # [AI-NOTE][功能區塊] 聊天附件處理：支援檔案選取與拖放，圖片/PDF 作為 inline data，DOCX 與文字檔抽取文字
    def attach_image(self):
        """選擇一個圖片或文件附件。"""
        path, _ = QFileDialog.getOpenFileName(
            self,
            "選擇圖片或文件",
            "",
            "支援的檔案 (*.png *.jpg *.jpeg *.bmp *.gif *.pdf *.docx *.txt *.md *.csv *.json)",
        )
        if not path:
            return
        self.attach_file(path)

    def attach_file(self, path):
        """檢查並附加一個支援的圖片或文件。"""
        extension = os.path.splitext(path)[1].lower()
        if extension not in SUPPORTED_ATTACHMENT_EXTENSIONS:
            show_topmost_message(
                self,
                "不支援的附件",
                "請使用圖片、PDF、DOCX、TXT、MD、CSV 或 JSON 檔案。",
                QMessageBox.Icon.Warning,
            )
            return False
        try:
            file_size = os.path.getsize(path)
        except OSError as error:
            show_topmost_message(
                self, "無法讀取附件", str(error), QMessageBox.Icon.Warning
            )
            return False
        if file_size > MAX_ATTACHMENT_BYTES:
            show_topmost_message(
                self,
                "附件太大",
                "附件需小於 15 MB，請縮小檔案後再試。",
                QMessageBox.Icon.Warning,
            )
            return False

        if extension in IMAGE_MIME_TYPES or extension == ".pdf":
            self._pending_attachment = {
                "kind": "inline",
                "path": path,
                "mime_type": IMAGE_MIME_TYPES.get(extension, "application/pdf"),
                "name": os.path.basename(path),
            }
        else:
            try:
                if extension == ".docx":
                    content = self._extract_docx_text(path)
                else:
                    with open(path, "r", encoding="utf-8-sig") as attachment_file:
                        content = attachment_file.read()
            except (
                OSError,
                UnicodeError,
                ValueError,
                KeyError,
                zipfile.BadZipFile,
                ET.ParseError,
            ) as error:
                show_topmost_message(
                    self,
                    "無法讀取文件",
                    "文件內容無法解析：{}".format(error),
                    QMessageBox.Icon.Warning,
                )
                return False
            if not content.strip():
                show_topmost_message(
                    self,
                    "文件沒有文字",
                    "這個文件沒有可讀取的文字內容。",
                    QMessageBox.Icon.Warning,
                )
                return False
            self._pending_attachment = {
                "kind": "text",
                "content": content,
                "name": os.path.basename(path),
            }

        self._input.setPlaceholderText(
            "已附加 {}，可輸入問題後傳送".format(os.path.basename(path))
        )
        self._input.setFocus()
        return True

    @staticmethod
    def _extract_docx_text(path):
        """依段落順序從 DOCX 的 document.xml 抽取文字。"""
        with zipfile.ZipFile(path) as document:
            xml_info = document.getinfo("word/document.xml")
            if xml_info.file_size > MAX_ATTACHMENT_BYTES:
                raise ValueError("文件文字內容超過限制")
            root = ET.fromstring(document.read("word/document.xml"))
        namespace = {
            "word": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        }
        paragraphs = []
        for paragraph in root.findall(".//word:p", namespace):
            text = "".join(
                node.text or "" for node in paragraph.findall(".//word:t", namespace)
            )
            if text:
                paragraphs.append(text)
        return "\n".join(paragraphs)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(
            url.isLocalFile() for url in event.mimeData().urls()
        ):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event):
        paths = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.isLocalFile()
        ]
        if len(paths) == 1 and self.attach_file(paths[0]):
            event.acceptProposedAction()
            return
        if len(paths) > 1:
            show_topmost_message(
                self,
                "一次只能附加一個檔案",
                "請一次拖入一個圖片或文件。",
                QMessageBox.Icon.Warning,
            )
        event.ignore()

    def _build_attachment_content(self, attachment, text):
        """將附件及提問轉成 API 可處理的 content 列表。"""
        name = attachment["name"]
        if attachment["kind"] == "text":
            return [
                {
                    "type": "text",
                    "text": "附件文件：{}\n{}".format(name, attachment["content"]),
                },
                {"type": "text", "text": text or "請閱讀並整理這份文件。"},
            ]

        path = attachment["path"]
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        mime_type = attachment["mime_type"]
        if mime_type.startswith("image/"):
            attachment_part = {
                "type": "image_url",
                "image_url": {"url": "data:{};base64,{}".format(mime_type, b64)},
            }
        else:
            attachment_part = {
                "type": "inline_data",
                "mime_type": mime_type,
                "data": b64,
            }
        return [
            attachment_part,
            {
                "type": "text",
                "text": text or "請仔細解讀附件「{}」並提供重點。".format(name),
            },
        ]

    def _build_image_content(self, image, text):
        """相容既有的圖片附件呼叫格式。"""
        path, mime_type = image
        return self._build_attachment_content(
            {
                "kind": "inline",
                "path": path,
                "mime_type": mime_type,
                "name": os.path.basename(path),
            },
            text,
        )

    def _add_message(self, role, text):
        label = QLabel(text, self._messages_host)
        label.setWordWrap(True)
        label.setMaximumWidth(320)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        if role == "user":
            label.setStyleSheet(
                "background: #ffc6de; color: black;border-radius: 10px; padding: 8px;"
            )
        else:
            label.setStyleSheet(
                "background: #fff0f6; color: black;border-radius: 10px; padding: 8px;"
            )
        self._messages_layout.insertWidget(self._messages_layout.count() - 1, label)
        self._scroll.ensureWidgetVisible(label)
        return label

    def _scroll_to_bottom(self):
        """等版面更新後捲到最底，讓串流中的文字保持可見"""
        bar = self._scroll.verticalScrollBar()
        QTimer.singleShot(0, lambda: bar.setValue(bar.maximum()))

    # [AI-NOTE][功能區塊] 訊息送出與背景回覆回呼：驗證金鑰與忙碌鎖、裁剪歷史、啟動 AIWorker 並切換桌寵思考狀態與彈出短氣泡
    def send(self):
        text = self._input.text().strip()
        if not text and not self._pending_attachment:
            return
        if self._busy:
            return
        if not self._config.get("api_key"):
            show_topmost_message(
                self,
                "未配置 API",
                "請先在程式目錄的 config/AI配置.json 中填寫 api_key 後重試。",
                QMessageBox.Icon.Warning,
            )
            return
        model = self._config.get("model", "")
        if self._pending_attachment:
            attachment = self._pending_attachment
            self._pending_attachment = None
            self._input.setPlaceholderText("輸入問題，回車傳送…")
            self._add_message(
                "user",
                "[附件] {}{}".format(
                    attachment["name"], "\n" + text if text else ""
                ),
            )
            self._history.append(
                {
                    "role": "user",
                    "content": self._build_attachment_content(attachment, text),
                }
            )
            if attachment["kind"] == "inline":
                model = self._config.get("vision_model", "") or model
        else:
            self._add_message("user", text)
            self._history.append({"role": "user", "content": text})
        self._input.clear()
        self._history = trim_history(
            self._history, int(self._config.get("max_history", 10))
        )
        self._busy = True
        self._stream_label = None
        self._stream_text = ""
        self._send_btn.setEnabled(False)
        self._input.setEnabled(False)
        self._worker = AIWorker(
            self._config.get("base_url", ""),
            self._config.get("api_key", ""),
            model,
            list(self._history),
            self,
            self._pet._error_log_path,
            stream=bool(self._config.get("stream", True)),
        )
        self._worker.delta.connect(self._on_delta)
        self._worker.finished.connect(self._on_reply)
        self._pet.set_thinking(True)
        self._worker.start()

    # [AI-NOTE][功能區塊] 串流片段回呼：第一個片段建立助理訊息，之後累加更新文字並捲動到底
    def _on_delta(self, chunk):
        if not chunk:
            return
        self._stream_text += chunk
        if self._stream_label is None:
            self._stream_label = self._add_message("assistant", self._stream_text)
        else:
            self._stream_label.setText(self._stream_text)
        self._scroll_to_bottom()

    def _on_reply(self, text, error):
        stream_label = self._stream_label
        self._stream_label = None
        self._stream_text = ""
        self._busy = False
        self._send_btn.setEnabled(True)
        self._input.setEnabled(True)
        self._pet.set_thinking(False)
        if error:
            self._add_message(
                "assistant",
                "[出錯了] {}\n詳細錯誤已寫入：{}".format(
                    error, self._pet._error_log_path
                ),
            )
            self._pet.show_bubble("唔，剛才出錯了…")
            return
        self._history.append({"role": "assistant", "content": text})
        if stream_label is not None:
            # 以最終完整回覆校正（去除前後空白，或工具輪次中途的文字）
            stream_label.setText(text)
            self._scroll_to_bottom()
        else:
            self._add_message("assistant", text)
        self._pet.show_bubble(text)

    def closeEvent(self, event):
        self._pet.chat_window = None
        event.accept()
