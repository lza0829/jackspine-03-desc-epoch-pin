# -*- coding: utf-8 -*-
"""绿线：升代后再钉。

加载 ``fixtures/夹具升代后再钉料.json``，验证：
POST 升代把描述符世代列拨高一格、树旁证据灯/戳同事务翻到新代、水位推进；
GET 核证吐世代摘要/证据有无/口态/核对点且全过；世代闸按新代放行钉占位；
描述符本世代列与核证/枚口核摘要同源对拍；飞行中世代数字冻结；
真双线程对撞脚本「一改代一钉只许一笔成功」。

本文件所有用例都断言绿（成功/一致/冻结不变量成立）。红线见 test_撕证旧代.py。
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

import 世代支持 as 支持
from app.db import 连接
from app.modules import 插脊枚举
from app.modules import 描述符世代钉 as 世代

绿料 = 支持.绿料
红料 = 支持.红料  # 仅用于恢复用例对照命名，不加载红线料


def test_夹具升代后再钉料分测加载():
    """夹具 JSON 必须能独立加载且字段齐全（分测加载，不与红线料混用）。"""
    料 = 支持.读料(绿料)
    assert 料["料名"] == "夹具升代后再钉料"
    assert 料["权威源"] == "描述符列"
    assert any(p["口号"] == "口甲" for p in 料["端口"])
    assert any(d["结点号"] == "结-甲-root" and d["世代"] == 1 for d in 料["描述符"])
    assert any(e["口号"] == "口甲" and e["灯世代"] == 1 for e in 料["证据灯"])
    # 文件确实落在共享 fixtures 目录
    assert (支持.夹具目录() / 绿料).exists()


def test_升代后再钉绿线(monkeypatch, tmp_path):
    c, 料 = 支持.起库(monkeypatch, tmp_path, 绿料)
    try:
        # 基线：口甲旧代 1，证据在，核证全过
        基 = 世代.核证世代(c, "口甲")
        基行 = 基["口摘要"][0]
        assert 基行["世代"] == 1
        assert 基行["证据有无"] is True
        assert 基行["核对"] == "过"
        assert 基["全过"] is True

        # 升代：拨高一格 1 -> 2
        out = 世代.升代(c, "口甲", 期望世代=1)
        assert out["旧世代"] == 1 and out["新世代"] == 2
        assert out["权威源"] == "描述符列"
        assert out["证据有无"] is True and out["戳号"]

        # 权威列、灯/戳、水位、流水全部落到新代
        列 = c.execute(
            "SELECT 世代 FROM 描述符本 WHERE 结点号='结-甲-root'"
        ).fetchone()[0]
        assert 列 == 2
        灯 = c.execute(
            "SELECT 灯世代,灯态,戳号 FROM 世代证据 WHERE 口号='口甲'"
        ).fetchone()
        assert 灯["灯世代"] == 2 and 灯["灯态"] == "亮" and 灯["戳号"] == out["戳号"]
        水 = c.execute(
            "SELECT 现行世代,旧水位,态 FROM 世代钉水位 WHERE 口号='口甲'"
        ).fetchone()
        assert 水["现行世代"] == 2 and 水["旧水位"] == 1 and 水["态"] == "稳"
        流水 = c.execute(
            "SELECT 结果,旧世代,新世代 FROM 世代升代流水 WHERE 口号='口甲'"
        ).fetchall()
        assert any(r["结果"] == "成" and r["旧世代"] == 1 and r["新世代"] == 2 for r in 流水)

        # 核证吐四要素：世代摘要、证据有无、口态、核对点
        核 = 世代.核证世代(c, "口甲")
        assert 核["权威源"] == "描述符列"
        assert 核["全过"] is True
        行 = 核["口摘要"][0]
        assert set(["世代摘要", "证据有无", "口态", "核对点"]).issubset(行.keys())
        assert 行["世代摘要"]["列世代"] == 2
        assert 行["世代摘要"]["灯世代"] == 2
        assert 行["证据有无"] is True
        assert 行["口态"] in ("有树", "忙")
        assert all(k["态"] == "过" for k in 行["核对点"])
        assert any(k["点"] == "列灯同源" and k["态"] == "过" for k in 行["核对点"])

        # 升代后再钉：世代闸按新代放行，占位记下钉世代=2
        pin = 世代.世代钉占位(c, "结-甲-root", 接口序=0)
        assert pin["态"] == "钉" and pin["钉世代"] == 2
        占 = c.execute(
            "SELECT 钉世代,态 FROM 接口占位 WHERE 占位号=?", (pin["占位号"],)
        ).fetchone()
        assert 占["钉世代"] == 2 and 占["态"] == "钉"

        # 基础枚口核同票
        基核 = 插脊枚举.枚口核(c, "口甲")
        assert 基核["全过"] is True
    finally:
        c.close()


def test_HTTP升代核证分路径且核证吐四要素(monkeypatch, tmp_path):
    c, _ = 支持.起库(monkeypatch, tmp_path, 绿料)
    c.close()
    with 支持.客户端() as client:
        # 升代与核证是两条独立路径、两种方法，不复用插写入口
        assert "/api/世代/升代" != "/api/世代/核证"
        r = client.post("/api/世代/升代", json={"口号": "口甲", "期望世代": 1})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["新世代"] == 2 and body["旧世代"] == 1

        g = client.get("/api/世代/核证", params={"口号": "口甲"})
        assert g.status_code == 200, g.text
        核 = g.json()
        行 = 核["口摘要"][0]
        assert 核["全过"] is True
        assert 行["世代摘要"]["列世代"] == 2
        assert 行["证据有无"] is True
        assert 行["口态"]
        assert len(行["核对点"]) >= 6

        # 世代闸读口
        gate = client.get("/api/世代/读闸", params={"结点号": "结-甲-root"})
        assert gate.status_code == 200, gate.text
        assert gate.json()["放行"] is True and gate.json()["世代"] == 2

        # 经独立的世代钉路径钉占位
        p = client.post("/api/世代/钉占位", json={"结点号": "结-甲-root", "接口序": 0})
        assert p.status_code == 200, p.text
        assert p.json()["钉世代"] == 2


def test_世代同源对拍(monkeypatch, tmp_path):
    """描述符本世代列 与 世代核证摘要 / 枚口核摘要 必须同源同值。"""
    c, _ = 支持.起库(monkeypatch, tmp_path, 绿料)
    c.close()
    with 支持.客户端() as client:
        r = client.post("/api/世代/升代", json={"口号": "口甲"})
        assert r.status_code == 200, r.text

        描述符行 = [
            x for x in client.get("/api/描述符本").json()
            if x["结点号"] == "结-甲-root"
        ][0]
        列世代 = 描述符行["世代"]

        核证行 = client.get("/api/世代/核证", params={"口号": "口甲"}).json()["口摘要"][0]
        核证列世代 = 核证行["世代摘要"]["列世代"]
        核证顶层世代 = 核证行["世代"]

        枚口 = client.get("/api/枚口核", params={"口号": "口甲"}).json()
        枚口行 = [x for x in 枚口["行"] if x["口号"] == "口甲"][0]
        枚口世代 = 枚口行["世代"]
        assert 枚口行["证据有无"] is True

        # 世代同源对拍：三处必须完全相等，且都是升代后的新代 2
        assert 列世代 == 2
        assert 核证列世代 == 列世代 == 核证顶层世代 == 枚口世代 == 2
        assert 核证行["世代摘要"]["权威源"] == "描述符列"
        assert 枚口["世代核证"]["权威源"] == "描述符列"


def test_飞行世代冻结(monkeypatch, tmp_path):
    """升代在飞期间，对外读到的世代数字冻结在旧水位；占位对撞失败闭。

    独立用例（升代测的第三节，但单独成函数）。
    """
    c, _ = 支持.起库(monkeypatch, tmp_path, 绿料)
    try:
        飞 = 世代.开飞行(c, "口甲")
        assert 飞["旧世代"] == 1 and 飞["目标世代"] == 2
        assert 飞["令牌"]

        所见 = {}

        def 并发读():
            cc = 连接()
            try:
                核 = 世代.核证世代(cc, "口甲")
                r = 核["口摘要"][0]
                所见["列世代"] = r["世代摘要"]["列世代"]
                所见["水位世代"] = r["世代摘要"]["水位世代"]
                所见["飞行中"] = r["飞行中"]
                所见["原始列"] = cc.execute(
                    "SELECT 世代 FROM 描述符本 WHERE 结点号='结-甲-root'"
                ).fetchone()[0]
            finally:
                cc.close()

        t = threading.Thread(target=并发读)
        t.start()
        t.join(timeout=10)
        assert not t.is_alive()
        # 飞行中：权威列/水位/原始列都仍是旧代 1，目标 2 只存在飞行字段
        assert 所见["飞行中"] is True
        assert 所见["列世代"] == 1
        assert 所见["水位世代"] == 1
        assert 所见["原始列"] == 1

        # 另一连接的占位对撞必须被飞行冻结闸拒绝，且不落占位
        c2 = 连接()
        try:
            with pytest.raises(世代.世代异常) as ei:
                世代.世代钉占位(c2, "结-甲-root", 接口序=0)
            assert ei.value.错码 == 世代.码_飞行冻结
            n = c2.execute(
                "SELECT COUNT(*) FROM 接口占位 WHERE 口号='口甲'"
            ).fetchone()[0]
            assert n == 0
        finally:
            c2.close()

        # 完成升代后数字解冻为新代 2
        out = 世代.完成升代(c, "口甲", 飞["令牌"])
        assert out["新世代"] == 2
        核后 = 世代.核证世代(c, "口甲")["口摘要"][0]
        assert 核后["飞行中"] is False
        assert 核后["世代"] == 2 and 核后["证据有无"] is True
    finally:
        c.close()


def test_连拨两格与错误期望水位(monkeypatch, tmp_path):
    c, _ = 支持.起库(monkeypatch, tmp_path, 绿料)
    try:
        assert 世代.升代(c, "口甲")["新世代"] == 2
        assert 世代.升代(c, "口甲")["新世代"] == 3
        assert c.execute(
            "SELECT 世代 FROM 描述符本 WHERE 结点号='结-甲-root'"
        ).fetchone()[0] == 3
        # CAS：期望旧水位写错 => 拒升代且不产生新代
        with pytest.raises(世代.世代异常) as ei:
            世代.升代(c, "口甲", 期望世代=1)
        assert ei.value.错码 == 世代.码_水位不符
        assert c.execute(
            "SELECT 世代 FROM 描述符本 WHERE 结点号='结-甲-root'"
        ).fetchone()[0] == 3
        assert c.execute(
            "SELECT COUNT(*) FROM 世代升代流水 WHERE 结果='成'"
        ).fetchone()[0] == 2
    finally:
        c.close()


def test_撕证后重升代重盖证据再钉绿(monkeypatch, tmp_path):
    """红线的反面收口：证被撕后，正规升代在同一事务重盖新灯，再钉按新代成功。"""
    c, _ = 支持.起库(monkeypatch, tmp_path, 绿料)
    try:
        世代.撕世代灯(c, "口甲")
        with pytest.raises(世代.世代异常) as ei:
            世代.世代钉占位(c, "结-甲-root", 0)
        assert ei.value.错码 == 世代.码_证据缺失

        out = 世代.升代(c, "口甲")  # 升代 UPSERT 重盖灯/戳到 2
        assert out["新世代"] == 2 and out["证据有无"] is True
        核 = 世代.核证世代(c, "口甲")["口摘要"][0]
        assert 核["证据有无"] is True and 核["证据态"] == "亮"
        assert 核["世代"] == 2 and 核["核对"] == "过"

        pin = 世代.世代钉占位(c, "结-甲-root", 0)
        assert pin["钉世代"] == 2 and pin["态"] == "钉"
    finally:
        c.close()


def test_对撞脚本真双线程一改代一钉只许一笔成功():
    """运行交付的真双线程脚本，断言对撞不变量成立（脚本自身退出码 0）。"""
    脚本 = Path(__file__).resolve().parent / "改代钉对撞.py"
    assert 脚本.exists(), "缺少 改代钉对撞.py"
    proc = __import__("subprocess").run(
        [sys.executable, str(脚本)],
        cwd=str(支持.后端根),
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert proc.returncode == 0, f"对撞脚本失败:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
    assert "COLLISION_OK" in proc.stdout
    assert "一笔成功" in proc.stdout


def test_半截改代失败整笔回退旧水位(monkeypatch, tmp_path):
    """注入事务中途故障（列已改、证据盖灯语句炸）：整笔回退到旧水位，无成账，可重试成功。

    这是「半截改代退回旧水位」不变量的故障注入样张：失败发生在 完成升代 的
    单事务 try 内，rollback 必须把权威列/灯戳/水位全部拉回 1，飞行预约由高层
    撤飞行清除，核证恢复全过，随后正规升代 1→2 仍可成功。
    """
    import sqlite3

    c, _ = 支持.起库(monkeypatch, tmp_path, 绿料)
    # 用 SQLite 触发器在「重盖世代证据」那条 INSERT 上注入中途故障
    # （sqlite3.Connection 是不可猴子补丁的 C 类型，触发器最贴近真实落库故障）
    c.execute(
        """
        CREATE TRIGGER 炸盖灯 BEFORE INSERT ON 世代证据
        BEGIN
          SELECT RAISE(ABORT, '注入：证据重盖中途失败（模拟半截改代）');
        END;
        """
    )
    try:
        with pytest.raises(sqlite3.DatabaseError, match="注入"):
            世代.升代(c, "口甲", 期望世代=1)
    finally:
        c.execute("DROP TRIGGER IF EXISTS 炸盖灯")
        c.commit()

    # 1) 权威列整笔回退：仍是旧代 1（没有停在半改的 2）
    列 = c.execute(
        "SELECT 世代 FROM 描述符本 WHERE 结点号='结-甲-root'"
    ).fetchone()[0]
    assert 列 == 1

    # 2) 树旁证据灯/戳随事务回退：仍是旧代 1 的旧戳、仍亮
    灯 = c.execute(
        "SELECT 灯世代,灯态,戳号 FROM 世代证据 WHERE 口号='口甲'"
    ).fetchone()
    assert 灯["灯世代"] == 1
    assert 灯["灯态"] == "亮"
    assert 灯["戳号"] == "戳-甲-旧代1"

    # 3) 水位退回旧水且飞行预约已清除（态稳、令牌空、飞行世代空）
    水 = c.execute(
        "SELECT 现行世代,旧水位,态,飞行令牌,飞行世代 "
        "FROM 世代钉水位 WHERE 口号='口甲'"
    ).fetchone()
    assert tuple(水) == (1, 1, "稳", "", None)

    # 4) 没有任何「成」账；至少留下回滚流水（完成层 + 撤飞行层）
    assert c.execute(
        "SELECT COUNT(*) FROM 世代升代流水 WHERE 口号='口甲' AND 结果='成'"
    ).fetchone()[0] == 0
    回滚数 = c.execute(
        "SELECT COUNT(*) FROM 世代升代流水 WHERE 口号='口甲' AND 结果='回滚'"
    ).fetchone()[0]
    assert 回滚数 >= 1

    # 5) 回退后核证重新全过（列/灯/水位同票于旧代 1）
    核 = 世代.核证世代(c, "口甲")
    assert 核["全过"] is True
    行 = 核["口摘要"][0]
    assert 行["世代"] == 1 and 行["证据有无"] is True and 行["核对"] == "过"

    # 6) 没有卡死飞行：正规重试升代成功拨到 2，并可按新代钉占位
    out = 世代.升代(c, "口甲", 期望世代=1)
    assert out["旧世代"] == 1 and out["新世代"] == 2
    pin = 世代.世代钉占位(c, "结-甲-root", 接口序=0)
    assert pin["钉世代"] == 2
    c.close()
