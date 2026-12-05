# -*- coding: utf-8 -*-
"""AI 工具註冊處：日後在此加入 openai-agents function tools（例如 Python 錯誤分析）

AIWorker 會在建立 Agent 時掛載 get_tools() 回傳的工具；
列表為空時維持單輪對話（max_turns=1），有工具時允許「呼叫工具 → 讀取結果 → 回答」的多輪迴圈。
"""

# [AI-NOTE][功能區塊] 預留工具範例：分析使用者提供的 Python 程式碼錯誤原因（尚未啟用）
#
# import ast
# from agents import function_tool
#
#
# @function_tool
# def analyze_python_error(code: str, traceback_text: str = "") -> str:
#     """分析使用者提供的 Python 程式碼與錯誤訊息，回傳可能的錯誤原因。
#
#     Args:
#         code: 使用者提供的 Python 原始碼。
#         traceback_text: 使用者貼上的錯誤訊息或 traceback（可留空）。
#     """
#     # 建議做法：
#     # 1. 以 ast.parse(code) 檢查語法錯誤，回報 SyntaxError 的行號、欄位與訊息。
#     # 2. 解析 traceback 最後一層的例外類型、訊息與行號，並擷取對應程式碼行。
#     # 3. 不要以 exec/eval 執行使用者程式碼；若日後需要實際執行，
#     #    必須放在受限子行程並設定逾時與資源限制。
#     ...


def get_tools():
    """回傳要掛載到 Agent 的工具列表；目前為空"""
    return []
