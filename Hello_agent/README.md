# Hello Agent

一个基于 ReAct（Thought → Action → Observation）循环实现的智能旅行助手示例项目。它可以调用大语言模型分析用户需求，查询天气、搜索景点、检查门票库存，并把用户偏好持久化保存到本地。

## 功能特性

- 使用兼容 OpenAI 接口的大语言模型服务驱动智能体决策
- 通过 Thought → Action → Observation 循环逐步完成任务
- 查询指定城市的实时天气
- 根据城市和天气搜索旅游景点推荐
- 推荐景点前检查门票库存
- 景点售罄时自动改推荐备选方案
- 记住用户偏好，并在后续对话中自动参考
- 用户连续拒绝推荐后触发反思，调整推荐策略

## 项目结构

```text
.
├── agent.py            # 主程序，负责交互循环和工具调用调度
├── llm_client.py       # 兼容 OpenAI 接口的大语言模型客户端
├── tools.py            # 工具层：天气查询、景点搜索、验票、偏好保存
├── prompts.py          # 智能体系统提示词
├── memory.py           # 用户偏好记忆的读写逻辑
├── Hello_agent.txt     # 教程/说明材料
└── user_memory.json    # 运行时生成的用户偏好文件
```

## 环境要求

- Python 3.8+
- 可用的大语言模型 API Key
- Tavily API Key（用于景点搜索）

## 安装依赖

```bash
pip install requests tavily-python openai
```

如果你使用虚拟环境，推荐先创建并激活：

```bash
python -m venv .venv
```

Windows PowerShell：

```powershell
.venv\Scripts\Activate.ps1
```

macOS / Linux：

```bash
source .venv/bin/activate
```

## 配置环境变量

程序通过环境变量读取大语言模型和 Tavily 的配置。

### Windows PowerShell

```powershell
$env:LLM_API_KEY="你的大语言模型 API Key"
$env:LLM_BASE_URL="你的兼容 OpenAI 接口地址"
$env:LLM_MODEL="你的模型名称"
$env:TAVILY_API_KEY="你的 Tavily API Key"
```

### macOS / Linux

```bash
export LLM_API_KEY="你的大语言模型 API Key"
export LLM_BASE_URL="你的兼容 OpenAI 接口地址"
export LLM_MODEL="你的模型名称"
export TAVILY_API_KEY="你的 Tavily API Key"
```

其中：

- `LLM_API_KEY`：必填，大语言模型 API Key
- `LLM_BASE_URL`：可选，兼容 OpenAI 接口的服务地址
- `LLM_MODEL`：可选，模型名称
- `TAVILY_API_KEY`：使用景点搜索功能时必填

不要把真实 API Key 直接写入代码或提交到仓库。

## 运行项目

```bash
python agent.py
```

启动后，程序会进入交互模式：

```text
你好！我是你的智能旅行助手。
我会记住你的偏好，按需验票并推荐景点。（输入 退出 结束对话）

请告诉我你的旅行需求 >
```

你可以输入类似：

```text
我想去北京玩一天，喜欢历史文化景点，预算不要太高
```

退出程序：

```text
退出
```

## 工作流程

1. 用户输入旅行需求
2. 程序读取本地用户偏好并注入 Prompt
3. 大语言模型输出一组 `Thought` 和 `Action`
4. 主程序解析 `Action` 并执行对应工具
5. 工具结果作为 `Observation` 反馈给模型
6. 重复循环，直到模型输出 `Finish[...]`

典型流程示例：

```text
用户请求: 请帮我查询北京天气，并推荐一个适合的景点

Thought: 需要先查询北京天气。
Action: get_weather(city="北京")

Observation: 北京当前天气:Sunny，气温26摄氏度

Thought: 天气适合户外游览，接下来搜索景点。
Action: get_attraction(city="北京", weather="Sunny")

Observation: 推荐颐和园、长城等景点...

Thought: 正式推荐前需要先检查门票。
Action: check_ticket(attraction="颐和园")

Observation: 颐和园 有票，票价 30 元。

Thought: 可以向用户推荐颐和园。
Action: Recommend[颐和园 | 天气晴朗，适合游览湖景和古建筑，且门票充足]
```

## 内置工具

| 工具 | 说明 |
| --- | --- |
| `get_weather(city)` | 查询指定城市的实时天气 |
| `get_attraction(city, weather)` | 根据城市和天气搜索景点推荐 |
| `check_ticket(attraction)` | 查询景点门票库存 |
| `save_preference(key, value)` | 保存用户偏好到本地 JSON 文件 |

## 用户记忆

用户偏好会保存到 `user_memory.json`。例如，当用户表达：

```text
我喜欢历史文化类景点，预算 300 元以内
```

智能体会调用 `save_preference` 保存偏好。之后再次启动程序时，`memory.py` 会读取这份记忆，并注入到每轮 Prompt 中，让推荐更贴合用户。

## 门票库存说明

当前门票数据是演示用 mock 数据，定义在 `tools.py` 的 `TICKET_DATA` 中：

```python
TICKET_DATA = {
    "故宫": {"available": False, "price": 60},
    "颐和园": {"available": True, "price": 30},
    "天坛": {"available": True, "price": 15},
    "长城": {"available": True, "price": 40},
}
```

真实项目中可以把这部分替换成实际的门票库存 API。

## 常见问题

### 提示“请设置环境变量 LLM_API_KEY”

说明没有配置大语言模型 API Key。请先设置 `LLM_API_KEY` 后再运行。

### 提示“未配置 TAVILY_API_KEY 环境变量”

说明景点搜索工具缺少 Tavily API Key。请配置 `TAVILY_API_KEY`。

### 模型没有按格式输出怎么办？

主程序会把错误作为 `Observation` 反馈给模型，让模型在下一轮尝试修正输出格式。系统提示词要求模型严格输出：

```text
Thought: ...
Action: ...
```

## 后续改进方向

- 增加真实门票库存 API
- 支持更多城市和多日行程规划
- 增加预算、交通、开放时间等约束
- 将命令行交互升级为 Web 页面
- 增加单元测试和依赖锁定文件
