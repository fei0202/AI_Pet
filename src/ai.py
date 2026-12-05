# -*- coding: utf-8 -*-
"""AI 聊天邏輯：openai-agents 後臺請求執行緒（OpenAI 相容端點）+ 訊息歷史裁剪"""

import asyncio
import datetime
import mimetypes
import os
import re
import traceback
import urllib.parse

from agents import Agent, OpenAIChatCompletionsModel, Runner, set_tracing_disabled
from openai import APIStatusError, AsyncOpenAI
from openai.types.responses import ResponseTextDeltaEvent
from PyQt6.QtCore import QThread, pyqtSignal

import ai_tools

# [AI-NOTE][功能區塊] 停用 openai-agents tracing：非 OpenAI 端點無對應金鑰，且避免對話內容上傳至 OpenAI
set_tracing_disabled(True)

# [AI-NOTE][功能區塊] API 逾時設定、工具迴圈上限與對話歷史裁剪：保留首筆 system 提示詞並截留最近 max_history 筆訊息
REQUEST_TIMEOUT_SECONDS = 60
MAX_TOOL_TURNS = 4
GEMINI_NATIVE_HOST = "generativelanguage.googleapis.com"
GEMINI_OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"


def trim_history(history, max_history):
    """保留首條 system 訊息 + 最近 max_history 條對話訊息"""
    if not history:
        return history
    return [history[0]] + history[1:][-max_history:]


# [AI-NOTE][功能區塊] base_url 檢查：只驗證不改寫；偵測到 Gemini 原生端點時要求使用者改為 OpenAI 相容端點
def validate_base_url(base_url):
    """檢查 base_url 是否為 OpenAI 相容端點，回傳去除結尾斜線的網址"""
    base_url = (base_url or "").strip()
    if not base_url:
        raise ValueError("config/AI配置.json 的 base_url 未填寫")
    parsed = urllib.parse.urlsplit(base_url)
    if parsed.netloc.lower() == GEMINI_NATIVE_HOST and "/openai" not in parsed.path:
        raise ValueError(
            "base_url 目前是 Gemini 原生端點，已不再支援；請將 config/AI配置.json 的 "
            "base_url 改為 {}".format(GEMINI_OPENAI_BASE_URL)
        )
    return base_url.rstrip("/")


# [AI-NOTE][功能區塊] 背景請求執行緒（AIWorker）：在 QThread 中以 openai-agents Runner 呼叫 OpenAI 相容 Chat Completions；串流模式以 delta 訊號逐段回傳文字，完成後以 finished 訊號回傳完整結果
class AIWorker(QThread):
    """後臺執行緒透過 openai-agents 呼叫 OpenAI 相容 API，避免阻塞介面"""

    # delta：串流文字片段；finished：(完整回覆, 錯誤訊息)
    delta = pyqtSignal(str)
    finished = pyqtSignal(str, str)

    def __init__(
        self,
        base_url,
        api_key,
        model,
        messages,
        parent=None,
        log_path=None,
        tools=None,
        stream=True,
    ):
        super().__init__(parent)
        self._base_url = (base_url or "").strip().rstrip("/")
        self._api_key = api_key
        self._model = model
        self._messages = messages
        # [AI-NOTE][功能區塊] 工具擴充點：未指定時由 ai_tools.get_tools() 提供（目前為空列表）
        self._tools = list(ai_tools.get_tools() if tools is None else tools)
        self._stream = bool(stream)
        # [AI-NOTE][2.4 檢查] 日誌路徑備援：未傳入 log_path 時預設寫入 src/ERROR.TXT；由 DesktopPet 建立時會覆寫為專案根目錄 ERROR.TXT
        self._log_path = log_path or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "ERROR.TXT"
        )

    def run(self):
        try:
            content = asyncio.run(self._run_async())
            if not content:
                raise ValueError("模型回應中沒有文字內容")
            self.finished.emit(content, "")
        except Exception as e:
            self._write_error_log(e)
            self.finished.emit("", "{}".format(e))

    def _create_client(self):
        return AsyncOpenAI(
            base_url=self._base_url,
            api_key=self._api_key,
            timeout=REQUEST_TIMEOUT_SECONDS,
            max_retries=1,
        )

    async def _run_async(self):
        self._base_url = validate_base_url(self._base_url)
        instructions, items = self._build_agent_input(self._messages)
        client = self._create_client()
        try:
            agent = Agent(
                name="DesktopPet",
                instructions=instructions or None,
                model=OpenAIChatCompletionsModel(
                    model=self._model, openai_client=client
                ),
                tools=self._tools,
            )
            max_turns = MAX_TOOL_TURNS if self._tools else 1
            if not self._stream:
                result = await Runner.run(agent, items, max_turns=max_turns)
                return str(result.final_output or "").strip()

            # [AI-NOTE][功能區塊] 串流回應：逐一轉發模型文字 delta；final_output 為最終完整回覆（有工具時只取最後一輪）
            result = Runner.run_streamed(agent, items, max_turns=max_turns)
            async for event in result.stream_events():
                if (
                    event.type == "raw_response_event"
                    and isinstance(event.data, ResponseTextDeltaEvent)
                    and event.data.delta
                ):
                    self.delta.emit(event.data.delta)
            return str(result.final_output or "").strip()
        finally:
            await client.close()

    # [AI-NOTE][功能區塊] 請求格式轉換：將內部 OpenAI 風格訊息（含 Base64 圖片／inline_data 檔案）轉為 Agent instructions 與 Responses 輸入項目
    @staticmethod
    def _build_agent_input(messages):
        """回傳 (instructions, input_items)"""
        system_parts = []
        items = []
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content", "")
            if role == "system":
                if content:
                    system_parts.append(str(content))
                continue

            if role == "assistant":
                if isinstance(content, list):
                    content = "".join(
                        part.get("text", "")
                        for part in content
                        if part.get("type") == "text"
                    )
                if content:
                    items.append({"role": "assistant", "content": str(content)})
                continue

            if isinstance(content, str):
                if content:
                    items.append({"role": "user", "content": content})
                continue

            parts = []
            for part in content or []:
                part_type = part.get("type")
                if part_type == "text":
                    parts.append({"type": "input_text", "text": part.get("text", "")})
                elif part_type == "image_url":
                    url = part.get("image_url", {}).get("url", "")
                    if not url:
                        raise ValueError("圖片附件缺少 URL")
                    parts.append(
                        {"type": "input_image", "image_url": url, "detail": "auto"}
                    )
                elif part_type == "inline_data":
                    mime_type = part.get("mime_type", "") or "application/octet-stream"
                    extension = mimetypes.guess_extension(mime_type) or ".bin"
                    parts.append(
                        {
                            "type": "input_file",
                            "file_data": "data:{};base64,{}".format(
                                mime_type, part.get("data", "")
                            ),
                            "filename": part.get("name") or "attachment" + extension,
                        }
                    )
            if parts:
                items.append({"role": "user", "content": parts})

        return "\n".join(system_parts), items

    # [AI-NOTE][功能區塊] 錯誤診斷與個資脫敏記錄：追加請求錯誤詳情至 ERROR.TXT，並遮蔽 API 金鑰與 URL 查詢字串
    def _write_error_log(self, error):
        """追加 AI 請求錯誤診斷，不記錄對話內容或 API 金鑰"""
        parsed_url = urllib.parse.urlsplit(self._base_url)
        safe_netloc = parsed_url.netloc.rsplit("@", 1)[-1]
        endpoint = urllib.parse.urlunsplit(
            (parsed_url.scheme, safe_netloc, parsed_url.path, "", "")
        )

        def redact(text):
            if self._api_key:
                text = text.replace(self._api_key, "[REDACTED]")
            return re.sub(r"(https?://[^\s?]+)\?[^\s]+", r"\1?[REDACTED]", text)

        error_details = redact(
            "".join(traceback.format_exception(type(error), error, error.__traceback__))
        )
        record = [
            "",
            "[{}]".format(
                datetime.datetime.now().astimezone().isoformat(timespec="seconds")
            ),
            "Endpoint: {}".format(endpoint),
            "Model: {}".format(self._model),
            "Timeout: {} seconds".format(REQUEST_TIMEOUT_SECONDS),
            "Error type: {}".format(type(error).__name__),
        ]
        if isinstance(error, APIStatusError):
            record.append("HTTP status: {}".format(error.status_code))
            try:
                response_body = error.response.text[:4096]
            except Exception:
                response_body = ""
            if response_body:
                record.extend(
                    ["HTTP response body (first 4096 chars):", redact(response_body)]
                )
        record.extend(["Traceback:", error_details, "-" * 72])
        try:
            with open(self._log_path, "a", encoding="utf-8") as log_file:
                log_file.write("\n".join(record) + "\n")
        except OSError:
            pass
