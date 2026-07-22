"""Node 4: 发布（飞书 + 企微 Webhook + 本地存档）"""

import json
import logging
import os
from datetime import datetime

import requests

from .models import AgentState

logger = logging.getLogger(__name__)


def publish_node(state: AgentState) -> dict:
    """推送消息到飞书/企微 + 本地存档"""
    logger.info("[publish] 开始发布...")

    draft = state.draft or ""
    if not draft:
        logger.warning("[publish] 无文案，跳过发布")
        return {"publish_result": {"feishu": "skipped", "wecom": "skipped"}}

    result = {"feishu": "skipped", "wecom": "skipped", "archive": "skipped"}

    # 本地存档
    result["archive"] = _archive(state)

    # 飞书
    feishu_url = os.getenv("FEISHU_WEBHOOK_URL")
    if feishu_url:
        result["feishu"] = _send_feishu(feishu_url, draft)

    # 企微
    wecom_url = os.getenv("WECOM_WEBHOOK_URL")
    if wecom_url:
        result["wecom"] = _send_wecom(wecom_url, draft)

    if not feishu_url and not wecom_url:
        logger.info("[publish] Webhook 未配置，仅做本地存档。配置方法见 .env.example")

    logger.info(f"[publish] 发布完成 | {result}")
    return {"publish_result": result}


def _archive(state: AgentState) -> str:
    """本地存档到 output/日期/ 目录"""
    today = datetime.now().strftime("%Y-%m-%d")
    out_dir = os.path.join("output", today)
    os.makedirs(out_dir, exist_ok=True)

    raw = state.raw_data or {}
    analysis = state.analysis or {}
    draft = state.draft or ""

    # 存 raw_data
    with open(os.path.join(out_dir, "raw_data.json"), "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=2, default=str)

    # 存 analysis
    with open(os.path.join(out_dir, "analysis.json"), "w", encoding="utf-8") as f:
        json.dump(analysis, f, ensure_ascii=False, indent=2, default=str)

    # 存 draft
    with open(os.path.join(out_dir, "draft.md"), "w", encoding="utf-8") as f:
        f.write(draft)

    logger.info(f"[publish] 本地存档 → output/{today}/")
    return f"output/{today}/"


def _send_feishu(url: str, text: str) -> str:
    """给飞书群发文本消息"""
    try:
        body = {
            "msg_type": "text",
            "content": {"text": f"📊 今日复盘\n\n{text}"},
        }
        r = requests.post(url, json=body, timeout=10)
        ok = r.status_code == 200 and r.json().get("code") == 0
        status = "ok" if ok else f"err({r.status_code})"
        logger.info(f"[publish] 飞书 → {status}")
        return status
    except Exception as e:
        logger.error(f"[publish] 飞书失败: {e}")
        return f"err({e})"


def _send_wecom(url: str, text: str) -> str:
    """给企业微信群发 markdown 消息"""
    try:
        body = {
            "msgtype": "markdown",
            "markdown": {"content": f"## 📊 今日复盘\n{text}"},
        }
        r = requests.post(url, json=body, timeout=10)
        ok = r.status_code == 200 and r.json().get("errcode") == 0
        status = "ok" if ok else f"err({r.status_code})"
        logger.info(f"[publish] 企微 → {status}")
        return status
    except Exception as e:
        logger.error(f"[publish] 企微失败: {e}")
        return f"err({e})"
