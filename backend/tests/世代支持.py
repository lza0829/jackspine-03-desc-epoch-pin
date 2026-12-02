"""描述符世代钉两题测试共用的最小支持：定位夹具料、每测独立库、测试客户端。

不是 pytest 用例文件（文件名不以 test_ 开头），不会被收集。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

后端根 = Path(__file__).resolve().parents[1]
仓库根 = 后端根.parent

绿料 = "夹具升代后再钉料.json"
红料 = "撕证旧代料.json"


def 夹具目录() -> Path:
    候选 = []
    if os.environ.get("预置目录"):
        候选.append(Path(os.environ["预置目录"]))
    候选.extend(
        [
            仓库根 / "fixtures",
            后端根 / "fixtures",
            Path(__file__).resolve().parent / "fixtures",
        ]
    )
    for p in 候选:
        if (p / 绿料).exists() and (p / 红料).exists():
            return p
    return 仓库根 / "fixtures"


def 读料(名: str) -> dict:
    path = 夹具目录() / 名
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def 起库(monkeypatch, tmp_path: Path, 料名: str | None = None):
    """把 app.db 的库路径重定向到本次测试的临时库，建表并（可选）装载夹具料。

    返回 (连接 c, 料 dict|None)。测试结束 monkeypatch 自动还原。
    """
    import app.db as db

    目录 = tmp_path / "世代库"
    目录.mkdir(parents=True, exist_ok=True)
    库路径 = 目录 / "插脊.db"
    monkeypatch.setattr(db, "数据目录", 目录)
    monkeypatch.setattr(db, "库路径", 库路径)

    from app.db import 连接
    from app.modules import 插脊枚举, 描述符世代钉 as 世代

    c = 连接()
    插脊枚举.初始化(c)
    世代.初始化世代(c)
    c.commit()
    料 = None
    if 料名:
        料 = 读料(料名)
        世代.装载料(c, 料)
    return c, 料


def 客户端():
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)
