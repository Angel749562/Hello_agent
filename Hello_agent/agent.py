# 主程序
# 实现"思考 → 行动 → 观察"的循环。
# 在 1.3 基础上新增三个能力：
#   1. 记忆用户偏好（每轮注入 + JSON 持久化）
#   2. 门票售罄时自动推荐备选方案（check_ticket 的 Observation 反馈回循环）
#   3. 用户连续拒绝 3 次后反思并调整策略（向 Observation 注入反思指令）

import re
import os

# 从我们自己写的模块导入
from tools import available_tools
from llm_client import OpenAICompatibleClient
from prompts import AGENT_SYSTEM_PROMPT
from memory import load_memory, format_memory_for_prompt

# ==================== 配置区域 ====================
# 请根据你使用的服务商，修改以下配置

# 方式一：直接在这里写死（不推荐，密钥会暴露在代码里）
# API_KEY = "sk-xxxxxxxx"
# BASE_URL = "https://api.openai.com/v1"
# MODEL_ID = "gpt-3.5-turbo"

# 方式二：从环境变量读取（推荐）
API_KEY = os.environ.get("LLM_API_KEY", "")
BASE_URL = os.environ.get("LLM_BASE_URL", "https://ztoken.zlux.top/v1")
MODEL_ID = os.environ.get("LLM_MODEL", "gpt-5.5")

# 检查配置
if not API_KEY:
    print("错误: 请设置环境变量 LLM_API_KEY")
    print("在终端运行: export LLM_API_KEY=你的密钥")
    exit(1)

# ==================== 初始化 ====================

# 创建 LLM 客户端
llm = OpenAICompatibleClient(
    model=MODEL_ID,
    api_key=API_KEY,
    base_url=BASE_URL
)

# 最多循环多少次，防止无限循环。
# 比 1.3 调高一点，因为新增了验票/记忆等步骤，单个任务的工具调用更多。
MAX_STEPS = 8


def run_react_loop(prompt_history):
    """
    针对一次用户请求，执行 思考-行动-观察 循环。
    参数 prompt_history: 本次任务的历史记录列表（首项为用户请求）。

    rejection_count 在这里作为局部状态维护：它记录"用户连续拒绝推荐"的次数，
    一旦达到 3，就向 Observation 注入反思指令，让智能体调整推荐策略。
    """
    rejection_count = 0  # 连续拒绝计数器（功能 3）

    for step in range(MAX_STEPS):
        print(f"--- 第 {step + 1} 轮 ---")

        # ---- 5.1 构建完整 Prompt ----
        # 功能 1（记忆）的关键：每轮都把"已知用户偏好"重建并注入到 Prompt 最前面，
        # 这样无论循环跑到第几轮，已知偏好始终在智能体当前思考的视野里。
        mem = load_memory()
        memory_block = format_memory_for_prompt(mem)
        full_prompt = memory_block + "\n\n" + "\n".join(prompt_history)

        # ---- 5.2 调用 LLM 思考 ----
        llm_output = llm.generate(full_prompt, system_prompt=AGENT_SYSTEM_PROMPT)

        # ---- 5.3 截断保护 ----
        # 有时 LLM 会输出多对 Thought-Action，我们只取第一对
        match = re.search(
            r'(Thought:.*?Action:.*?)(?=\n\s*(?:Thought:|Action:|Observation:)|\Z)',
            llm_output,
            re.DOTALL  # . 可以匹配换行符
        )
        if match:
            truncated = match.group(1).strip()
            if truncated != llm_output.strip():
                llm_output = truncated
                print("  [已截断多余的 Thought-Action 对]")

        print(f"模型输出:\n{llm_output}\n")

        # 把模型输出加入历史
        prompt_history.append(llm_output)

        # ---- 5.4 解析 Action ----
        # 用正则提取 Action: 后面的内容
        action_match = re.search(r"Action: (.*)", llm_output, re.DOTALL)

        if not action_match:
            # 模型没有按格式输出
            observation = "错误: 未能解析到 Action 字段。请确保回复严格遵循 'Thought: ... Action: ...' 格式。"
            print(f"Observation: {observation}\n")
            prompt_history.append(f"Observation: {observation}")
            continue  # 进入下一轮，让模型修正

        action_str = action_match.group(1).strip()
        print(f"  → 解析到 Action: {action_str}")

        # ---- 5.5 判断 Action 类型 ----

        # 类型 A：结束任务
        if action_str.startswith("Finish"):
            # 提取方括号里的内容
            final_match = re.match(r"Finish\[(.*)\]", action_str, re.DOTALL)
            if final_match:
                final_answer = final_match.group(1)
                print(f"\n{'=' * 60}")
                print(f"任务完成！最终答案: {final_answer}")
                print(f"{'=' * 60}")
                return  # 结束本次任务的循环
            else:
                observation = "错误: Finish 格式不对，应该是 Finish[答案]"
                print(f"Observation: {observation}\n")
                prompt_history.append(f"Observation: {observation}")

        # 类型 B：向用户推荐景点，等待接受/拒绝（功能 3 的核心）
        elif action_str.startswith("Recommend"):
            rec_match = re.match(r"Recommend\[(.*)\]", action_str, re.DOTALL)
            if not rec_match:
                observation = "错误: Recommend 格式不对，应该是 Recommend[景点名 | 推荐理由]"
                print(f"Observation: {observation}\n")
                prompt_history.append(f"Observation: {observation}")
                continue

            rec = rec_match.group(1).strip()
            print(f"\n💡 我向你推荐：{rec}")
            reply = input("   接受这个推荐吗？(接受/拒绝) > ").strip()

            if reply.startswith("接受") or reply.lower() in ("y", "yes"):
                observation = "用户接受了推荐。任务可以结束了，请用 Finish 总结这次推荐。"
                rejection_count = 0  # 接受后清零计数
            else:
                reason = input("   能告诉我不满意的原因吗？(可留空) > ").strip()
                rejection_count += 1
                observation = (
                    f"用户拒绝了推荐「{rec}」。原因：{reason or '未说明'}。"
                    f"这是连续第 {rejection_count} 次被拒绝。"
                )
                # 功能 3：连续拒绝达到 3 次，注入反思指令
                if rejection_count >= 3:
                    observation += (
                        "\n[系统反思提示] 用户已连续拒绝 3 个推荐。"
                        "请先在 Thought 中反思这些推荐的共同点（是否类型雷同/超预算/与偏好冲突），"
                        "再换一个明显不同的策略重新寻找并推荐景点。"
                    )
                    rejection_count = 0  # 触发后清零，避免每轮重复触发

            print(f"Observation: {observation}\n")
            prompt_history.append(f"Observation: {observation}")

        # 类型 C：调用工具
        else:
            # 提取工具名：get_weather(
            tool_name_match = re.search(r"(\w+)\(", action_str)
            # 提取参数：city="北京"
            args_match = re.search(r"\((.*)\)", action_str)

            if not tool_name_match or not args_match:
                observation = "错误: 无法解析工具调用格式"
                print(f"Observation: {observation}\n")
                prompt_history.append(f"Observation: {observation}")
                continue

            tool_name = tool_name_match.group(1)
            args_str = args_match.group(1)

            # 解析参数为字典：{"city": "北京"}
            kwargs = dict(re.findall(r'(\w+)="([^"]*)"', args_str))

            print(f"  → 准备调用工具: {tool_name}，参数: {kwargs}")

            # 执行工具
            if tool_name in available_tools:
                observation = available_tools[tool_name](**kwargs)
            else:
                observation = f"错误: 未定义的工具 '{tool_name}'"

            # 打印并记录观察结果
            observation_str = f"Observation: {observation}"
            print(f"{observation_str}\n")
            prompt_history.append(observation_str)

    # 循环正常结束（不是 return），说明达到了最大次数
    print(f"\n{'=' * 60}")
    print("达到最大循环次数，任务未能在规定步骤内完成。")
    print(f"{'=' * 60}")


# ==================== 交互式主程序 ====================

def main():
    print("=" * 60)
    print("你好！我是你的智能旅行助手。")
    print("我会记住你的偏好，按需验票并推荐景点。（输入 退出 结束对话）")
    print("=" * 60)

    # 开场时把已经记住的偏好展示出来，让"记忆"看得见
    mem = load_memory()
    if mem:
        print("\n我还记得你的这些偏好：")
        for k, v in mem.items():
            print(f"  - {k}: {v}")

    while True:
        user_prompt = input("\n请告诉我你的旅行需求 > ").strip()
        if not user_prompt:
            continue
        if user_prompt in ("退出", "quit", "exit"):
            print("再见，期待下次为你服务！")
            break

        # 每次新请求，开一份新的历史记录（偏好通过记忆层跨请求保留）
        prompt_history = [f"用户请求: {user_prompt}"]
        print()
        run_react_loop(prompt_history)


if __name__ == "__main__":
    main()
