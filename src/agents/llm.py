"""DeepSeek LLM 调用封装 — 整个项目只有一个地方调AI，就是这里"""

import logging
import os

from openai import OpenAI

logger = logging.getLogger(__name__)

# 全局单例客户端：只初始化一次，后续复用（省连接开销）
_client = None


def _get_client() -> OpenAI:
    """获取 DeepSeek 客户端实例（懒加载单例）"""
    global _client
    if _client is None:
        # 从 .env 文件读取 API Key（main.py 启动时会 load_dotenv）
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise RuntimeError(
                "DEEPSEEK_API_KEY 未设置，请先复制 .env.example 为 .env 并填入 Key"
            )
        # DeepSeek 兼容 OpenAI SDK，只需切换 base_url
        _client = OpenAI(
            api_key=api_key,
            base_url="https://api.deepseek.com/v1",
        )
    return _client


def chat(prompt: str, system: str = "", json_mode: bool = False) -> str:
    """
    调 DeepSeek 大模型，返回文本内容。

    参数：
        prompt:  用户消息（要问什么问题/要分析什么数据）
        system:  系统提示词（设定角色，如"你是A股分析师"）
        json_mode: True 时强制 DeepSeek 只输出 JSON（analyze 节点用）

    返回：
        DeepSeek 的回复文本
    """
    client = _get_client()

    # 组装消息列表：system 在 user 前面
    kwargs: dict = {
        "model": os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro"),
        "messages": [],
    }

    if system:
        # system 消息告诉 AI "你是谁、怎么回答问题"
        kwargs["messages"].append({"role": "system", "content": system})

    # user 消息是实际要分析/处理的数据
    kwargs["messages"].append({"role": "user", "content": prompt})

    if json_mode:
        # 告诉 DeepSeek 必须返回 JSON 格式（analyze 节点用）
        kwargs["response_format"] = {"type": "json_object"}

    logger.info(
        f"[DeepSeek] 调用中... prompt长度={len(prompt)} json_mode={json_mode}"
    )
    response = client.chat.completions.create(**kwargs)
    content = response.choices[0].message.content or ""
    logger.info(f"[DeepSeek] 返回 {len(content)} 字, tokens={response.usage}")
    return content
