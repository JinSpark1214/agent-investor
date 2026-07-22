"""Node 4: 发布（飞书消息 + 本地存档）"""

import json
import logging
import os
from datetime import datetime

import requests

from .models import AgentState

logger = logging.getLogger(__name__)

FEISHU_TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
FEISHU_MSG_URL = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id"


def publish_node(state: AgentState) -> dict:
    """推送消息到飞书 + 本地存档"""
    logger.info("[publish] 开始发布...")

    draft = state.draft or ""
    if not draft:
        logger.warning("[publish] 无文案，跳过发布")
        return {"publish_result": {"feishu": "skipped", "archive": "skipped"}}

    result = {"feishu": "skipped", "archive": _archive(state)}

    chat_id = os.getenv("FEISHU_CHAT_ID")
    if chat_id:
        result["feishu"] = _send_feishu(chat_id, draft)
    else:
        logger.info("[publish] FEISHU_CHAT_ID 未配置，仅本地存档")

    logger.info(f"[publish] 完成 | {result}")
    return {"publish_result": result}


def _get_feishu_token() -> str:
    """获取飞书 tenant access token"""
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")
    r = requests.post(FEISHU_TOKEN_URL, json={
        "app_id": app_id, "app_secret": app_secret
    }, timeout=10)
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"飞书 token 获取失败: {data}")
    return data["tenant_access_token"]


def _send_feishu(chat_id: str, text: str) -> str:
    """给飞书群发文本消息"""
    try:
        token = _get_feishu_token()
        body = {
            "receive_id": chat_id,
            "msg_type": "text",
            "content": json.dumps({"text": f"📊 今日复盘\n\n{text}"}),
        }
        r = requests.post(FEISHU_MSG_URL, json=body, timeout=10, headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        })
        data = r.json()
        ok = data.get("code") == 0
        status = "ok" if ok else f"err({data.get('code')}: {data.get('msg')})"
        logger.info(f"[publish] 飞书 → {status}")
        return status
    except Exception as e:
        logger.error(f"[publish] 飞书失败: {e}")
        return f"err({e})"


def _archive(state: AgentState) -> str:
    """本地存档到 output/日期/ 目录"""
    today = datetime.now().strftime("%Y-%m-%d")
    out_dir = os.path.join("output", today)
    os.makedirs(out_dir, exist_ok=True)

    raw = state.raw_data or {}
    analysis = state.analysis or {}
    draft = state.draft or ""

    with open(os.path.join(out_dir, "raw_data.json"), "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=2, default=str)
    with open(os.path.join(out_dir, "analysis.json"), "w", encoding="utf-8") as f:
        json.dump(analysis, f, ensure_ascii=False, indent=2, default=str)
    with open(os.path.join(out_dir, "draft.md"), "w", encoding="utf-8") as f:
        f.write(draft)

    logger.info(f"[publish] 本地存档 → output/{today}/")
    return f"output/{today}/"
