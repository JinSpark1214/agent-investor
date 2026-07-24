"""Node 4: 发布 — 飞书群消息推送 + 本地存档"""

import json
import logging
import os
from datetime import datetime

import requests

from .models import AgentState

logger = logging.getLogger(__name__)

# 飞书 API 地址常量
FEISHU_TOKEN_URL = (
    "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
)
FEISHU_MSG_URL = (
    "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id"
)


def publish_node(state: AgentState) -> dict:
    """
    Node 4：发布 — 推送到飞书群 + 本地存档。

    输入：state.draft（content 节点产出的小红书文案）
    输出：state.publish_result（发布状态）

    工作流程：
    1. 检查 draft 是否为空
    2. 本地存档（保存 raw_data.json + analysis.json + draft.md）
    3. 如果配置了飞书，推送消息到群
    """
    logger.info("[publish] 开始发布...")

    draft = state.draft or ""
    if not draft:
        logger.warning("[publish] 无文案，跳过发布")
        return {"publish_result": {"feishu": "skipped", "archive": "skipped"}}

    # 先存档（总是执行），再推送飞书（可选）
    result = {"feishu": "skipped", "archive": _archive(state)}

    chat_id = os.getenv("FEISHU_CHAT_ID")  # 从 .env 读 Chat ID
    if chat_id:
        result["feishu"] = _send_feishu(chat_id, draft)
    else:
        logger.info("[publish] FEISHU_CHAT_ID 未配置，仅本地存档")

    logger.info(f"[publish] 完成 | {result}")
    return {"publish_result": result}


# ─── 飞书相关 ───

def _get_feishu_token() -> str:
    """
    获取飞书 tenant_access_token（有效期 2 小时）。

    调用飞书认证接口，用 App ID + App Secret 换一个临时 token，
    后续发消息需要这个 token 放在 Authorization 头里。
    """
    app_id = os.getenv("FEISHU_APP_ID")  # 从 .env 读
    app_secret = os.getenv("FEISHU_APP_SECRET")  # 从 .env 读

    r = requests.post(
        FEISHU_TOKEN_URL,
        json={"app_id": app_id, "app_secret": app_secret},
        timeout=10,
    )
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"飞书 token 获取失败: {data}")
    return data["tenant_access_token"]


def _send_feishu(chat_id: str, text: str) -> str:
    """
    给飞书群发文本消息。

    参数：
        chat_id: 飞书群聊 ID（从飞书开发者后台获取）
        text:    要发送的消息内容

    返回：
        "ok" 或 "err(错误码: 错误信息)" 或 "err(异常信息)"
    """
    try:
        # 1. 先拿 token
        token = _get_feishu_token()

        # 2. 构造消息体：飞书文本消息的 content 必须是 JSON 字符串
        body = {
            "receive_id": chat_id,  # 发给哪个群
            "msg_type": "text",  # 纯文本消息
            "content": json.dumps({"text": f"📊 今日复盘\n\n{text}"}),
        }

        # 3. 发 HTTP POST 请求
        r = requests.post(
            FEISHU_MSG_URL,
            json=body,
            timeout=10,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        data = r.json()
        ok = data.get("code") == 0
        status = "ok" if ok else f"err({data.get('code')}: {data.get('msg')})"
        logger.info(f"[publish] 飞书 → {status}")
        return status
    except Exception as e:
        logger.error(f"[publish] 飞书失败: {e}")
        return f"err({e})"


# ─── 本地存档 ───

def _archive(state: AgentState) -> str:
    """
    本地存档：把本轮的原始数据、分析报告、文案保存到 output/日期/ 目录。

    保存三个文件：
        raw_data.json  — 行情数据
        analysis.json  — DeepSeek 分析报告
        draft.md       — 小红书文案

    返回：
        存档目录路径，如 "output/2026-07-24/"
    """
    # 用今天的日期做目录名
    today = datetime.now().strftime("%Y-%m-%d")
    out_dir = os.path.join("output", today)
    os.makedirs(out_dir, exist_ok=True)  # 自动创建目录

    # 从 state 取数据
    raw = state.raw_data or {}
    analysis = state.analysis or {}
    draft = state.draft or ""

    # 写三个文件
    with open(os.path.join(out_dir, "raw_data.json"), "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=2, default=str)
    with open(os.path.join(out_dir, "analysis.json"), "w", encoding="utf-8") as f:
        json.dump(analysis, f, ensure_ascii=False, indent=2, default=str)
    with open(os.path.join(out_dir, "draft.md"), "w", encoding="utf-8") as f:
        f.write(draft)

    logger.info(f"[publish] 本地存档 → output/{today}/")
    return f"output/{today}/"
