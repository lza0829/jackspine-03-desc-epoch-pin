# -*- coding: utf-8 -*-
"""红线：撕证旧代。

加载 ``fixtures/撕证旧代料.json``，切开验证：
撕掉口甲的世代证据灯/戳后再钉占位，系统必须失败闭——
绝不按旧代 1 放行；核证吐红（证据有无=False、核对点破）；
手改世代字串 => 错码「世代幽灵」整拒；列灯混写双权威 => 当场红；
邻口口乙摘要停在撕证前水位 1，不被口甲抬代、不串口。

本文件所有用例都断言红/拒（pytest.raises 或 全过 is False / 状态码 4xx）。
绿线见 test_升代后再钉.py。
"""
from __future__ import annotations

import pytest

import 世代支持 as 支持
from app.modules import 描述符世代钉 as 世代

红料 = 支持.红料
绿料 = 支持.绿料  # 双权威用例复用一致基线料，再现场混写


def test_撕证旧代料分测加载():
    料 = 支持.读料(红料)
    assert 料["料名"] == "撕证旧代料"
    assert 料["预期"]["错码"] == "世代证缺"
    assert 料["预期"]["撕证后钉放行"] is False
    assert any(p["口号"] == "口甲" for p in 料["端口"])
    assert any(e["口号"] == "口乙" and e["灯世代"] == 1 for e in 料["证据灯"])
    assert (支持.夹具目录() / 红料).exists()


def test_撕证旧代钉整拒红(monkeypatch, tmp_path):
    c, 料 = 支持.起库(monkeypatch, tmp_path, 红料)
    try:
        # 撕证前：口甲旧代 1、证据在、核证过
        前 = 世代.核证世代(c, "口甲")["口摘要"][0]
        assert 前["世代"] == 1 and 前["证据有无"] is True and 前["核对"] == "过"

        # 现场撕掉口甲世代证（灯置撕）
        撕 = 世代.撕世代灯(c, "口甲")
        assert 撕["证据态"] == "撕"

        # 核证必须吐红：证据有无 False、核对破、带 世代证缺 核对点
        核 = 世代.核证世代(c, "口甲")
        assert 核["全过"] is False
        行 = 核["口摘要"][0]
        assert 行["证据有无"] is False
        assert 行["证据态"] == "撕"
        assert 行["核对"] == "破"
        破点 = [k for k in 行["核对点"] if k["态"] == "破"]
        assert any(k["码"] == 世代.码_证据缺失 for k in 破点)

        # 切开验：撕证后再钉占位，必须按 世代证缺 整拒，绝不按旧代放行
        with pytest.raises(世代.世代异常) as ei:
            世代.世代钉占位(c, "结-甲-旧", 接口序=0)
        assert ei.value.错码 == 世代.码_证据缺失
        assert "旧代 1" in ei.value.消息

        # 没有任何占位落库；描述符列仍停在旧代 1（未被偷偷升代）
        n占 = c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 口号='口甲'"
        ).fetchone()[0]
        assert n占 == 0
        列世代 = c.execute(
            "SELECT 世代 FROM 描述符本 WHERE 结点号='结-甲-旧'"
        ).fetchone()[0]
        assert 列世代 == 1
    finally:
        c.close()

    # HTTP 层同样红：复用同一临时库（monkeypatch 仍生效），钉占位 409 + 错码；
    # 核证接口本身 200 吐红判。
    with 支持.客户端() as client:
        r = client.post("/api/世代/钉占位", json={"结点号": "结-甲-旧", "接口序": 0})
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["错码"] == 世代.码_证据缺失

        g = client.get("/api/世代/核证", params={"口号": "口甲"})
        assert g.status_code == 200
        gj = g.json()
        assert gj["全过"] is False
        assert gj["口摘要"][0]["证据有无"] is False


def test_错码世代幽灵手改字串整拒(monkeypatch, tmp_path):
    """手改世代字串（把整数列改成中文串）=> 世代幽灵，接口整拒且不落占位。"""
    c, _ = 支持.起库(monkeypatch, tmp_path, 红料)
    try:
        # 手改世代字串：SQLite 动态类型允许存文本，模拟手改库/伪造样张
        c.execute(
            "UPDATE 描述符本 SET 世代=? WHERE 结点号='结-甲-旧'", ("旧代壹",)
        )
        c.commit()

        核 = 世代.核证世代(c, "口甲")
        assert 核["全过"] is False
        行 = 核["口摘要"][0]
        幽灵点 = [k for k in 行["核对点"] if k["码"] == 世代.码_世代幽灵]
        assert 幽灵点, "核证必须报世代幽灵核对点"

        with pytest.raises(世代.世代异常) as ei:
            世代.世代钉占位(c, "结-甲-旧", 0)
        assert ei.value.错码 == 世代.码_世代幽灵
        n占 = c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 结点号='结-甲-旧'"
        ).fetchone()[0]
        assert n占 == 0
    finally:
        c.close()


def test_手改世代字串HTTP整拒样张(monkeypatch, tmp_path):
    """HTTP 样张：手改世代字串后，世代钉路由 409 + 错码世代幽灵。"""
    c, _ = 支持.起库(monkeypatch, tmp_path, 红料)
    c.execute(
        "UPDATE 描述符本 SET 世代=? WHERE 结点号='结-甲-旧'", ("2代?手写",)
    )
    c.commit()
    c.close()
    with 支持.客户端() as client:
        r = client.post("/api/世代/钉占位", json={"结点号": "结-甲-旧", "接口序": 0})
        assert r.status_code == 409, r.text
        detail = r.json()["detail"]
        assert detail["错码"] == 世代.码_世代幽灵
        g = client.get("/api/世代/读闸", params={"结点号": "结-甲-旧"})
        assert g.status_code == 409
        assert g.json()["detail"]["错码"] == 世代.码_世代幽灵


def test_混写列灯双权威当场红(monkeypatch, tmp_path):
    """列与灯被两条路径混写成不一致的两个世代 => 列灯双权威，当场红。"""
    c, _ = 支持.起库(monkeypatch, tmp_path, 绿料)
    try:
        # 本题权威源整题只留一个
        assert 世代.权威源 == "描述符列"

        # 混写：列被一条 rogue 路径拨到 2，灯/戳被另一条路径独立盖到 3
        c.execute("UPDATE 描述符本 SET 世代=2 WHERE 结点号='结-甲-root'")
        c.execute("UPDATE 世代证据 SET 灯世代=3 WHERE 口号='口甲'")
        c.commit()

        核 = 世代.核证世代(c, "口甲")
        assert 核["全过"] is False
        行 = 核["口摘要"][0]
        双点 = [k for k in 行["核对点"] if k["码"] == 世代.码_双权威]
        assert 双点, "列灯数值打架必须判世代双权威"
        assert 行["世代摘要"]["列世代"] == 2
        assert 行["世代摘要"]["灯世代"] == 3

        # 读闸/钉占位当场红，不允许择一权威放行
        with pytest.raises(世代.世代异常) as ei:
            世代.世代读闸(c, "结-甲-root")
        assert ei.value.错码 == 世代.码_双权威
        with pytest.raises(世代.世代异常) as ei2:
            世代.世代钉占位(c, "结-甲-root", 0)
        assert ei2.value.错码 == 世代.码_双权威
        n占 = c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 口号='口甲'"
        ).fetchone()[0]
        assert n占 == 0
    finally:
        c.close()

    with 支持.客户端() as client:
        r = client.post("/api/世代/钉占位", json={"结点号": "结-甲-root", "接口序": 0})
        # 注意：客户端连的是同一临时库（上面 c 已提交混写），应 409 双权威
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["错码"] == 世代.码_双权威


def test_邻口世代隔离(monkeypatch, tmp_path):
    """邻口摘要不串本口：口甲撕证/闹红时，口乙摘要停在撕证前水位 1 且仍过。"""
    c, 料 = 支持.起库(monkeypatch, tmp_path, 红料)
    try:
        # 撕证前先贴下邻口口乙的水位/戳号（= 撕证前水位）
        乙前 = 世代.核证世代(c, "口乙")["口摘要"][0]
        assert 乙前["口号"] == "口乙"
        assert 乙前["世代"] == 1
        assert 乙前["证据有无"] is True
        assert 乙前["核对"] == "过"
        乙戳前 = 乙前["证据戳号"]
        乙水前 = c.execute(
            "SELECT 现行世代 FROM 世代钉水位 WHERE 口号='口乙'"
        ).fetchone()[0]
        assert 乙水前 == 1

        # 只对本口口甲撕证并尝试旧代钉（被拒）
        世代.撕世代灯(c, "口甲")
        with pytest.raises(世代.世代异常) as ei:
            世代.世代钉占位(c, "结-甲-旧", 0)
        assert ei.value.错码 == 世代.码_证据缺失

        # 邻口世代隔离：口乙摘要原样停在撕证前水位，不被抬到口甲的任何值
        乙后 = 世代.核证世代(c, "口乙")["口摘要"][0]
        assert 乙后["口号"] == "口乙"
        assert 乙后["世代"] == 1, "邻口世代被本口串改"
        assert 乙后["世代摘要"]["列世代"] == 1
        assert 乙后["世代摘要"]["灯世代"] == 1
        assert 乙后["世代摘要"]["水位世代"] == 1
        assert 乙后["证据有无"] is True
        assert 乙后["证据态"] == "亮"
        assert 乙后["证据戳号"] == 乙戳前
        assert 乙后["核对"] == "过"
        乙水后 = c.execute(
            "SELECT 现行世代 FROM 世代钉水位 WHERE 口号='口乙'"
        ).fetchone()[0]
        assert 乙水后 == 乙水前 == 1
        # 口乙没有因口甲对撞而产生任何占位或流水
        assert c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 口号='口乙'"
        ).fetchone()[0] == 0
        assert c.execute(
            "SELECT COUNT(*) FROM 世代升代流水 WHERE 口号='口乙'"
        ).fetchone()[0] == 0

        # 全量核证同屏：口甲红、口乙绿，各行独立
        全 = 世代.核证世代(c)
        by口 = {r["口号"]: r for r in 全["口摘要"]}
        assert by口["口甲"]["核对"] == "破"
        assert by口["口乙"]["核对"] == "过"
        assert 全["全过"] is False  # 因口甲红
    finally:
        c.close()
