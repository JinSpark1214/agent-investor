"""Node 4: 发布 — 私人研究汇报飞书推送（文字+图片） + 本地存档"""

import json
import logging
import os
from pathlib import Path

import requests

from .models import AgentState

logger = logging.getLogger(__name__)

# 飞书 API 地址常量
FEISHU_TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
FEISHU_MSG_URL = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=chat_id"
FEISHU_IMG_URL = "https://open.feishu.cn/open-apis/im/v1/images"


# ═══════════════════════════════════════════
# 主节点
# ═══════════════════════════════════════════


def publish_node(state: AgentState) -> dict:
    """
    Node 4：发布 — 飞书推送（文字 + 双图） + 本地存档。

    推送顺序：文字 → 对比图 → 估值图
    存档：raw_data.json + analysis.json + report.md + 两张图
    """
    logger.info("[publish] ===== 开始发布 =====")

    draft = state.draft or ""
    if not draft:
        logger.warning("[publish] 无文案，跳过")
        return {
            "publish_result": {
                "feishu": "skipped",
                "feishu_images": "skipped",
                "archive": "skipped",
            }
        }

    # 1. 先存档
    archive_path = _archive(state)
    result: dict = {"archive": archive_path, "feishu": "skipped", "feishu_images": []}

    # 2. 飞书推送
    chat_id = os.getenv("FEISHU_CHAT_ID")
    if not chat_id:
        logger.info("[publish] FEISHU_CHAT_ID 未配置，仅本地存档")
        return {"publish_result": result}

    # 2a. 发文字
    result["feishu"] = _send_feishu_text(chat_id, draft)

    # 2b. 发图：对比图 + 估值图
    analysis = state.analysis or {}
    img_results: list[str] = []

    chart_comparison = analysis.get("chart_comparison", "")
    chart_valuation = analysis.get("chart_valuation", "")

    for label, path in [("对比图", chart_comparison), ("估值图", chart_valuation)]:
        if path and os.path.isfile(path):
            img_key = _upload_feishu_image(chat_id, path)
            if img_key:
                status = _send_feishu_image(chat_id, img_key)
                img_results.append(f"{label}: {status}")
            else:
                img_results.append(f"{label}: 上传失败")
        else:
            img_results.append(f"{label}: 无图片({path})")

    result["feishu_images"] = img_results
    logger.info(f"[publish] 完成 | 文字={result['feishu']} 图片={img_results}")
    return {"publish_result": result}


# ═══════════════════════════════════════════
# 飞书 Token
# ═══════════════════════════════════════════


def _get_feishu_token() -> str:
    """获取飞书 tenant_access_token（有效期 2 小时）"""
    app_id = os.getenv("FEISHU_APP_ID")
    app_secret = os.getenv("FEISHU_APP_SECRET")

    r = requests.post(
        FEISHU_TOKEN_URL,
        json={"app_id": app_id, "app_secret": app_secret},
        timeout=10,
    )
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"飞书 token 获取失败: {data}")
    return data["tenant_access_token"]


# ═══════════════════════════════════════════
# 飞书：发文字
# ═══════════════════════════════════════════


def _send_feishu_text(chat_id: str, text: str) -> str:
    """给飞书群发纯文本消息"""
    try:
        token = _get_feishu_token()
        body = {
            "receive_id": chat_id,
            "msg_type": "text",
            "content": json.dumps({"text": f"📊 个人投资研究汇报\n\n{text}"}),
        }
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
        logger.info(f"[publish] 飞书文字 → {status}")
        return status
    except Exception as e:
        logger.error(f"[publish] 飞书文字失败: {e}")
        return f"err({e})"


# ═══════════════════════════════════════════
# 飞书：上传图片 → 获取 image_key
# ═══════════════════════════════════════════


def _upload_feishu_image(chat_id: str, filepath: str) -> str | None:
    """
    上传图片到飞书，返回 image_key。

    飞书发图片不能直接传文件路径，需要先上传到飞书服务器，
    拿到 image_key 后再用这个 key 发消息。
    """
    try:
        token = _get_feishu_token()
        filename = os.path.basename(filepath)

        with open(filepath, "rb") as f:
            r = requests.post(
                FEISHU_IMG_URL,
                files={"image": (filename, f, "image/png")},
                data={"image_type": "message"},
                headers={"Authorization": f"Bearer {token}"},
                timeout=30,
            )
        data = r.json()
        if data.get("code") != 0:
            logger.error(f"[publish] 图片上传失败: {data}")
            return None

        image_key = data["data"]["image_key"]
        logger.info(f"[publish] 图片上传成功 → {image_key}")
        return image_key

    except Exception as e:
        logger.error(f"[publish] 图片上传异常: {e}")
        return None


# ═══════════════════════════════════════════
# 飞书：发图片
# ═══════════════════════════════════════════


def _send_feishu_image(chat_id: str, image_key: str) -> str:
    """用 image_key 给飞书群发图片消息"""
    try:
        token = _get_feishu_token()
        body = {
            "receive_id": chat_id,
            "msg_type": "image",
            "content": json.dumps({"image_key": image_key}),
        }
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
        logger.info(f"[publish] 飞书图片 → {status}")
        return status
    except Exception as e:
        logger.error(f"[publish] 飞书图片失败: {e}")
        return f"err({e})"


# ═══════════════════════════════════════════
# 本地存档
# ═══════════════════════════════════════════


def _archive(state: AgentState) -> str:
    """
    本地存档：保存所有产出到 output/日期/ 目录。

    保存文件：
        raw_data.json      — 完整行情数据
        analysis.json      — DeepSeek 分析报告（不含图表路径）
        report.md          — 私人投资研究汇报
        chart_comparison.png — A股美股对比图
        chart_valuation.png  — PE/PB 估值图
    """
    from datetime import datetime

    today = datetime.now().strftime("%Y-%m-%d")
    out_dir = Path("output") / today
    out_dir.mkdir(parents=True, exist_ok=True)

    raw = state.raw_data or {}
    analysis = state.analysis or {}
    draft = state.draft or ""

    # JSON 文件
    with open(out_dir / "raw_data.json", "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=2, default=str)
    with open(out_dir / "analysis.json", "w", encoding="utf-8") as f:
        json.dump(analysis, f, ensure_ascii=False, indent=2, default=str)

    # Markdown 文案
    with open(out_dir / "report.md", "w", encoding="utf-8") as f:
        f.write(draft)

    # 复制图表到存档目录（如果在其他位置）
    import shutil

    for key in ["chart_comparison", "chart_valuation"]:
        src = analysis.get(key, "")
        if src and os.path.isfile(src):
            dst = out_dir / os.path.basename(src)
            if os.path.abspath(src) != os.path.abspath(str(dst)):
                shutil.copy2(src, dst)

    logger.info(f"[publish] 本地存档 → {out_dir}")
    return str(out_dir)
