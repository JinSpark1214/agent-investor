"""DeepSeek LLM 调用封装"""

import logging
import os

from openai import OpenAI

logger = logging.getLogger(__name__)

_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise RuntimeError("DEEPSEEK_API_KEY 未设置，请先复制 .env.example 为 .env 并填入 Key")
        _client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com/v1")
    return _client


def chat(prompt: str, system: str = "", json_mode: bool = False) -> str:
    """调 DeepSeek，返回文本。json_mode=True 时强制返回 JSON。"""
    client = _get_client()
    kwargs: dict = {
        "model": "deepseek-chat",
        "messages": [],
    }
    if system:
        kwargs["messages"].append({"role": "system", "content": system})
    kwargs["messages"].append({"role": "user", "content": prompt})
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    logger.info(f"[DeepSeek] 调用中... prompt长度={len(prompt)} json_mode={json_mode}")
    response = client.chat.completions.create(**kwargs)
    content = response.choices[0].message.content or ""
    logger.info(f"[DeepSeek] 返回 {len(content)} 字, tokens={response.usage}")
    return content
