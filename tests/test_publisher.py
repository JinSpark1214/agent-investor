import json
from pathlib import Path

import src.agents.publisher as publisher_module
from src.agents.models import AgentState


class _SuccessfulResponse:
    def json(self):
        return {"code": 0}


def test_send_feishu_text_uses_private_report_title(monkeypatch):
    captured: dict = {}

    monkeypatch.setattr(publisher_module, "_get_feishu_token", lambda: "fake-token")

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["json"] = kwargs["json"]
        return _SuccessfulResponse()

    monkeypatch.setattr(publisher_module.requests, "post", fake_post)

    status = publisher_module._send_feishu_text("fake-chat", "测试报告")

    assert status == "ok"
    message = json.loads(captured["json"]["content"])
    assert message["text"] == "📊 个人投资研究汇报\n\n测试报告"


def test_archive_writes_report_markdown(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    state = AgentState(raw_data={}, analysis={}, draft="# 私人投资研究汇报")

    archive_path = Path(publisher_module._archive(state))

    assert (archive_path / "report.md").read_text(encoding="utf-8") == ("# 私人投资研究汇报")
    assert not (archive_path / "draft.md").exists()
