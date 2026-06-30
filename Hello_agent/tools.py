#工具层
import requests
import os
from tavily import TavilyClient
from memory import remember


def get_weather(city: str) -> str:
    """
    查询指定城市的实时天气。
    参数 city: 城市名称，比如 "北京"、"Shanghai"
    返回: 描述天气的字符串
    """
    # 构造请求地址，?format=j1 表示要 JSON 格式的数据
    url = f"https://wttr.in/{city}?format=j1"

    try:
        # 发送网络请求，timeout=10 表示最多等10秒
        response = requests.get(url, timeout=10)

        # 如果状态码不是 200，会抛出异常
        response.raise_for_status()

        # 把 JSON 字符串转成 Python 字典
        data = response.json()

        # 提取当前天气信息
        current = data['current_condition'][0]
        weather_desc = current['weatherDesc'][0]['value']  # 天气描述，如 "Sunny"
        temp_c = current['temp_C']  # 温度，如 "26"

        # 返回自然语言结果
        return f"{city}当前天气:{weather_desc}，气温{temp_c}摄氏度"

    except requests.exceptions.RequestException as e:
        # 网络出错（没网、服务器挂了等）
        return f"错误:查询天气时遇到网络问题 - {e}"

    except (KeyError, IndexError) as e:
        # 数据格式不对（可能是城市名错了，API 返回了空数据）
        return f"错误:解析天气数据失败，可能是城市名称无效 - {e}"


def get_attraction(city: str, weather: str) -> str:
    """
    根据城市和天气，搜索推荐的旅游景点。
    参数 city: 城市名称
    参数 weather: 天气状况，如 "Sunny"、"Rain"
    返回: 景点推荐文本
    """
    # 从环境变量读取 API 密钥
    api_key = os.environ.get("TAVILY_API_KEY")

    if not api_key:
        return "错误:未配置TAVILY_API_KEY环境变量。请先在终端运行: export TAVILY_API_KEY=你的密钥"

    # 创建 Tavily 客户端
    tavily = TavilyClient(api_key=api_key)

    # 构造搜索问题
    query = f"'{city}' 在'{weather}'天气下最值得去的旅游景点推荐及理由"

    try:
        # 调用搜索 API
        response = tavily.search(
            query=query,
            search_depth="basic",
            include_answer=True
        )

        # 优先返回 AI 生成的综合回答
        if response.get("answer"):
            return response["answer"]

        # 如果没有综合回答，手动拼接搜索结果
        results = response.get("results", [])
        if not results:
            return "抱歉，没有找到相关的旅游景点推荐。"

        lines = []
        for item in results:
            title = item.get("title", "无标题")
            content = item.get("content", "无内容")
            lines.append(f"- {title}: {content}")

        return "根据搜索，为您找到以下信息:\n" + "\n".join(lines)

    except Exception as e:
        return f"错误:执行Tavily搜索时出现问题 - {e}"


# ==================== 门票库存（演示用 mock 数据）====================
# 真实门票 API 不易获取，这里用一个字典模拟库存。
# 故意把"故宫"设为售罄，用来演示"售罄→自动推荐备选"的逻辑。
# 字典里没有的景点，默认按"门票充足"处理。
TICKET_DATA = {
    "故宫": {"available": False, "price": 60},
    "颐和园": {"available": True, "price": 30},
    "天坛": {"available": True, "price": 15},
    "长城": {"available": True, "price": 40},
}


def check_ticket(attraction: str) -> str:
    """
    查询某个景点今天的门票库存情况。
    参数 attraction: 景点名称，如 "故宫"
    返回: 描述是否有票的字符串。售罄时会提示智能体推荐备选景点。
    """
    info = TICKET_DATA.get(attraction)
    if info is None:
        return f"{attraction} 门票充足，可正常预订。"
    if info["available"]:
        return f"{attraction} 有票，票价 {info['price']} 元。"
    return f"{attraction} 门票今日已售罄，建议推荐其他景点作为备选。"


def save_preference(key: str, value: str) -> str:
    """
    记住用户的一条偏好（写入本地 JSON，跨运行持久化）。
    参数 key: 偏好名称，如 "景点类型"、"预算"
    参数 value: 偏好内容，如 "历史文化"、"300元以内"
    返回: 确认信息，作为 Observation 反馈给智能体
    """
    return remember(key, value)


# 工具注册表：把函数名和函数本身对应起来
available_tools = {
    "get_weather": get_weather,
    "get_attraction": get_attraction,
    "check_ticket": check_ticket,
    "save_preference": save_preference,
}