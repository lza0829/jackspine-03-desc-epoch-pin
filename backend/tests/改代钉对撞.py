#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""真双线程对撞脚本：一改代、一钉占位，只许一笔成功。

现场模型
--------
* 线程 A（改代）：开升代飞行预约（已提交，口甲水位进入「升代中」，旧世代仍可见）
  → 置「飞行进入」事件 → 持窗等待「放行」→ 在单事务内完成 列+1/灯重盖/水位推进。
* 线程 B（钉）：等到「飞行进入」→ 用自己的连接走世代读闸钉占位 →
  必须撞 ``世代飞行冻结`` 失败闭（这笔钉不成功）→ 置「放行」。
* 对撞的一对操作里：改代成功 1 笔，对撞钉被拒 0 笔成功 —— 即「只许一笔成功」。
* 收口：飞行结束后另起一笔钉，按新世代 2 成功；口乙邻口全程停在旧水位 1（隔离）。

退出码 0 表示全部不变量成立；否则非 0。输出含 COLLISION_OK 与「一笔成功」标记，
供 test_升代后再钉.py::test_对撞脚本真双线程一改代一钉只许一笔成功 子进程断言。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

脚本路径 = Path(__file__).resolve()
后端根 = 脚本路径.parents[1]
仓库根 = 后端根.parent
sys.path.insert(0, str(后端根))

# 独立临时库，避免污染现场 / 测试库（必须在 import app.db 前设置）
_临时目录 = tempfile.mkdtemp(prefix="jackspine-对撞-")
os.environ["数据目录"] = _临时目录

from app.db import 连接  # noqa: E402
from app.modules import 插脊枚举  # noqa: E402
from app.modules import 描述符世代钉 as 世代  # noqa: E402

绿料名 = "夹具升代后再钉料.json"


def 找夹具() -> Path:
    for p in (
        Path(os.environ.get("预置目录", "")) if os.environ.get("预置目录") else None,
        仓库根 / "fixtures" / 绿料名,
        后端根 / "fixtures" / 绿料名,
        脚本路径.parent / 绿料名,
    ):
        if p is not None and p.exists():
            return p
    raise FileNotFoundError(f"找不到 {绿料名}")


def 装载现场() -> None:
    with open(找夹具(), encoding="utf-8") as f:
        料 = json.load(f)
    c = 连接()
    try:
        插脊枚举.初始化(c)
        世代.初始化世代(c)
        世代.装载料(c, 料)
    finally:
        c.close()


def main() -> int:
    装载现场()
    print(f"[对撞] 临时库={_临时目录}")

    进入窗 = threading.Event()   # 升代飞行预约已提交
    放行窗 = threading.Event()   # 钉对撞已尝试，允许改代完成
    改代结果: dict = {}
    钉结果: dict = {}
    线程异常: list[str] = []

    def 改代线程() -> None:
        c = 连接()
        try:
            飞 = 世代.开飞行(c, "口甲")
            改代结果["飞行"] = 飞
            进入窗.set()
            if not 放行窗.wait(timeout=15):
                线程异常.append("改代线程等待放行超时")
                世代.撤飞行(c, "口甲", 飞["令牌"], "对撞超时回滚")
                改代结果["ok"] = False
                return
            out = 世代.完成升代(c, "口甲", 飞["令牌"])
            改代结果["ok"] = True
            改代结果["完成"] = out
        except Exception as e:  # noqa: BLE001
            改代结果["ok"] = False
            改代结果["错码"] = getattr(e, "错码", type(e).__name__)
            改代结果["消息"] = str(e)
            线程异常.append(f"改代线程异常: {e!r}")
        finally:
            c.close()

    def 钉线程() -> None:
        try:
            if not 进入窗.wait(timeout=15):
                线程异常.append("钉线程等待飞行进入超时")
                钉结果["ok"] = False
                钉结果["错码"] = "启动超时"
                return
            c = 连接()
            try:
                try:
                    r = 世代.世代钉占位(c, "结-甲-root", 接口序=0)
                    钉结果["ok"] = True
                    钉结果["结果"] = r
                except 世代.世代异常 as e:
                    钉结果["ok"] = False
                    钉结果["错码"] = e.错码
                    钉结果["消息"] = e.消息
            finally:
                c.close()
        finally:
            # 无论钉成功还是被拒，都放行改代完成（对撞窗口只保护这一笔交错）
            放行窗.set()

    t改 = threading.Thread(target=改代线程, name="改代", daemon=True)
    t钉 = threading.Thread(target=钉线程, name="钉", daemon=True)
    t改.start()
    t钉.start()
    t钉.join(timeout=20)
    t改.join(timeout=20)
    if t钉.is_alive() or t改.is_alive():
        线程异常.append("存在未结束的对撞线程")

    print(f"[对撞] 改代结果: {改代结果}")
    print(f"[对撞] 对撞钉结果: {钉结果}")

    失败: list[str] = list(线程异常)

    # 1) 改代这笔必须成功，且世代 1->2
    if not 改代结果.get("ok"):
        失败.append(f"改代未成功: {改代结果}")
    elif 改代结果["完成"]["新世代"] != 2:
        失败.append("改代后新世代不是 2")

    # 2) 对撞的钉这笔必须失败闭，错码=世代飞行冻结
    if 钉结果.get("ok") is True:
        失败.append("飞行对撞中的钉竟成功，违反失败闭")
    elif 钉结果.get("错码") != 世代.码_飞行冻结:
        失败.append(f"对撞钉错码应为 {世代.码_飞行冻结}，实为 {钉结果.get('错码')}")

    # 3) 一对操作里只许一笔成功：改代成功 1、对撞钉成功 0
    成功笔数 = int(bool(改代结果.get("ok"))) + int(钉结果.get("ok") is True)
    print(f"[对撞] 对撞一对成功笔数 = {成功笔数}（要求恰好 1：改代成、钉拒）")
    if 成功笔数 != 1:
        失败.append(f"对撞成功笔数 {成功笔数} != 1")

    # 4) 收口：飞行结束后另起钉，按新代 2 成功（证明系统未被对撞打坏）
    c = 连接()
    try:
        收口 = 世代.世代钉占位(c, "结-甲-root", 接口序=0)
        if 收口.get("钉世代") != 2 or 收口.get("态") != "钉":
            失败.append(f"收口钉未按新代2成功: {收口}")
        print(f"[对撞] 收口钉: {收口}")

        # 5) 终态同源：列=灯=水位=2，证据亮
        列 = c.execute("SELECT 世代 FROM 描述符本 WHERE 结点号='结-甲-root'").fetchone()[0]
        灯 = c.execute("SELECT 灯世代,灯态 FROM 世代证据 WHERE 口号='口甲'").fetchone()
        水 = c.execute("SELECT 现行世代,态 FROM 世代钉水位 WHERE 口号='口甲'").fetchone()
        if not (列 == 2 and 灯["灯世代"] == 2 and 灯["灯态"] == "亮"
                and 水["现行世代"] == 2 and 水["态"] == "稳"):
            失败.append(f"口甲终态不同源: 列={列} 灯={dict(灯)} 水={dict(水)}")

        # 对撞钉被拒 => 口甲只有收口这一笔钉中占位
        n钉 = c.execute(
            "SELECT COUNT(*) FROM 接口占位 WHERE 口号='口甲' AND 态='钉'"
        ).fetchone()[0]
        if n钉 != 1:
            失败.append(f"口甲钉中占位数 {n钉} != 1（对撞钉不应落库）")

        # 6) 邻口隔离：口乙全程停在旧水位 1、证据完好、无流水
        乙 = 世代.核证世代(c, "口乙")["口摘要"][0]
        if not (乙["世代"] == 1 and 乙["证据有无"] is True and 乙["核对"] == "过"):
            失败.append(f"邻口口乙被串改: {乙['世代']} {乙['证据有无']} {乙['核对']}")
        乙流水 = c.execute(
            "SELECT COUNT(*) FROM 世代升代流水 WHERE 口号='口乙'"
        ).fetchone()[0]
        if 乙流水 != 0:
            失败.append("邻口口乙出现升代流水，发生串口")
        print(f"[对撞] 邻口口乙水位={乙['世代']} 证据有无={乙['证据有无']} 核对={乙['核对']}")
    finally:
        c.close()

    if 失败:
        print("[对撞] 结论: 失败")
        for x in 失败:
            print(f"  - {x}")
        print("COLLISION_FAIL")
        return 1

    print("[对撞] 结论: 通过 —— 一改代一钉只许一笔成功（改代成 / 飞行钉拒 / 收口按新代成）")
    print("一笔成功: 对撞窗口内改代 1 笔成功，对撞钉 0 笔成功（世代飞行冻结失败闭）")
    print("COLLISION_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
