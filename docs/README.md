# 照顧員桌寵（PyQt6）

一個常駐桌面的 GIF 桌寵，提供主題設定、定時提醒、輸入計數、剪貼簿轉譯，以及可選用的 AI 聊天與圖片問答（任意 OpenAI 相容 API）。

## 環境與啟動

- Windows 10/11
- Python 3.13（64 位元）

在專案根目錄執行：

```powershell
py -3.13(或以上) -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\pet.py
```

使用 `start_pet.bat`。它會依序使用專案內 `.venv`、專案上一層的舊版 `.venv`，最後才嘗試系統 `PATH` 中的 Python，並在背景啟動前檢查 PyQt6。若檢查失敗，視窗會顯示錯誤及安裝指令。若使用系統 Python，請先確認它已安裝 `requirements.txt` 中的依賴。

## 基本操作

| 操作 | 效果 |
| --- | --- |
| 左鍵拖曳 | 移動桌寵；可移至副螢幕 |
| 左鍵單擊 | 隨機播放害羞、思考或驚訝表情，約 2 秒後恢復 |
| 左鍵雙擊 | 在待機與設定面板指定的 GIF 動作間切換 |
| 滑鼠滾輪 | 縮放桌寵，範圍為原始尺寸的 0.5 到 2 倍 |
| 右鍵 | 開啟聊天、定時提醒、設定或退出選單 |

對話氣泡彈出時會依桌寵所在螢幕調整位置，避免超出可用範圍；靠近螢幕右側時會嘗試移到桌寵左側。

## 設定面板

右鍵桌寵並選擇「設定」，可集中調整：

- 對話框、輸入計數器、思考與驚訝符號底色：純白、溫柔米白、柔和淺藍、淡雅嫩綠、粉紅、深色，或使用自選底色。
- 左鍵雙擊動作：待機、害羞、思考、端茶或驚訝。
- 稱呼：未設定時稱「主人」；男性設定稱「你」，女性設定稱「妳」。
- Windows 開機自啟、輸入計數與插圖、剪貼簿網址／十六進制轉譯。
- 重置桌寵位置與大小。

設定會寫入程式旁的 `config/settings.json`；座標偏移使用 `config/offsets.json`。右鍵選單只保留常用入口。

## 輸入計數與剪貼簿

啟用輸入計數後，程式只累計鍵盤按下與滑鼠點擊次數，不讀取或保存按鍵內容、滑鼠座標。每累計 50 次會播放端茶動作並顯示一張隨機插圖。

剪貼簿轉譯預設關閉，需在設定面板啟用。複製含 `%XX` 的網址或文字，或符合 UTF-8 的純十六進制、`0x`、`\x` 格式內容時，程式會嘗試解碼並在桌寵氣泡顯示結果；點擊氣泡可將完整解碼文字複製回剪貼簿。一般文字不會被改寫。

## 定時提醒

右鍵選擇「定時提醒」，可建立指定時間的一次性／每日鬧鐘，或 1 至 999 分鐘的倒計時；提醒可填寫內容、查看及刪除。尚未完成的提醒會保存於 `config/alarms.json`。

## AI 聊天

聊天視窗透過 `openai-agents` 呼叫任意 OpenAI 相容的 Chat Completions API（預設 Gemini），支援文字聊天、圖片與 PDF 問答，以及文件文字分析，請求在背景執行，回覆預設以串流方式逐字顯示。可將單一檔案拖進聊天室，或按「附件」選取；支援 PNG、JPG、JPEG、BMP、GIF、PDF、DOCX、TXT、MD、CSV、JSON，單檔上限 15 MB。圖片與 PDF 傳送檔案內容，DOCX 與文字檔會抽取文字；不支援的格式不會送出。只有使用 AI 聊天時才需要網路與有效 API 金鑰；空白金鑰不會妨礙桌寵本身啟動。

設定檔範本實際名稱為 `config/ai_config.example.json`。第一次執行會在 `config/` 建立內建預設的 `ai_config.json`；要啟用 AI，先複製範本並編輯金鑰：

```powershell
Copy-Item 'config\ai_config.example.json' 'config\ai_config.json'
```

在新檔填入 `api_key`。`base_url`、文字模型、視覺模型、角色提示詞、對話歷史上限與 `stream`（串流回應，預設 `true`；若相容端點不支援串流可改為 `false`）也可在 JSON 中調整。角色預設為語氣溫柔、簡短回應的「照顧員」。請勿分享含真實金鑰的 `ai_config.json`；AI 錯誤紀錄會遮蔽金鑰與 URL 查詢字串。

> **重要：`base_url` 必須是 OpenAI 相容端點。** 舊版使用的 Gemini 原生端點 `https://generativelanguage.googleapis.com/v1beta` 已不再支援，請改為 `https://generativelanguage.googleapis.com/v1beta/openai`，否則聊天時會直接提示修改。

常見 `base_url` 範例：

| 供應商 | base_url |
| --- | --- |
| Gemini | `https://generativelanguage.googleapis.com/v1beta/openai` |
| OpenAI | `https://api.openai.com/v1` |
| OpenRouter | `https://openrouter.ai/api/v1` |

圖片以 `image_url`（base64 data URL）送出；PDF 等檔案以 Chat Completions `file` 內容送出，部分相容端點可能不支援檔案輸入。openai-agents 的 tracing 預設停用，對話內容不會上傳至 OpenAI 追蹤服務。

## 專案內容

```text
src/                桌寵、AI、聊天、鬧鐘、剪貼簿與設定面板
tests/              離線邏輯測試
assets/gif/         待機、害羞、思考、端茶、驚訝五種動畫
assets/pics/        輸入計數達標時隨機顯示的插圖
config/             AI 範本、座標資料與執行時設定
docs/               使用、功能與打包說明
```

詳見 [功能清單](features.md)、[專案架構](architecture.md)、[分享及打包指南](packaging.md) 與[開源沿用對照表](open-source-attribution.md)。分享前請閱讀打包指南並排除個人設定與金鑰。

## 建置 exe

在專案根目錄安裝 PyInstaller 並建置：

```powershell
py -3.13 -m pip install pyinstaller
pyinstaller --clean --noconfirm --onefile --windowed --name "Caregiver-AI-Pet" --add-data "assets;assets" --distpath . --workpath build src/pet.py
```

執行檔會輸出至專案根目錄。發佈時，將 `config/offsets.json` 與 `config/ai_config.example.json` 放在 exe 旁的 `config/` 子目錄；不要附上自己的 `ai_config.json`。更多安全檢查及收件者操作步驟見 [打包說明](packaging.md)。


## 版權與聲明 (Copyright & Disclaimer)

### 專案性質

本專案為學習與競賽作品，僅供個人學習、技術展示與非商業用途使用，與米哈游、HoYoverse 及下列上游作者沒有合作或背書關係。

### 開源沿用

本專案不是從零開發，程式碼改作自以下專案：

- **直接來源：** mtdybczjsy 的「小蕾米桌宠源码（PyQt6）」（[remilia-desktop-pet](https://github.com/wrwktwp2vt-cloud/remilia-desktop-pet)、[後續版本](https://github.com/todaywish945-ux/-)）。未找到涵蓋桌寵程式的授權條款。⚠️ 待確認：取得原作者書面同意。
- **間接來源：** ZanyZebra 的 [Little-Remielle](https://github.com/ZanyZebra1127/Little-Remielle)，採 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。mtdybczjsy 的版本由此還原並移植至 PyQt6。

署名：

> 本專案部分程式改作自 [Little-Remielle](https://github.com/ZanyZebra1127/Little-Remielle)，Copyright (c) 2026 ZanyZebra，依 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 授權使用，原作按現狀提供、不附任何擔保。
> 已修改：先由 mtdybczjsy 移植至 PyQt6 並擴充，再由本團隊改寫主視窗與對話氣泡、更換角色素材並新增功能。原作者未對本專案背書。

修改範圍：

- **大致沿用：** 定時提醒。
- **改寫：** 桌寵主視窗、聊天視窗、AI 請求與常數設定。
- **團隊新增：** 設定面板、剪貼簿轉譯、輸入計數與插圖、多螢幕定位、附件處理、串流回覆。

逐檔對照、授權狀況與核算方法見[開源沿用與原創聲明對照表](open-source-attribution.md)。

先前版本的聲明提到參考 [`remielle-codex-pet`](https://github.com/HanaAyane/remielle-codex-pet)。經查該專案沒有程式碼，本專案目前版本也未使用其素材；⚠️ 待確認：團隊是否在其他方面參考過該專案。

### 美術素材

目前使用的五個角色動畫與兩張插圖由【繪者】繪製，無特別參考對象，也不是上游素材。⚠️ 待確認：繪者是否為參賽隊員（若不是，需取得書面同意），以及是否使用 AI 工具。

### AI 輔助

部分程式碼與文件使用 AI 工具輔助生成與調校。⚠️ 待確認：工具名稱與使用範圍。

### 使用邊界

- **署名：** 分享源自 Little-Remielle 的部分時，須保留上方署名、來源與授權連結，並標示修改。
- **非商業：** 源自 Little-Remielle 的部分，不得以商業利益或金錢報酬為主要目的使用。
- **相同方式分享：** 對 Little-Remielle 的改作（主要在 `src/pet.py` 與 `src/chat.py`）公開分享時，須採 CC BY-NC-SA 4.0 或其相容授權，且不得另加限制。
- 源自 mtdybczjsy 的部分，權利屬原作者，本團隊無權代為授權。
- 團隊獨立新增的模組與美術素材目前未發布通用授權；如需使用，請先聯繫本團隊。
- 引用或改作本專案時，請保留上述來源與團隊署名，且不得暗示獲得上游作者、本團隊或競賽主辦單位的背書。
