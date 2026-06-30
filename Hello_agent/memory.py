# 记忆层
# 负责把用户偏好读写到本地 JSON 文件，并格式化成可注入 Prompt 的文本块。
# 这样即使程序重启，智能体依然记得用户喜欢什么。

import json
import os

# 记忆文件路径：和本文件放在同一目录下
MEMORY_FILE = os.path.join(os.path.dirname(__file__), "user_memory.json")


def load_memory() -> dict:
    """
    从 JSON 文件读取用户偏好。
    返回: 偏好字典，比如 {"景点类型": "历史文化", "预算": "300元以内"}
          文件不存在或损坏时返回空字典。
    """
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            # 文件损坏或读不出来时，当作空记忆处理，避免程序崩溃
            return {}
    return {}


def save_memory(mem: dict) -> None:
    """把偏好字典写回 JSON 文件（覆盖写）。"""
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        # ensure_ascii=False 让中文正常显示；indent=2 让文件易读
        json.dump(mem, f, ensure_ascii=False, indent=2)


def remember(key: str, value: str) -> str:
    """
    save_preference 工具的底层实现：更新一条偏好并立刻落盘。
    参数 key: 偏好的名称，如 "景点类型"
    参数 value: 偏好的内容，如 "历史文化"
    返回: 一句确认话，作为 Observation 反馈给智能体
    """
    mem = load_memory()
    mem[key] = value
    save_memory(mem)
    return f"已记住偏好：{key} = {value}"


def format_memory_for_prompt(mem: dict) -> str:
    """
    把偏好字典格式化成一段文本，用于注入到每轮 Prompt 的最前面。
    这是"记忆"功能的关键：让已知偏好始终出现在智能体当前思考的视野里。
    """
    if not mem:
        return "# 已知的用户偏好:\n（暂无，这是一位新用户，请在对话中主动了解并记住其偏好）"
    lines = [f"- {k}: {v}" for k, v in mem.items()]
    return "# 已知的用户偏好:\n" + "\n".join(lines)
