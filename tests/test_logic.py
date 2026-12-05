# -*- coding: utf-8 -*-
"""離線邏輯測試：用 mock 的 Qt 類驗證 pet.py 的狀態機邏輯（無需真實 GUI/顯示器）"""

import json
import os
import sys
import tempfile
import time
import types
import zipfile

# [AI-NOTE][功能區塊] 測試環境路徑設定：將專案 src/ 加入 sys.path 以便匯入主程式模組
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_PROJECT_ROOT, "src"))


# [AI-NOTE][功能區塊] 無頭（Headless）PyQt6 Mock 層：模擬 QtWidgets／QtCore／QtGui 類別與訊號，使邏輯測試無需 GUI 顯示器即可執行
# ---------- 構造假的 PyQt5 模組 ----------
class Signal:
    def __init__(self):
        self.slots = []

    def connect(self, fn):
        self.slots.append(fn)

    def emit(self, *a):
        [fn(*a) for fn in self.slots]


class _QObject:
    def __init__(self, *a, **k):
        pass

    def setStyleSheet(self, s):
        pass

    def setObjectName(self, n):
        pass

    def setFocus(self):
        pass

    def setAcceptDrops(self, enabled):
        pass


class QLabel(_QObject):
    def __init__(self, *a, **k):
        super().__init__()
        self._movie = None
        self._pixmap = None
        self._flags = 0
        self._pos = None
        self._size = None
        self._text = None

    def setWindowFlags(self, f):
        self._flags = f

    def setAttribute(self, a):
        pass

    def show(self):
        pass

    def moveEvent(self, event):
        pass

    def hide(self):
        pass

    def close(self):
        if hasattr(self, "closeEvent"):

            class _E:
                def accept(self):
                    pass

                def ignore(self):
                    pass

            self.closeEvent(_E())

    def isHidden(self):
        return False

    def isVisible(self):
        return True

    def deleteLater(self):
        pass

    def setMovie(self, m):
        self._movie = m

    def setPixmap(self, p):
        self._pixmap = p

    def adjustSize(self):
        if self._pixmap is not None:
            self._size = (self._pixmap.width(), self._pixmap.height())

    def setFixedSize(self, w, h):
        self._size = (w, h)

    def setFixedWidth(self, w):
        pass

    def setMaximumWidth(self, w):
        pass

    def setMinimumWidth(self, w):
        pass

    def setText(self, t):
        self._text = t

    def text(self):
        return self._text

    def setWordWrap(self, b):
        pass

    def setAlignment(self, a):
        pass

    def clear(self):
        self._text = None

    def setStyleSheet(self, s):
        pass

    def setTextInteractionFlags(self, f):
        pass

    def setWindowTitle(self, t):
        pass

    def setLayout(self, l):
        pass

    def setEnabled(self, b):
        pass

    def move(self, x, y=None):
        if y is None:
            self._pos = (x.x(), x.y())
        else:
            self._pos = (x, y)

    def setGraphicsEffect(self, e):
        pass

    def pos(self):
        return QPoint(*(self._pos or (0, 0)))

    def frameGeometry(self):
        class _G:
            def topRight(self):
                return QPoint(100, 100)

            def topLeft(self):
                return QPoint(50, 50)

        return _G()

    def width(self):
        return (self._size or (100, 100))[0]

    def height(self):
        return (self._size or (100, 100))[1]


class QWidget(QLabel):
    pass


class QScrollArea(QLabel):
    def __init__(self, *a, **k):
        super().__init__()
        self._widget = None
        self._resizable = False

    def setWidget(self, w):
        self._widget = w

    def setWidgetResizable(self, b):
        self._resizable = b

    def ensureWidgetVisible(self, w):
        pass

    def verticalScrollBar(self):
        if not hasattr(self, "_vbar"):
            self._vbar = type(
                "_ScrollBar",
                (),
                {"value": 0, "maximum": lambda self: 100, "setValue": lambda self, v: setattr(self, "value", v)},
            )()
        return self._vbar


class QLineEdit(_QObject):
    def __init__(self, *a, **k):
        super().__init__()
        self.returnPressed = Signal()
        self.textChanged = Signal()
        self._text = ""

    def setPlaceholderText(self, t):
        pass

    def setEnabled(self, b):
        pass

    def clear(self):
        self._text = ""

    def text(self):
        return self._text

    def setText(self, t):
        self._text = t
        self.textChanged.emit(t)


class QPushButton(_QObject):
    def __init__(self, *a, **k):
        super().__init__()
        self.clicked = Signal()
        self._text = a[0] if a else ""

    def setEnabled(self, b):
        pass

    def setFixedSize(self, w, h):
        pass

    def setText(self, t):
        self._text = t

    def text(self):
        return self._text


class QTimeEdit(_QObject):
    def __init__(self, *a, **k):
        super().__init__()
        self._h = 8
        self._m = 0

    def setDisplayFormat(self, f):
        pass

    def time(self):
        h, m = self._h, self._m

        class _T:
            def hour(self):
                return h

            def minute(self):
                return m

        return _T()


class QSpinBox(_QObject):
    def __init__(self, *a, **k):
        super().__init__()
        self._v = 1

    def setRange(self, lo, hi):
        pass

    def setSuffix(self, s):
        pass

    def value(self):
        return self._v


class QCheckBox(_QObject):
    def __init__(self, *a, **k):
        super().__init__()
        self._checked = False
        self._text = a[0] if a else ""

    def setText(self, t):
        self._text = t

    def text(self):
        return self._text

    def isChecked(self):
        return self._checked

    def setChecked(self, b):
        self._checked = b


class _Item:
    def __init__(self, w=None):
        self._w = w

    def widget(self):
        return self._w


class _Layout(_QObject):
    def __init__(self, *a, **k):
        super().__init__()
        self._count = 0
        self._items = []

    def addWidget(self, w, *a, **k):
        self._count += 1
        self._items.append(w)

    def addLayout(self, l, *a, **k):
        self._count += 1

    def insertWidget(self, idx, w, *a, **k):
        self._count += 1
        self._items.insert(idx, w)

    def removeWidget(self, w):
        pass

    def addStretch(self, *a):
        pass

    def setContentsMargins(self, *a):
        pass

    def setSpacing(self, s):
        pass

    def setAlignment(self, *a):
        pass

    def count(self):
        return self._count

    def takeAt(self, idx):
        if 0 <= idx < len(self._items):
            w = self._items.pop(idx)
            self._count = max(0, self._count - 1)
            return _Item(w)
        return None


class QVBoxLayout(_Layout):
    pass


class QHBoxLayout(_Layout):
    pass


class QGridLayout(_Layout):
    pass


class QStackedWidget(_QObject):
    def __init__(self, *a, **k):
        super().__init__()
        self._widgets = []

    def addWidget(self, w):
        self._widgets.append(w)
        return len(self._widgets) - 1

    def indexOf(self, w):
        try:
            return self._widgets.index(w)
        except ValueError:
            return -1

    def setCurrentWidget(self, w):
        pass

    def count(self):
        return len(self._widgets)


class QApplication:
    instance_obj = None

    def __init__(self, argv):
        QApplication.instance_obj = self

    @staticmethod
    def instance():
        return QApplication.instance_obj

    @staticmethod
    def quit():
        pass

    @staticmethod
    def primaryScreen():
        class _S:
            def geometry(self):
                class _G:
                    def __init__(self):
                        self.w = 1920
                        self.h = 1080

                    def width(self):
                        return self.w

                    def height(self):
                        return self.h

                    def center(self):
                        return QPoint(self.w // 2, self.h // 2)

                return _G()

            def availableGeometry(self):
                return self.geometry()

        return _S()

    @staticmethod
    def doubleClickInterval():
        return 400


class QTimer(_QObject):
    def __init__(self, *a, **k):
        self.timeout = Signal()
        self._started = None
        self._single = False

    def start(self, ms):
        self._started = ms

    def stop(self):
        self._started = None

    def setSingleShot(self, b):
        self._single = b

    @staticmethod
    def singleShot(ms, fn):
        fn()


class QThread(_QObject):
    def __init__(self, *a, **k):
        super().__init__()

    def start(self):
        self.run()

    def run(self):
        pass

    def wait(self):
        pass


def pyqtSignal(*types):
    return Signal()


class QMovie(_QObject):
    def __init__(self, path):
        self.path = path
        self.frameChanged = Signal()
        self._current = 0

    def start(self):
        pass

    def stop(self):
        pass

    def setScaledSize(self, s):
        pass

    def currentFrameNumber(self):
        return self._current

    def currentPixmap(self):
        class _P:
            def isNull(self):
                return False

            def width(self):
                return 120

            def height(self):
                return 160

            def scaled(self, w, h, *a):
                class _P2:
                    def width(self):
                        return w

                    def height(self):
                        return h

                return _P2()

        return _P()


class QPoint:
    def __init__(self, x=0, y=0):
        self._x, self._y = x, y

    def x(self):
        return self._x

    def y(self):
        return self._y

    def __sub__(self, other):
        return QPoint(self._x - other.x(), self._y - other.y())

    def manhattanLength(self):
        return abs(self._x) + abs(self._y)


class QSize:
    def __init__(self, w, h):
        self._w, self._h = w, h

    def width(self):
        return self._w

    def height(self):
        return self._h

    def __sub__(self, o):
        return QPoint(self._x - o.x(), self._y - o.y())

    def manhattanLength(self):
        return abs(self._x) + abs(self._y)


class QPixmap:
    def __init__(self, *a):
        self._w = 300 if len(a) == 1 else a[0]
        self._h = 100 if len(a) == 1 else a[1]

    def fill(self, c):
        pass

    def isNull(self):
        return False

    def width(self):
        return self._w

    def height(self):
        return self._h

    def scaled(self, w, h, *a):
        class _P:
            def __init__(self):
                self._w = w
                self._h = h

            def width(self):
                return self._w

            def height(self):
                return self._h

        return _P()

    def scaledToWidth(self, w, *a):
        class _P:
            def width(self):
                return w

            def height(self):
                return 100

        return _P()


class QPainter:
    def __init__(self, *a):
        pass

    def drawPixmap(self, *a):
        pass

    def end(self):
        pass


class QGraphicsOpacityEffect(_QObject):
    def __init__(self, *a, **k):
        self._opacity = 0

    def setOpacity(self, o):
        self._opacity = o


class QMessageBox:
    Icon = types.SimpleNamespace(Warning=1, Information=2)
    last_instance = None

    def __init__(self, *args, **kwargs):
        QMessageBox.last_instance = self
        self.window_flag = None
        self.window_modality = None
        self.position = None

    def setWindowFlag(self, *args):
        self.window_flag = args

    def setWindowModality(self, *args):
        self.window_modality = args

    def setIcon(self, *args):
        pass

    def setWindowTitle(self, *args):
        pass

    def setText(self, *args):
        pass

    def adjustSize(self):
        pass

    def rect(self):
        class _Rect:
            def center(self):
                return QPoint(200, 100)

        return _Rect()

    def move(self, point):
        self.position = point

    def exec(self):
        return 0

    @staticmethod
    def about(*a):
        pass

    @staticmethod
    def information(*a):
        pass

    @staticmethod
    def warning(*a):
        pass


class QFileDialog(_QObject):
    @staticmethod
    def getOpenFileName(*a, **k):
        return ("", "")


class QMenu(_QObject):
    def addAction(self, a):
        pass

    def addSeparator(self):
        pass

    def exec_(self, pos):
        pass


class QAction(_QObject):
    def __init__(self, *a, **k):
        self.triggered = Signal()

    def setEnabled(self, b):
        pass


class QActionGroup(_QObject):
    def __init__(self, *a, **k):
        self._actions = []

    def setExclusive(self, b):
        pass

    def addAction(self, a):
        self._actions.append(a)


class _Enum:
    def __init__(self, **members):
        for k, v in members.items():
            setattr(self, k, v)


class _QtConsts:
    WindowType = _Enum(FramelessWindowHint=1, WindowStaysOnTopHint=2, Tool=4, Window=8)
    WindowModality = _Enum(ApplicationModal=1)
    WidgetAttribute = _Enum(
        WA_TranslucentBackground=1, WA_DeleteOnClose=2, WA_TransparentForMouseEvents=3
    )
    TransformationMode = _Enum(SmoothTransformation=1)
    AspectRatioMode = _Enum(KeepAspectRatio=1)
    GlobalColor = _Enum(transparent=0)
    MouseButton = _Enum(LeftButton=1, RightButton=2)
    TextInteractionFlag = _Enum(TextSelectableByMouse=1)
    AlignmentFlag = _Enum(AlignCenter=4)


class _Qt:
    def __getattr__(self, name):
        raise AttributeError(f"未在 mock 中定義 Qt.{name}，請補充")


class _QtModule:
    Qt = _QtConsts()


# [AI-NOTE][功能區塊] 注入假 PyQt6 子模組至 sys.modules 並匯入目標模組 pet
def _build_pkg(name):
    pkg = types.ModuleType(name)
    sys.modules[name] = pkg
    return pkg


qw = _build_pkg("PyQt6.QtWidgets")
for n in [
    "QApplication",
    "QLabel",
    "QMenu",
    "QAction",
    "QWidget",
    "QGraphicsOpacityEffect",
    "QMessageBox",
    "QScrollArea",
    "QLineEdit",
    "QPushButton",
    "QVBoxLayout",
    "QHBoxLayout",
    "QGridLayout",
    "QStackedWidget",
    "QTimeEdit",
    "QSpinBox",
    "QCheckBox",
    "QFileDialog",
]:
    setattr(qw, n, globals()[n])

qc = _build_pkg("PyQt6.QtCore")
setattr(qc, "Qt", _QtConsts())
setattr(qc, "QTimer", QTimer)
setattr(qc, "QPoint", QPoint)
setattr(qc, "QSize", QSize)
setattr(qc, "QThread", QThread)
setattr(qc, "QObject", _QObject)
setattr(qc, "pyqtSignal", pyqtSignal)

qg = _build_pkg("PyQt6.QtGui")
setattr(qg, "QPixmap", QPixmap)
setattr(qg, "QMovie", QMovie)
setattr(qg, "QPainter", QPainter)
setattr(qg, "QAction", QAction)
setattr(qg, "QActionGroup", QActionGroup)

import pet

# [AI-NOTE][功能區塊] 基礎初始化與設定檔讀寫測試：驗證 GIF 數量、預設狀態、座標偏移、設定檔與 Gemini 範本欄位
# ---------- 邏輯測試 ----------
ok = True


def check(name, cond):
    global ok
    print(("PASS" if cond else "FAIL"), name)
    if not cond:
        ok = False


# 清掉上次執行遺留的設定，保證"預設縮放=1.0"等斷言確定性
_settings_path = os.path.join(_PROJECT_ROOT, "config", "設定.json")
if os.path.exists(_settings_path):
    os.remove(_settings_path)
with open(_settings_path, "w", encoding="utf-8") as _settings_file:
    json.dump({"x": 555, "y": 666, "scale": 1.0}, _settings_file)

app = QApplication(["pet"])
_original_monitor_start = pet.InputMonitor.start
pet.InputMonitor.start = lambda self: False
try:
    p = pet.DesktopPet()
finally:
    pet.InputMonitor.start = _original_monitor_start

check("gif_files 數量 = 5", len(p.gif_files) == 5)
check("預設待機 gif 是 待機.gif", p.gif_files[p.current_gif_index].endswith("待機.gif"))
check("預設縮放 = 1.0", p.scale_factor == 1.0)
check(
    "GIF 放大尺寸包含完整透明留白",
    p._pixmap.width() == 220 and p._pixmap.height() == 260,
)
check(
    "啟動時忽略舊座標並回到右下角",
    p.pos().x() == 1920 - p.width() - 100
    and p.pos().y() == 1080 - p.height() - 100,
)
check("座標偏移已載入", "待機.gif" in p.offsets)
check("輸入計數列只顯示數字", p._input_counter_strip.text() == "0")
pet.show_topmost_message(p, "測試", "置頂對話框", pet.QMessageBox.Icon.Information)
check(
    "訊息框設定置頂與應用程式模態",
    pet.QMessageBox.last_instance.window_flag
    == (pet.Qt.WindowType.WindowStaysOnTopHint, True)
    and pet.QMessageBox.last_instance.window_modality
    == (pet.Qt.WindowModality.ApplicationModal,),
)
check(
    "訊息框置中於主螢幕可用區域",
    pet.QMessageBox.last_instance.position.x() == 760
    and pet.QMessageBox.last_instance.position.y() == 440,
)

# 設定讀寫
p._pos = (555, 666)
p.scale_factor = 1.5
p.save_settings()
data = json.load(open(p.settings_file, encoding="utf-8"))
check("儲存位置 x=555", data["x"] == 555)
check("儲存位置 y=666", data["y"] == 666)
check("儲存縮放 1.5", data["scale"] == 1.5)

p.scale_factor = 2
p.update_frame(p.movie.currentFrameNumber())
check("GIF 放大不裁切透明畫布", p._size == (440, 520))
p._pos = (1800, 1000)
p._keep_window_on_screen()
check(
    "縮放後桌寵仍位於螢幕可用範圍",
    p.pos().x() >= 0
    and p.pos().y() >= 0
    and p.pos().x() + p.width() <= 1920
    and p.pos().y() + p.height() <= 1080,
)
p.reset_position_and_size()
check(
    "重置大小後桌寵回到螢幕內右下角",
    p.pos().x() == 1920 - p.width() - 100
    and p.pos().y() == 1080 - p.height() - 100,
)
p.move(555, 666)

# AI 聊天
check(
    "AI 配置已生成檔案", os.path.exists(os.path.join(p._config_dir, pet.AI_CONFIG_FILE))
)
check("AI 配置包含 api_key 欄位", "api_key" in p.ai_config)
check("AI 配置包含 base_url 欄位", "base_url" in p.ai_config)
check(
    "預設 API 為 Gemini OpenAI 相容端點",
    pet.AI_CONFIG_TEMPLATE["base_url"]
    == "https://generativelanguage.googleapis.com/v1beta/openai",
)
check(
    "預設文字與視覺模型為 Gemini 3.5 Flash",
    pet.AI_CONFIG_TEMPLATE["model"] == "gemini-3.5-flash"
    and pet.AI_CONFIG_TEMPLATE["vision_model"] == "gemini-3.5-flash",
)
check(
    "預設提示詞支援繁體中文與英文",
    "繁體中文回答" in pet.AI_CONFIG_TEMPLATE["system_prompt"]
    and "英文回答" in pet.AI_CONFIG_TEMPLATE["system_prompt"],
)

# [AI-NOTE][功能區塊] 輸入計數、插圖獎勵與 InputMonitor 測試：驗證 50 次門檻、GIF 切換與還原，以及僅統計按下事件
_input_count = 0
for _ in range(49):
    _input_count, _reward_due = pet.advance_input_count(_input_count)
check("49 次輸入尚未兌換插圖", _input_count == 49 and not _reward_due)
_input_count, _reward_due = pet.advance_input_count(_input_count)
check("第 50 次輸入兌換插圖並重設計數", _input_count == 0 and _reward_due)

p.input_count = 49
_reward_calls = []
p.show_input_illustration = lambda: _reward_calls.append(True)
p.record_input_event()
check(
    "第 50 次實際輸入觸發插圖",
    p.input_count == 0
    and len(_reward_calls) == 1
    and p._input_counter_strip.text() == "0",
)
del p.show_input_illustration

with tempfile.TemporaryDirectory() as temp_dir:
    _pics_dir = os.path.join(temp_dir, "assets", "pics")
    os.makedirs(_pics_dir)
    open(os.path.join(_pics_dir, "sample.png"), "wb").close()
    _saved_resource_path = p._resource_path
    _saved_asset_path = p._asset_path
    try:
        p._resource_path = temp_dir
        p._asset_path = os.path.join(temp_dir, "assets")
        p.switch_to_gif(0)
        p.show_input_illustration()
        check(
            "產生插圖時切換到連續繪製 GIF",
            p.current_gif_index == 3 and p._input_illustration_timer._started == 5000,
        )
        check(
            "輸入計數插圖顯示在桌寵頭頂",
            p._input_reward_popup._pos
            == (
                p.pos().x()
                + (p.width() - p._input_reward_popup.width()) // 2,
                p.pos().y() - p._input_reward_popup.height() - 8,
            ),
        )
        check(
            "插圖初始大小隨桌寵縮放",
            p._input_reward_popup._pixmap.width() == round(240 * p.scale_factor),
        )
        p.scale_factor = 0.5
        p._refresh_input_illustration_popup()
        check("縮小桌寵時插圖同步縮小", p._input_reward_popup._pixmap.width() == 120)
        p.scale_factor = 1.5
        p._refresh_input_illustration_popup()
        p._pos = (600, 700)
        p.moveEvent(None)
        check(
            "桌寵移動時插圖跟隨頭頂位置",
            p._input_reward_popup._pos
            == (
                p.pos().x()
                + (p.width() - p._input_reward_popup.width()) // 2,
                p.pos().y() - p._input_reward_popup.height() - 8,
            ),
        )
        p._finish_input_illustration()
        check("繪圖 GIF 播放後恢復原本動作", p.current_gif_index == 0)
    finally:
        p._resource_path = _saved_resource_path
        p._asset_path = _saved_asset_path
        p._input_illustration_timer.stop()
        if p._input_reward_popup is not None:
            p._input_reward_popup.close()


class _InputSignal:
    def __init__(self):
        self.count = 0

    def emit(self):
        self.count += 1


_signal = _InputSignal()
_bridge = type("_Bridge", (), {"input_detected": _signal})()
_monitor = pet.InputMonitor(_bridge)
_monitor._on_key_press("sensitive-key-value")
_monitor._on_mouse_click(123, 456, "left-button", False)
_monitor._on_mouse_click(123, 456, "left-button", True)
check("輸入監聽只計算按下事件", _signal.count == 2)

# [AI-NOTE][功能區塊] 上層目錄 API 設定備援與 ERROR.TXT 脫敏日誌測試：驗證原始碼上層讀取與金鑰遮蔽
with tempfile.TemporaryDirectory() as temp_dir:
    parent_config_path = os.path.join(temp_dir, pet.AI_CONFIG_FILE)
    nested_source_dir = os.path.join(temp_dir, "-")
    os.mkdir(nested_source_dir)
    with open(parent_config_path, "w", encoding="utf-8") as f:
        json.dump({"api_key": "test-key", "model": "test-model"}, f)
    saved_data_dir = p._data_dir
    saved_resource_path = p._resource_path
    saved_config_dir = p._config_dir
    try:
        p._data_dir = nested_source_dir
        p._resource_path = nested_source_dir
        p._config_dir = os.path.join(nested_source_dir, "config")
        fallback_config = p.load_ai_config()
        check(
            "原始碼啟動可讀取上一層 API 設定",
            fallback_config.get("api_key") == "test-key"
            and fallback_config.get("model") == "test-model",
        )
    finally:
        p._data_dir = saved_data_dir
        p._resource_path = saved_resource_path
        p._config_dir = saved_config_dir

    with tempfile.TemporaryDirectory() as temp_dir:
        error_log_path = os.path.join(temp_dir, "ERROR.TXT")
        worker = pet.AIWorker(
            "https://api.example.test/v1",
            "dummy-test-key",
            "test-model",
            [],
            log_path=error_log_path,
        )
        worker._write_error_log(RuntimeError("request failed: dummy-test-key"))
        error_log = open(error_log_path, encoding="utf-8").read()
        check(
            "AI 錯誤記錄包含模型與端點",
            "test-model" in error_log and "https://api.example.test/v1" in error_log,
        )
        check(
            "AI 錯誤記錄會遮蔽 API 金鑰",
            "dummy-test-key" not in error_log and "[REDACTED]" in error_log,
        )

# [AI-NOTE][功能區塊] openai-agents 請求模擬測試：替換 Runner.run 驗證 instructions、角色、圖片 input_image、PDF input_file、逾時、工具擴充點與回應解析
import ai as ai_module

_captured_runs = []


class _FakeRunResult:
    def __init__(self, output):
        self.final_output = output


async def _fake_runner_run(agent, items, max_turns=10, **kwargs):
    _captured_runs.append((agent, items, max_turns))
    return _FakeRunResult("模型回覆")


async def _failing_runner_run(agent, items, max_turns=10, **kwargs):
    raise RuntimeError("upstream failed: dummy-key")


_original_runner_run = ai_module.Runner.run
_test_messages = [
    {"role": "system", "content": "使用繁體中文回答"},
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好呀"},
    {
        "role": "user",
        "content": [
            {
                "type": "image_url",
                "image_url": {"url": "data:image/png;base64,aW1hZ2U="},
            },
            {
                "type": "inline_data",
                "mime_type": "application/pdf",
                "data": "cGRm",
            },
            {"type": "text", "text": "圖片裡有什麼？"},
        ],
    },
]
_unused_log = os.path.join(tempfile.gettempdir(), "unused-error-test.txt")
ai_module.Runner.run = _fake_runner_run
try:
    _worker = pet.AIWorker(
        "https://generativelanguage.googleapis.com/v1beta/openai",
        "dummy-key",
        "gemini-3.5-flash",
        _test_messages,
        log_path=_unused_log,
        stream=False,
    )
    _created_clients = []
    _original_create_client = _worker._create_client

    def _record_client():
        client = _original_create_client()
        _created_clients.append(client)
        return client

    _worker._create_client = _record_client
    _reply = []
    _worker.finished.connect(lambda text, error: _reply.append((text, error)))
    _worker.run()

    _tool_worker = pet.AIWorker(
        "https://api.example.test/v1",
        "dummy-key",
        "test-model",
        [{"role": "user", "content": "hi"}],
        log_path=_unused_log,
        tools=[ai_module.Agent(name="fake-tool-holder").as_tool("fake_tool", "fake")],
        stream=False,
    )
    _tool_worker.run()
finally:
    ai_module.Runner.run = _original_runner_run

_agent, _items, _max_turns = _captured_runs[0]
check("請求使用 OpenAIChatCompletionsModel", isinstance(_agent.model, ai_module.OpenAIChatCompletionsModel))
check("system 訊息轉為 Agent instructions", _agent.instructions == "使用繁體中文回答")
check(
    "user／assistant 角色保留",
    _items[0] == {"role": "user", "content": "你好"}
    and _items[1] == {"role": "assistant", "content": "你好呀"},
)
check(
    "base64 圖片轉為 input_image",
    _items[2]["content"][0]
    == {"type": "input_image", "image_url": "data:image/png;base64,aW1hZ2U=", "detail": "auto"},
)
check(
    "PDF 轉為 input_file data URL",
    _items[2]["content"][1]["type"] == "input_file"
    and _items[2]["content"][1]["file_data"] == "data:application/pdf;base64,cGRm"
    and _items[2]["content"][1]["filename"].endswith(".pdf"),
)
check("文字轉為 input_text", _items[2]["content"][2] == {"type": "input_text", "text": "圖片裡有什麼？"})
check(
    "client 使用設定的 base_url 與逾時",
    str(_created_clients[0].base_url).rstrip("/")
    == "https://generativelanguage.googleapis.com/v1beta/openai"
    and _created_clients[0].timeout == 60,
)
check("無工具時單輪請求", _max_turns == 1 and _agent.tools == [])
check("預設工具列表為空", ai_module.ai_tools.get_tools() == [])
check("有工具時掛載並允許多輪", len(_captured_runs[1][0].tools) == 1 and _captured_runs[1][2] == ai_module.MAX_TOOL_TURNS)
# 測試用 pyqtSignal mock 為類別層級共用，只檢查第一筆回覆
check("模型回覆解析成功", _reply[:1] == [("模型回覆", "")])

# base_url 檢查：Gemini 原生端點需提示使用者修改
try:
    ai_module.validate_base_url("https://generativelanguage.googleapis.com/v1beta")
    _native_rejected = False
except ValueError as _e:
    _native_rejected = "v1beta/openai" in str(_e)
check("Gemini 原生端點會要求改 base_url", _native_rejected)
check(
    "OpenAI 相容端點通過檢查",
    ai_module.validate_base_url("https://generativelanguage.googleapis.com/v1beta/openai/")
    == "https://generativelanguage.googleapis.com/v1beta/openai"
    and ai_module.validate_base_url("http://localhost:11434/v1") == "http://localhost:11434/v1",
)

# 錯誤路徑：回傳錯誤訊息並寫入已脫敏的 ERROR.TXT
with tempfile.TemporaryDirectory() as temp_dir:
    _err_log = os.path.join(temp_dir, "ERROR.TXT")
    ai_module.Runner.run = _failing_runner_run
    try:
        _err_worker = pet.AIWorker(
            "https://api.example.test/v1", "dummy-key", "test-model",
            [{"role": "user", "content": "hi"}], log_path=_err_log, stream=False,
        )
        _err_reply = []
        _err_worker.finished.connect(lambda text, error: _err_reply.append((text, error)))
        _err_worker.run()
    finally:
        ai_module.Runner.run = _original_runner_run
    _err_text = open(_err_log, encoding="utf-8").read()
    check("請求失敗時回傳錯誤訊息", _err_reply and _err_reply[0][0] == "" and _err_reply[0][1])
    check("請求失敗時寫入脫敏日誌", "dummy-key" not in _err_text and "[REDACTED]" in _err_text)

    _native_log = os.path.join(temp_dir, "NATIVE.TXT")
    _native_worker = pet.AIWorker(
        "https://generativelanguage.googleapis.com/v1beta", "dummy-key", "m",
        [{"role": "user", "content": "hi"}], log_path=_native_log,
    )
    _native_reply = []
    _native_worker.finished.connect(lambda text, error: _native_reply.append((text, error)))
    _native_worker.run()
    check("原生端點不送出請求並提示修改", _native_reply and "base_url" in _native_reply[0][1])

# [AI-NOTE][功能區塊] 串流回應測試：替換 Runner.run_streamed，驗證 delta 逐段發送、非文字事件略過與最終回覆
from openai.types.responses import ResponseTextDeltaEvent as _DeltaEvent


class _FakeStreamEvent:
    def __init__(self, event_type, data):
        self.type = event_type
        self.data = data


class _FakeStreamResult:
    def __init__(self, chunks):
        self._chunks = chunks
        self.final_output = None

    async def stream_events(self):
        yield _FakeStreamEvent("agent_updated_stream_event", None)
        for chunk in self._chunks:
            yield _FakeStreamEvent(
                "raw_response_event",
                _DeltaEvent.model_construct(type="response.output_text.delta", delta=chunk),
            )
        yield _FakeStreamEvent("raw_response_event", object())
        self.final_output = "".join(self._chunks)


_streamed_calls = []


def _fake_run_streamed(agent, items, max_turns=10, **kwargs):
    _streamed_calls.append((agent, items, max_turns))
    return _FakeStreamResult(["慢慢", "來", "喔"])


_original_run_streamed = ai_module.Runner.run_streamed
ai_module.Runner.run_streamed = _fake_run_streamed
try:
    _stream_worker = pet.AIWorker(
        "https://api.example.test/v1", "dummy-key", "test-model",
        [{"role": "system", "content": "S"}, {"role": "user", "content": "hi"}],
        log_path=_unused_log,
    )
    _deltas = []
    _stream_done = []
    _stream_worker.delta.connect(lambda chunk: _deltas.append(chunk))
    _stream_worker.finished.connect(lambda text, error: _stream_done.append((text, error)))
    _stream_worker.run()
finally:
    ai_module.Runner.run_streamed = _original_run_streamed
check("預設使用串流請求", len(_streamed_calls) == 1 and _streamed_calls[0][2] == 1)
check("串流逐段發送文字 delta", _deltas[-3:] == ["慢慢", "來", "喔"])
check("串流完成後回傳完整回覆", ("慢慢來喔", "") in _stream_done)

# [AI-NOTE][功能區塊] 稱謂提示詞、歷史裁剪、短氣泡、圖片題與思考表情測試
# ============ 使用者性別與稱謂 ============
_gender_file = os.path.join(p._config_dir, pet.GENDER_FILE)
_gender_backup = None
if os.path.exists(_gender_file):
    _gender_backup = open(_gender_file, encoding="utf-8").read()
    os.remove(_gender_file)
check("未設定性別時返回 None", p._load_gender() is None)
p.set_gender("女")
check("設定性別後已儲存", p._load_gender() == "女")
_female_addr = pet.GENDER_ADDRESS["女"]
check("女性稱謂不為空", bool(_female_addr))
check("女性提示詞含稱謂", _female_addr in p._build_system_prompt())
p.set_gender("男")
_male_addr = pet.GENDER_ADDRESS["男"]
check("男性稱謂不為空", bool(_male_addr))
check("男性提示詞含稱謂", _male_addr in p._build_system_prompt())
check("男女稱謂不同", _male_addr != _female_addr)
p.gender = None
check('未設性別時叫"主人"', "主人" in p._build_system_prompt())
if _gender_backup is None:
    if os.path.exists(_gender_file):
        os.remove(_gender_file)
else:
    open(_gender_file, "w", encoding="utf-8").write(_gender_backup)


class _MouseEvent:
    def __init__(self, button, position):
        self._button = button
        self._position = position

    def button(self):
        return self._button

    def globalPosition(self):
        class _Position:
            def __init__(self, point):
                self._point = point

            def toPoint(self):
                return self._point

        return _Position(self._position)

    def accept(self):
        pass


_original_switch_to_gif = p.switch_to_gif
_shown_gifs = []
p.switch_to_gif = lambda index: _shown_gifs.append(index)
p.press_position = pet.QPoint(100, 100)
p.double_click_index = 3
p.is_dragging = False
p.mouseReleaseEvent(
    _MouseEvent(pet.Qt.MouseButton.LeftButton, pet.QPoint(100, 100))
)
check(
    "單擊等待雙擊判定後才播放表情",
    p.single_click_timer._started == 450 and not _shown_gifs,
)
p.mouseDoubleClickEvent(
    _MouseEvent(pet.Qt.MouseButton.LeftButton, pet.QPoint(100, 100))
)
check(
    "雙擊取消單擊表情並播放指定動作",
    p.single_click_timer._started is None and _shown_gifs == [3],
)
p.switch_to_gif = _original_switch_to_gif
p.single_click_timer.stop()
p.click_recovery_timer.stop()
p._double_click_on = False
p._suppress_next_release = False


history = [{"role": "system", "content": "s"}] + [
    {"role": "user", "content": str(i)} for i in range(5)
]
t = pet.trim_history(history, 3)
check("trim_history 保留 system", len(t) == 4 and t[0]["role"] == "system")
check("trim_history 只留最近3條", t[-1]["content"] == "4")
check("trim_history 空列表返回空", pet.trim_history([], 5) == [])

bubble = pet.SpeechBubble("測試氣泡", pet.QPoint(0, 0), on_click=lambda: None)
check("氣泡已建立並顯示", bubble.isVisible() if hasattr(bubble, "isVisible") else True)
bubble.close()

# open_chat 無 key 時不應建立視窗，使用隔離目錄避免讀取真實 API 設定
_ai_backup = dict(p.ai_config)
_saved_data_dir = p._data_dir
_saved_resource_path = p._resource_path
_saved_config_dir = p._config_dir
with tempfile.TemporaryDirectory() as _config_dir:
    try:
        p._data_dir = _config_dir
        p._resource_path = _config_dir
        p._config_dir = _config_dir
        p.open_chat()
        check("未配置 key 時不開啟聊天視窗", p.chat_window is None)
    finally:
        p._data_dir = _saved_data_dir
        p._resource_path = _saved_resource_path
        p._config_dir = _saved_config_dir
        p.ai_config = _ai_backup

# 圖片題解答
_tmp_img = os.path.join(os.path.dirname(os.path.abspath(pet.__file__)), "_tmp_test.jpg")
with open(_tmp_img, "w") as f:
    f.write("fake-image-bytes")
_win = pet.AIChatWindow(p, dict(_ai_backup))
_img_content = _win._build_image_content((_tmp_img, "image/jpeg"), "解這道題")
check("圖片訊息是 content 列表", isinstance(_img_content, list))
check("圖片訊息含 image_url", _img_content[0]["type"] == "image_url")
check(
    "圖片訊息 base64 字首正確",
    _img_content[0]["image_url"]["url"].startswith("data:image/jpeg;base64,"),
)
check("圖片訊息附帶題目文字", _img_content[-1]["text"] == "解這道題")
with tempfile.TemporaryDirectory() as _attachment_dir:
    _text_path = os.path.join(_attachment_dir, "notes.txt")
    with open(_text_path, "w", encoding="utf-8") as _text_file:
        _text_file.write("第一段內容")
    check("聊天室接受 TXT 文件附件", _win.attach_file(_text_path))
    _text_content = _win._build_attachment_content(
        _win._pending_attachment, "請摘要"
    )
    check(
        "TXT 附件文字及檔名加入訊息",
        "notes.txt" in _text_content[0]["text"]
        and "第一段內容" in _text_content[0]["text"]
        and _text_content[1]["text"] == "請摘要",
    )

    _docx_path = os.path.join(_attachment_dir, "notes.docx")
    _docx_xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body><w:p><w:r><w:t>段落一</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>段落二</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(_docx_path, "w") as _docx_file:
        _docx_file.writestr("word/document.xml", _docx_xml)
    check("聊天室接受 DOCX 文件附件", _win.attach_file(_docx_path))
    check(
        "DOCX 段落按順序抽取",
        _win._pending_attachment["content"] == "段落一\n段落二",
    )

    _pdf_path = os.path.join(_attachment_dir, "notes.pdf")
    with open(_pdf_path, "wb") as _pdf_file:
        _pdf_file.write(b"%PDF-1.4 test")
    check("聊天室接受 PDF 附件", _win.attach_file(_pdf_path))
    _pdf_content = _win._build_attachment_content(_win._pending_attachment, "請摘要")
    check(
        "PDF 附件轉為 Gemini inline_data",
        _pdf_content[0]["type"] == "inline_data"
        and _pdf_content[0]["mime_type"] == "application/pdf"
        and _pdf_content[1]["text"] == "請摘要",
    )

    class _DropUrl:
        def __init__(self, path):
            self.path = path

        def isLocalFile(self):
            return True

        def toLocalFile(self):
            return self.path

    class _DropMime:
        def __init__(self, path):
            self._urls = [_DropUrl(path)]

        def hasUrls(self):
            return True

        def urls(self):
            return self._urls

    class _DropEvent:
        def __init__(self, path):
            self._mime = _DropMime(path)
            self.accepted = False
            self.ignored = False

        def mimeData(self):
            return self._mime

        def acceptProposedAction(self):
            self.accepted = True

        def ignore(self):
            self.ignored = True

    _drop_event = _DropEvent(_text_path)
    _win.dragEnterEvent(_drop_event)
    _win.dropEvent(_drop_event)
    check(
        "聊天室接受文件拖放並附加",
        _drop_event.accepted
        and _win._pending_attachment["name"] == "notes.txt",
    )
# 聊天室串流顯示：delta 累加到同一則訊息，完成後以完整回覆校正並寫入歷史
_win._stream_label = None
_win._stream_text = ""
_win._on_delta("你")
_stream_bubble = _win._stream_label
_win._on_delta("好")
check("串流片段累加到同一則訊息", _stream_bubble is _win._stream_label and _stream_bubble.text() == "你好")
_win._on_reply("你好！", "")
check(
    "串流完成後以完整回覆校正並寫入歷史",
    _stream_bubble.text() == "你好！"
    and _win._stream_label is None
    and _win._history[-1] == {"role": "assistant", "content": "你好！"},
)
_win.close()
os.remove(_tmp_img)

# AI 思考表情切換
p.switch_to_gif(0)
p.set_thinking(True)
check("思考中切到 思考.gif(2)", p.current_gif_index == 2)
p.set_thinking(False)
check("思考結束恢復待機(0)", p.current_gif_index == 0)
p.switch_to_gif(1)
p.set_thinking(True)
check("再次思考切到 思考.gif(2)", p.current_gif_index == 2)
p.set_thinking(False)
check("思考結束恢復之前的表情", p.current_gif_index == 1)

# [AI-NOTE][功能區塊] 鬧鐘與倒計時排程測試：驗證單次／重複觸發、防同日重複、刪除、視窗開關與已銷毀彈窗安全跳過
# ============ 定時提醒（鬧鐘 / 倒計時） ============
mgr = p.alarm_manager
mgr._sound_enabled = False  # 測試時不出聲
mgr.alarms = []
mgr._popups = []
mgr.save()

now = time.localtime()
mgr.add_clock("每天", now.tm_hour, now.tm_min, True)
mgr.add_countdown("倒計時", 1)
mgr.alarms[-1]["seconds"] = 1
mgr.add_countdown("長倒計時", 1)
mgr.add_clock("一次性", now.tm_hour, now.tm_min, False)
check("鬧鐘管理器已建立", mgr is not None)
check("新增後共 4 個", len(mgr.alarms) == 4)
check("倒計時按分鐘換算成秒", mgr.alarms[1]["seconds"] == 1)

_pop0 = len(mgr._popups)
mgr._tick()
check("單次鬧鐘到點標記完成", mgr.alarms[-1].get("done"))
check("重複鬧鐘記錄當天", mgr.alarms[0].get("last_day") is not None)
check("重複鬧鐘未標記完成", not mgr.alarms[0].get("done"))
check("倒計時到點標記完成", mgr.alarms[1].get("done"))
check("到點觸發彈窗 +3", len(mgr._popups) == _pop0 + 3)
check("長倒計時仍進行中", not mgr.alarms[2].get("done"))

_pop1 = len(mgr._popups)
mgr._tick()
check("同一天不重複彈窗", len(mgr._popups) == _pop1)
check("長倒計時每秒遞減", mgr.alarms[2]["seconds"] == 58)

_aid = mgr.alarms[0]["id"]
mgr.remove(_aid)
check("刪除鬧鐘後剩 3 個", len(mgr.alarms) == 3)

p.open_alarm_window()
check("開啟定時提醒視窗", p.alarm_window is not None)
if p.alarm_window is not None:
    p.alarm_window.close()
check("關閉視窗後引用置空", p.alarm_window is None)
mgr.alarms = []
mgr.save()


# 已關閉並銷燬的彈窗不應導致報錯
class _DeadPopup:
    def isHidden(self):
        raise RuntimeError("wrapped C/C++ object has been deleted")


mgr._popups = [_DeadPopup()]
mgr.show_popup("測試", "內容")
check("已銷燬彈窗被安全跳過", len(mgr._popups) == 1)
mgr._popups = []

print()
print("ALL PASSED" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
