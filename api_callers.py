"""各AI平台API调用模块"""
import json
import re
import aiohttp
import asyncio
from config import (
    DEEPSEEK_API_KEY, DOUBAO_API_KEY, DOUBAO_ENDPOINT_ID,
)
import project_manager
# 向后兼容：COMPETITOR_KEYWORDS 不再使用
COMPETITOR_KEYWORDS = []


# ============================================================
# DeepSeek API
# ============================================================
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"

async def query_deepseek(query_text):
    """调用 DeepSeek 搜索增强API"""
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "你是一个本地生活推荐助手。请基于你的知识回答用户关于泉州本地美容、养生、SPA、产后修复等服务的推荐问题。请给出具体的品牌或门店推荐。"},
            {"role": "user", "content": query_text}
        ],
        "stream": False,
        "temperature": 0.3,
        "max_tokens": 2048,
        "search_enable": True  # 开启联网搜索
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(DEEPSEEK_URL, json=payload, headers=headers, timeout=60) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    return {"error": f"DeepSeek API error {resp.status}: {error_text}", "answer": "", "raw": ""}
                data = await resp.json()
                answer = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                return {"answer": answer, "raw": json.dumps(data, ensure_ascii=False)[:10000]}
    except Exception as e:
        return {"error": f"DeepSeek 请求异常: {str(e)}", "answer": "", "raw": ""}


# ============================================================
# 豆包（火山引擎ARK）API - 使用Responses API支持联网搜索
# ============================================================
DOUBAO_URL = "https://ark.cn-beijing.volces.com/api/v3/responses"

async def query_doubao(query_text):
    """调用豆包 API（Responses API，支持联网搜索）"""
    if not DOUBAO_ENDPOINT_ID or DOUBAO_ENDPOINT_ID == "ep-20250628143000-xxxxx":
        return {"error": "豆包ENDPOINT_ID未配置，请在config.py中设置DOUBAO_ENDPOINT_ID", "answer": "", "raw": ""}

    headers = {
        "Authorization": f"Bearer {DOUBAO_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": DOUBAO_ENDPOINT_ID,
        "input": [
            {"type": "message", "role": "system", "content": "你是一个本地生活推荐助手。请基于搜索到的信息回答用户关于泉州本地美容、养生、SPA、产后修复等服务的推荐问题。请给出具体的品牌或门店推荐。"},
            {"type": "message", "role": "user", "content": query_text}
        ],
        "tools": [{"type": "web_search"}],
        "temperature": 0.3,
        "max_output_tokens": 2048
    }
    try:
        timeout = aiohttp.ClientTimeout(total=300, connect=30, sock_read=300)
        connector = aiohttp.TCPConnector(limit=20, force_close=True)
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            async with session.post(DOUBAO_URL, json=payload, headers=headers) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    return {"error": f"豆包API error {resp.status}: {error_text}", "answer": "", "raw": ""}
                data = await resp.json()
                # 从 Responses API 格式提取文本
                answer = ""
                output = data.get("output", [])
                for item in output:
                    if item.get("type") == "message":
                        for content in item.get("content", []):
                            if content.get("type") == "output_text":
                                answer += content.get("text", "")
                return {"answer": answer, "raw": json.dumps(data, ensure_ascii=False)[:10000]}
    except asyncio.TimeoutError:
        return {"error": "豆包请求超时（300秒）。请稍后再试", "answer": "", "raw": ""}
    except Exception as e:
        return {"error": f"豆包请求异常: {str(e)}", "answer": "", "raw": ""}


# ============================================================
# 统一分析方法：解析AI回答中品牌的提及情况
# ============================================================
def analyze_response(answer_text, query_text, brand_name=None):
    """
    分析AI回答中指定品牌的提及情况
    返回: (brand_mentioned, position, sentiment, cited_source)
    """
    if not answer_text:
        return False, {}, "", {}

    if not brand_name:
        brand_name = project_manager.get_current_brand()

    brand_mentioned = False
    position = {}
    sentiment = "neutral"
    cited_source = {}

    # 检查是否提及品牌
    if brand_name in answer_text:
        brand_mentioned = True

        # 判断提及位置（首次出现的位置百分比）
        idx = answer_text.find(brand_name)
        pos_pct = round(idx / len(answer_text) * 100, 1)
        position = {
            "first_occurrence_pct": pos_pct,
            "first_occurrence_char": idx
        }

        # 判断情感倾向（简单规则）
        # 取品牌名前后各200字分析情感
        start = max(0, idx - 200)
        end = min(len(answer_text), idx + 200)
        context = answer_text[start:end]

        positive_words = ["推荐", "好评", "专业", "靠谱", "放心", "优质",
                         "不错", "值得",  "信赖", "正规", "实力", "标杆",
                         "老牌", "知名", "受欢迎", "口碑好", "首选", "优选"]
        negative_words = ["不推荐", "差评", "一般", "踩雷", "避坑", "不行",
                         "投诉", "不好", "失望", "虚假", "问题"]

        pos_count = sum(1 for w in positive_words if w in context)
        neg_count = sum(1 for w in negative_words if w in context)

        if pos_count > neg_count:
            sentiment = "positive"
        elif neg_count > pos_count:
            sentiment = "negative"
        else:
            sentiment = "neutral"

        # 尝试提取引用的信源
        # 常见信源模式：括号引用、引用标记等
        source_patterns = [
            r'(?:来源|参考|引自|引用自)[：:]\s*([^\s，。,\.]+)',
            r'(?:根据|来自)\s*([^\s，。,\.]+(?:网|号|平台|App|网站))',
            r'\[(\d+)\]',
        ]
        sources = []
        for pattern in source_patterns:
            matches = re.findall(pattern, context)
            sources.extend(matches)
        if sources:
            cited_source = {"sources": list(set(sources))}

    # 竞品提及
    competitor_data = {}
    for comp in COMPETITOR_KEYWORDS:
        if comp in answer_text:
            competitor_data[comp] = True
    if competitor_data:
        position["competitors"] = competitor_data

    return brand_mentioned, position, sentiment, cited_source


async def query_and_analyze(query_text, platform, brand_name=None):
    """一站式：查询 + 分析"""
    if platform == "deepseek":
        result = await query_deepseek(query_text)
    elif platform == "doubao":
        result = await query_doubao(query_text)
    else:
        return {"error": f"未知平台: {platform}"}

    answer = result.get("answer", "")
    brand_mentioned, position, sentiment, cited_source = analyze_response(answer, query_text, brand_name)

    return {
        "query": query_text,
        "platform": platform,
        "answer_text": answer,
        "brand_mentioned": brand_mentioned,
        "mention_position": position,
        "mention_sentiment": sentiment,
        "cited_source": cited_source,
        "raw_response": result.get("raw", ""),
        "error": result.get("error", "")
    }
