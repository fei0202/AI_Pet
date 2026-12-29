# 開源沿用與原創聲明對照表

核算基準：`main` 分支 `056ff4b`（2026-12-20），核算日期 2026-12-29。

本文件整理 git 紀錄與公開倉庫可以查到的事實，不是法律意見。標示「⚠️ 待確認」的項目，請在交件前由團隊確認後改寫。

## 一、結論

1. 本專案的程式起點是 mtdybczjsy 的「小蕾米桌宠源码（PyQt6）」。本倉庫最早 5 個提交（`a8b11fd` 至 `866c8f8`，2026-08-06 至 08-12）就是該專案的原始提交，雜湊值完全相同。團隊的第一個提交是 `1aede88`（2026-11-08）。
2. mtdybczjsy 的版本又源自 ZanyZebra 的 Little-Remielle（PyQt5），原始碼檔頭寫明是「從打包版反編譯還原」。
3. HanaAyane/remielle-codex-pet 不是程式碼來源。它的完整 git 歷史沒有 Python 程式碼，與本倉庫的交集只有早期版本用過的 7 個 GIF。

## 二、來源關係與授權

```text
《絕區零》角色與素材（米哈游／HoYoverse）、森哈_Yeah（GIF，依 Little-Remielle README）
  ├─ ZanyZebra1127/Little-Remielle（2026-07-31，PyQt5）
  │    └─ mtdybczjsy「小蕾米桌宠源码」（2026-08-06，PyQt6，加入 AI 聊天、提醒等）
  │         └─ 本專案（2026-11-08 起由團隊改作）
  └─ HanaAyane/remielle-codex-pet（2026-08-02，Codex 素材包，沒有程式碼）
```

| 來源 | 與本專案的關係 | 授權狀況（2026-12-29 查得） |
| --- | --- | --- |
| [ZanyZebra1127/Little-Remielle](https://github.com/ZanyZebra1127/Little-Remielle) | 間接上游。主視窗的拖曳、縮放、GIF 播放、設定存取，以及對話氣泡的動畫可追溯至此 | [CC BY-NC-SA 4.0](https://github.com/ZanyZebra1127/Little-Remielle/blob/main/LICENSE)：須署名並標示修改、限非商業、改作須以相同條款分享 |
| mtdybczjsy「小蕾米桌宠源码」 | 直接上游。`a8b11fd` 見於 [wrwktwp2vt-cloud/remilia-desktop-pet](https://github.com/wrwktwp2vt-cloud/remilia-desktop-pet)；全部 5 個提交見於 [todaywish945-ux/-](https://github.com/todaywish945-ux/-) | **未找到涵蓋桌寵程式的授權條款。** README 只提到「开源自用即可」。todaywish945-ux/- 後來加入的 `engine/` 採 GPL-3.0，本專案沒有使用該部分 |
| [HanaAyane/remielle-codex-pet](https://github.com/HanaAyane/remielle-codex-pet) | 未發現程式沿用。7 個 GIF 與 Little-Remielle 的檔案完全相同，本專案目前版本已不使用 | 沒有通用授權。[ASSET-USAGE.md](https://github.com/HanaAyane/remielle-codex-pet/blob/main/ASSET-USAGE.md) 僅允許有限的非商業署名使用，且不涵蓋米哈游素材 |

### 授權上尚未解決的問題

- ⚠️ **mtdybczjsy 的授權。** 公開在 GitHub 不等於授權他人改作。建議取得書面同意，並保存紀錄。
- ⚠️ **相同方式分享。** 源自 Little-Remielle 的部分受 CC BY-NC-SA 4.0 約束。團隊不宜對這些部分另加更嚴格的限制，也不能宣告為團隊獨有。
- ⚠️ **PyQt6 與非商業條款。** PyQt6 的開源版採 GPL-3.0，而 GPL 不允許附加「限非商業」的限制。把兩者打包成 exe 公開散布是否合規，需要向熟悉授權的人確認。
- ⚠️ **舊版仍可公開下載。** 標籤 V0.5 與 V0.9 的原始碼仍含上游的《絕區零》相關素材（V0.5 為 GIF 與插圖，V0.9 為插圖），git 歷史也保留這些檔案。v1.0 與目前版本已移除。

## 三、程式碼對照表

分類標準：以函式為單位，與上游最後一版 `866c8f8` 比較。比較前先去除註解、排版與繁簡差異，所以 Ruff 排版與繁體化不會被算成團隊創作。

- **沿用**：相似度 0.9 以上。
- **改寫**：上游有對應函式，但相似度低於 0.9（包含幾乎重寫的）。
- **全新**：上游沒有對應函式。

| 檔案 | 判定 | 沿用 | 改寫 | 全新 | 說明 |
| --- | --- | ---: | ---: | ---: | --- |
| `src/alarm.py` | 沿用 | 20 個／284 行 | 1 個／6 行 | 0 | 幾乎整份沿用，團隊修正了提醒 ID 重複的問題 |
| `src/pet.py` | 改寫 | 15 個／180 行 | 18 個／379 行 | 26 個／252 行 | 見下方細項 |
| `src/chat.py` | 改寫 | 6 個／162 行 | 4 個／104 行 | 8 個／169 行 | 視窗與氣泡沿用；附件、拖放、DOCX 抽取、串流顯示為全新 |
| `src/ai.py` | 大幅改寫 | 1 個／5 行 | 2 個／34 行 | 5 個／147 行 | 保留 `AIWorker` 執行緒的架構與 `trim_history`，請求邏輯改用 openai-agents |
| `src/constants.py` | 改寫 | — | — | — | 沒有函式。沿用常數結構，內容（動畫清單、稱謂、模型、提示詞）已更換 |
| `src/settings_window.py` | 全新 | 0 | 0 | 8 個／143 行 | 上游沒有設定面板 |
| `src/clipboard_hex.py` | 全新 | 0 | 0 | 7 個／76 行 | 上游沒有此功能 |
| `src/dialogs.py` | 全新 | 0 | 0 | 1 個／30 行 | 置頂訊息視窗 |
| `src/ai_tools.py` | 全新 | 0 | 0 | 1 個／3 行 | 預留位置，目前沒有功能 |
| **`src/` 合計** | | **42 個／631 行** | **25 個／523 行** | **56 個／820 行** | 占函式行數 32%／26%／42% |

行數只計函式本體，不含匯入、類別宣告與常數。「全新」指相對於上游，不代表未使用 AI 工具。

其他檔案：

| 檔案 | 判定 | 說明 |
| --- | --- | --- |
| `tests/test_logic.py` | 沿用並擴充 | 函式 137 個沿用、3 個改寫、30 個全新（含模擬 Qt 的小型函式） |
| `config/offsets.json` | 改寫 | 沿用格式，更換檔名與數值 |
| `config/ai_config.example.json` | 改寫 | 沿用欄位，更換端點、模型與提示詞，新增 `stream` |
| `start_pet.bat` | 全新 | 上游沒有此檔 |
| `docs/README.md` | 改寫 | 由上游 README 改寫，仍有部分段落結構相近 |
| `docs/` 其他文件 | 全新 | 團隊加入 |

### `src/pet.py` 細項

- **沿用**：GIF 切換、滑鼠按下／拖曳／放開／雙擊、滾輪縮放、偏移載入、開機自啟的登錄檔讀寫、稱呼存取、開啟聊天與提醒視窗。
- **改寫**：初始化、畫面更新、設定存取、AI 設定載入、稱呼詢問視窗、氣泡顯示、右鍵選單、退出流程。
- **全新**：輸入計數與計數條、計數插圖的顯示與定位、多螢幕定位、主題配色、剪貼簿轉譯串接。
- **可追溯至 Little-Remielle**：16 個同名函式，包括 `switch_to_gif`、`wheelEvent`、`mouseMoveEvent`、`update_frame`、`save_settings`。

`src/chat.py` 的 `SpeechBubble` 淡入淡出動畫，也與 Little-Remielle 的 `DrawResultPopup` 相近。

### 與 `git blame` 的差異

`git blame -w -M -C -C -C` 會把繁體化與 Ruff 重新排版的行算給修改者，因此低估沿用比例。例如 `src/alarm.py` 只有 205／357 行歸給 mtdybczjsy，但函式比對顯示 21 個函式中有 20 個內容相同或幾乎相同。各檔歸給 mtdybczjsy 的行數為：`pet.py` 328／1007、`chat.py` 158／510、`alarm.py` 205／357、`ai.py` 21／236、`constants.py` 10／44、`settings_window.py` 5／187，其餘 `src/` 檔案為 0。

### 使用套件

| 套件 | 授權（依 PyPI，2026-12-29） |
| --- | --- |
| PyQt6 | GPL-3.0-only（另有商業授權） |
| pynput | LGPLv3 |
| openai-agents | MIT |

## 四、美術素材：待團隊確認

目前的 7 個檔案都由 HoshizoraImpact 提交，與上游素材不同。git 紀錄只能證明由誰提交，**不能證明由誰繪製，也看不出是否使用 AI 或參考圖**。

| 素材 | 已知事實 | ⚠️ 需要確認 |
| --- | --- | --- |
| `assets/gif/待機.gif`、`害羞.gif`、`思考.gif`、`端茶.gif`、`驚訝.gif` | 2026-12-04 加入初版，12-16 換成目前版本；檔案註記顯示用 ezgif.com 編輯過 | 繪者是誰；角色設計是否有參考對象；初版到目前版本是否用 AI 重繪或上色，若有，用哪個工具；是否保留草稿或原始檔 |
| `assets/pics/1.png`、`2.png`（狗、白鼠插圖） | 2026-12-16 加入；檔案資訊顯示用 Online-Convert 轉檔 | 繪者是誰；是否為團隊成員原創；是否有參考圖或使用 AI |

舊版素材（小蕾米 GIF 7 個、「虚狩绘本」插圖 15 張、`favicon.ico`、作者圖片）都來自上游，不是團隊原創。目前版本已不含這些檔案。

## 五、2027 Coding101 規則對照

依據：[2027 Coding101 比賽辦法 PDF](https://be.cycu.edu.tw/wp-content/uploads/2027coding101比賽辦法_1_07161649139.pdf)（中原大學轉載的 2027 版本）。⚠️ [2027 官網](https://sites.google.com/g.nccu.edu.tw/2027coding101/index)只讀到首頁，未能讀到「競賽資訊」頁，請再核對官網是否有更新。此處沒有使用 2026 規則。

| 規則 | 對本專案的意義 |
| --- | --- |
| 作品說明文件：基於其他開源專案或成員過去作品修改者，「必須明確宣告使用與修改範圍」；未宣告經檢舉且情節重大，得取消獲獎資格 | 必須宣告 mtdybczjsy 與 ZanyZebra 兩個來源，以及第三節的範圍 |
| 注意事項第 5 點：除文件中明確宣告者（含生成式 AI 或既有作品）外，須為原創 | 沿用程式與 AI 生成內容都要列出，美術也適用 |
| 注意事項第 6 點：不得侵害他人智慧財產權，引用他人智慧財產需取得書面同意 | mtdybczjsy 的書面同意尤其重要 |
| 注意事項第 4 點：初賽及複賽期間，作品中不得揭露學校及指導教授等資訊 | 填寫聲明與繪者資料時不要寫出學校 |

初賽交件截止為 2027-01-10 23:59。

## 六、可直接用於作品說明文件的文字

> 本作品的桌寵程式改作自 mtdybczjsy 的「小蕾米桌宠源码（PyQt6）」，該專案源自 ZanyZebra 的 Little-Remielle（CC BY-NC-SA 4.0）。定時提醒模組大致沿用；主視窗、聊天視窗與 AI 請求模組經團隊改寫。設定面板、剪貼簿轉譯、輸入計數、附件處理與串流回覆為團隊新增。【mtdybczjsy 授權：待確認】
>
> 角色動畫與插圖由【繪者】繪製，【是否使用 AI 工具及用途】。
