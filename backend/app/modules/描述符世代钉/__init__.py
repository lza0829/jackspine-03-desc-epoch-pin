"""描述符世代钉：描述符世代拨高一格后的升代写、占位读闸与核证。

权威源（整题只留一个）
--------------------
世代数字的唯一权威源头是 **描述符本上的「世代」列**（占位读闸跟列）。
枚举树旁注的「世代证据灯/戳」(世代证据表) 只是升代事务内同步盖下的
传播证据投影，不是第二个权威源：

* 升代在同一事务内把 描述符本.世代 +1、重盖树旁灯/戳、推进水位、落流水；
* 占位读闸先读列拿到世代数字，再要求灯/戳在场且与列同值，否则失败闭；
* 列与灯都在但数值打架（混写）=> ``世代双权威``，当场红；
* 灯/戳被撕掉 => ``世代证缺``，绝不按旧代放行占位；
* 世代列被手改成非整数串 => ``世代幽灵``，整口/整接口拒；
* 升代飞行中 => 世代数字冻结在旧水位，占位对撞一律 ``世代飞行冻结``。

本模块不改动 ``插脊枚举`` 的主链逻辑，只复用其建表/时间/编号助手。
"""
from __future__ import annotations

import threading
from datetime import datetime, timezone

from app.modules import 插脊枚举

#: 本题唯一权威源标识。列与灯并行双权威即错，故这里只允许一个值。
权威源 = "描述符列"

#: 错码（可被 pytest / HTTP detail 断言）
码_口不存在 = "口不存在"
码_结点不存在 = "结点不存在"
码_世代幽灵 = "世代幽灵"        # 世代列被手改成非整数串 / 幽灵世代
码_证据缺失 = "世代证缺"        # 树旁世代灯/戳被撕或缺失
码_双权威 = "世代双权威"        # 列与灯并行混写、数值打架
码_飞行冻结 = "世代飞行冻结"    # 升代在途，数字冻结、对撞失败闭
码_水位不符 = "世代水位不符"    # CAS 期望水位与现行水位不一致
码_接口已钉 = "接口序已钉"
码_口冻结 = "宿主口已冻结"
码_飞行失配 = "升代飞行失配"

#: 进程内串行闸：保证同进程内升代/世代钉占位的临界区不交错出半态。
#: 跨线程的可见性与持久化由已提交的「飞行预约」行 + SQLite 事务兜底。
_世代进程锁 = threading.RLock()


class 世代异常(Exception):
    """世代钉领域异常，携带可断言错码与 HTTP 状态。"""

    def __init__(self, 消息: str, 错码: str = "世代闸拒", 状态: int = 409):
        super().__init__(f"[{错码}] {消息}")
        self.消息 = 消息
        self.错码 = 错码
        self.状态 = 状态


def 现在() -> str:
    return 插脊枚举.现在()


def 新号(前缀: str) -> str:
    return 插脊枚举.新号(前缀)


# ---------------------------------------------------------------------------
# 建表 / 初始化
# ---------------------------------------------------------------------------

def 初始化世代(c) -> None:
    """建世代钉自有表，并给接口占位补「钉世代」记录列。"""
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 世代证据 (
  口号 TEXT PRIMARY KEY,
  结点号 TEXT NOT NULL,
  灯世代 INTEGER NOT NULL DEFAULT 1,
  灯态 TEXT NOT NULL DEFAULT '亮',
  戳号 TEXT NOT NULL DEFAULT '',
  盖时 TEXT NOT NULL,
  撕时 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS 世代钉水位 (
  口号 TEXT PRIMARY KEY,
  权威源 TEXT NOT NULL DEFAULT '描述符列',
  现行世代 INTEGER NOT NULL DEFAULT 1,
  旧水位 INTEGER NOT NULL DEFAULT 1,
  态 TEXT NOT NULL DEFAULT '稳',
  飞行令牌 TEXT NOT NULL DEFAULT '',
  飞行世代 INTEGER,
  飞行起时 TEXT NOT NULL DEFAULT '',
  更新时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 世代升代流水 (
  升号 TEXT PRIMARY KEY,
  口号 TEXT NOT NULL,
  旧世代 INTEGER NOT NULL,
  新世代 INTEGER NOT NULL,
  令牌 TEXT NOT NULL DEFAULT '',
  结果 TEXT NOT NULL,
  错码 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
"""
    )
    列 = {r["name"] for r in c.execute("PRAGMA table_info(接口占位)").fetchall()}
    if "钉世代" not in 列:
        # 占位所跟的权威世代；老行默认 0（未经世代闸的旧路径占位）。
        c.execute(
            "ALTER TABLE 接口占位 ADD COLUMN 钉世代 INTEGER NOT NULL DEFAULT 0"
        )
    c.commit()


# ---------------------------------------------------------------------------
# 行读取助手
# ---------------------------------------------------------------------------

def _口行(c, 口号: str):
    row = c.execute("SELECT * FROM 宿主口册 WHERE 口号=?", (口号,)).fetchone()
    if not row:
        raise 世代异常(f"宿主口不存在：{口号}", 码_口不存在, 状态=404)
    return row


def _根结点(c, 口号: str):
    """取该口枚举树的根结点（优先有描述符的根）。"""
    row = c.execute(
        """
        SELECT t.* FROM 枚举树 t
        JOIN 描述符本 d ON d.结点号 = t.结点号
        WHERE t.口号=? AND t.父结点=''
        ORDER BY t.入树时 DESC LIMIT 1
        """,
        (口号,),
    ).fetchone()
    if not row:
        row = c.execute(
            "SELECT * FROM 枚举树 WHERE 口号=? AND 父结点='' ORDER BY 入树时 DESC LIMIT 1",
            (口号,),
        ).fetchone()
    return row


def _水位行(c, 口号: str):
    return c.execute(
        "SELECT * FROM 世代钉水位 WHERE 口号=?", (口号,)
    ).fetchone()


def _证据行(c, 口号: str):
    return c.execute(
        "SELECT * FROM 世代证据 WHERE 口号=?", (口号,)
    ).fetchone()


def _整数世代(值, 语境: str):
    """严格世代整数校验：bool 与字符串一律视为世代幽灵。"""
    if isinstance(值, bool) or not isinstance(值, int):
        raise 世代异常(
            f"{语境}的世代不是整数（手改字串/幽灵值）：{值!r}",
            码_世代幽灵,
        )
    return 值


def _确保水位(c, 口号: str):
    """水位行缺失时，以描述符列当前世代 bootstrap 一条稳定水位。"""
    wm = _水位行(c, 口号)
    if wm is not None:
        return wm
    root = _根结点(c, 口号)
    世代 = 1
    if root is not None:
        d = c.execute(
            "SELECT 世代 FROM 描述符本 WHERE 结点号=?", (root["结点号"],)
        ).fetchone()
        if d is not None:
            世代 = d["世代"] if isinstance(d["世代"], int) else 1
    ts = 现在()
    c.execute(
        """
        INSERT INTO 世代钉水位
          (口号,权威源,现行世代,旧水位,态,飞行令牌,飞行世代,飞行起时,更新时)
        VALUES (?,?,?,?, '稳','',NULL,'',?)
        """,
        (口号, 权威源, 世代, 世代, ts),
    )
    c.commit()
    return _水位行(c, 口号)


# ---------------------------------------------------------------------------
# 升代：飞行预约 + 原子完成 + 失败回滚
# ---------------------------------------------------------------------------

def 开飞行(c, 口号: str) -> dict:
    """登记一次升代飞行：旧水位保持可见（数字冻结），目标=旧+1 仅入飞行字段。

    预约行立即提交，使别的线程/连接能看到「升代中」并在占位闸处失败闭。
    """
    初始化世代(c)
    _口行(c, 口号)
    with _世代进程锁:
        wm = _确保水位(c, 口号)
        if wm["态"] == "升代中":
            raise 世代异常(
                f"口{口号}已有升代在飞，世代数字冻结于旧水位 {wm['现行世代']}",
                码_飞行冻结,
            )
        root = _根结点(c, 口号)
        if root is None:
            raise 世代异常(f"口{口号}无枚举树根，无法升代", 码_结点不存在)
        d = c.execute(
            "SELECT 世代 FROM 描述符本 WHERE 结点号=?", (root["结点号"],)
        ).fetchone()
        if d is None:
            raise 世代异常(f"口{口号}根结点缺描述符行", 码_世代幽灵)
        旧 = _整数世代(d["世代"], f"口{口号}描述符列")
        if wm["现行世代"] != 旧:
            raise 世代异常(
                f"水位 {wm['现行世代']} 与描述符列 {旧} 不一致，拒绝升代",
                码_双权威,
            )
        令牌 = 新号("飞")
        ts = 现在()
        c.execute(
            """
            UPDATE 世代钉水位
               SET 态='升代中', 飞行令牌=?, 飞行世代=?, 飞行起时=?,
                   旧水位=?, 更新时=?
             WHERE 口号=?
            """,
            (令牌, 旧 + 1, ts, 旧, ts, 口号),
        )
        c.commit()
        return {
            "口号": 口号,
            "令牌": 令牌,
            "旧世代": 旧,
            "目标世代": 旧 + 1,
            "飞行起时": ts,
        }


def 完成升代(c, 口号: str, 令牌: str) -> dict:
    """在单个事务内完成升代：列+1、灯/戳重盖、水位推进、流水落账。"""
    初始化世代(c)
    with _世代进程锁:
        wm = _水位行(c, 口号)
        if wm is None or wm["态"] != "升代中" or wm["飞行令牌"] != 令牌:
            raise 世代异常(
                "升代飞行令牌不符或飞行已结束", 码_飞行失配
            )
        root = _根结点(c, 口号)
        if root is None:
            c.rollback()
            raise 世代异常(f"口{口号}无枚举树根", 码_结点不存在)
        d = c.execute(
            "SELECT 世代 FROM 描述符本 WHERE 结点号=?", (root["结点号"],)
        ).fetchone()
        if d is None:
            c.rollback()
            raise 世代异常("根结点缺描述符行", 码_世代幽灵)
        旧 = _整数世代(d["世代"], f"口{口号}描述符列")
        if 旧 != wm["现行世代"] or 旧 != wm["旧水位"]:
            c.rollback()
            raise 世代异常(
                f"升代前水位漂移：列 {旧} / 现行 {wm['现行世代']} / 旧水 {wm['旧水位']}",
                码_水位不符,
            )
        新 = 旧 + 1  # 拨高一格，不接受外部指定世代字串
        ts = 现在()
        戳号 = 新号("戳")
        升号 = 新号("升代")
        try:
            # 1) 权威列拨高一格（唯一权威源）
            c.execute(
                "UPDATE 描述符本 SET 世代=?, 写时=? WHERE 结点号=?",
                (新, ts, root["结点号"]),
            )
            # 2) 树旁证据灯/戳在同一事务内重盖到新世代（传播证据，非第二权威）
            c.execute(
                """
                INSERT INTO 世代证据(口号,结点号,灯世代,灯态,戳号,盖时,撕时)
                VALUES(?,?,?, '亮', ?, ?, '')
                ON CONFLICT(口号) DO UPDATE SET
                  结点号=excluded.结点号,
                  灯世代=excluded.灯世代,
                  灯态='亮',
                  戳号=excluded.戳号,
                  盖时=excluded.盖时,
                  撕时=''
                """,
                (口号, root["结点号"], 新, 戳号, ts),
            )
            # 3) 水位推进、清飞行（飞行数字解冻为新现行值）
            c.execute(
                """
                UPDATE 世代钉水位
                   SET 现行世代=?, 旧水位=?, 态='稳', 飞行令牌='',
                       飞行世代=NULL, 飞行起时='', 更新时=?
                 WHERE 口号=?
                """,
                (新, 旧, ts, 口号),
            )
            # 4) 升代流水
            c.execute(
                """
                INSERT INTO 世代升代流水(升号,口号,旧世代,新世代,令牌,结果,错码,记时)
                VALUES(?,?,?,?,?, '成', '', ?)
                """,
                (升号, 口号, 旧, 新, 令牌, ts),
            )
            c.commit()
        except Exception as e:  # 半截改代 => 退回旧水位
            c.rollback()
            _记回滚(c, 口号, 令牌, 旧, 新, f"完成失败:{e}")
            raise
        return {
            "升号": 升号,
            "口号": 口号,
            "结点号": root["结点号"],
            "权威源": 权威源,
            "旧世代": 旧,
            "新世代": 新,
            "戳号": 戳号,
            "证据有无": True,
            "记时": ts,
        }


def 撤飞行(c, 口号: str, 令牌: str, 错码: str = "升代中止") -> dict:
    """失败闭/回滚：清除飞行预约，现行水位保持旧值不动。"""
    wm = _水位行(c, 口号)
    旧 = wm["旧水位"] if wm is not None else 0
    if wm is not None and wm["飞行令牌"] == 令牌:
        c.execute(
            """
            UPDATE 世代钉水位
               SET 态='稳', 飞行令牌='', 飞行世代=NULL, 飞行起时='', 更新时=?
             WHERE 口号=?
            """,
            (现在(), 口号),
        )
        _记回滚(c, 口号, 令牌, 旧, (wm["飞行世代"] or 0), 错码)
        c.commit()
    return {"口号": 口号, "退回水位": 旧, "错码": 错码}


def _记回滚(c, 口号: str, 令牌: str, 旧: int, 目标: int, 错码: str) -> None:
    try:
        c.execute(
            """
            INSERT INTO 世代升代流水(升号,口号,旧世代,新世代,令牌,结果,错码,记时)
            VALUES(?,?,?,?,?, '回滚', ?, ?)
            """,
            (新号("升代"), 口号, 旧, 目标, 令牌, 错码[:80], 现在()),
        )
        c.commit()
    except Exception:
        c.rollback()


def 升代(c, 口号: str, 期望世代: int | None = None) -> dict:
    """高层升代：开飞行 → （可选 CAS）→ 原子完成；任何异常撤回飞行。

    期望世代用于乐观并发：传入时必须等于当前旧水位，否则拒（水位不符）。
    """
    飞 = 开飞行(c, 口号)
    令牌 = 飞["令牌"]
    try:
        if 期望世代 is not None and 期望世代 != 飞["旧世代"]:
            raise 世代异常(
                f"期望旧水位 {期望世代} 与实际 {飞['旧世代']} 不符",
                码_水位不符,
            )
        return 完成升代(c, 口号, 令牌)
    except Exception:
        try:
            撤飞行(c, 口号, 令牌, "升代未完成退回旧水位")
        except Exception:
            pass
        raise


# ---------------------------------------------------------------------------
# 撕证 / 证据维护（测试与现场切开验用）
# ---------------------------------------------------------------------------

def 撕世代灯(c, 口号: str) -> dict:
    """把树旁世代证据灯/戳撕灭（保留行，灯态='撕'）。"""
    初始化世代(c)
    ev = _证据行(c, 口号)
    if ev is None:
        # 连行都没有：造一条已撕的空证据，确保核证/闸能看到「无证据」
        c.execute(
            """
            INSERT INTO 世代证据(口号,结点号,灯世代,灯态,戳号,盖时,撕时)
            VALUES(?, '', 0, '撕', '', ?, ?)
            ON CONFLICT(口号) DO UPDATE SET 灯态='撕', 撕时=excluded.撕时
            """,
            (口号, 现在(), 现在()),
        )
    else:
        c.execute(
            "UPDATE 世代证据 SET 灯态='撕', 撕时=? WHERE 口号=?",
            (现在(), 口号),
        )
    c.commit()
    return {"口号": 口号, "证据态": "撕"}


def 拔世代证据(c, 口号: str) -> dict:
    """硬删除证据行（彻底撕掉世代证）。"""
    初始化世代(c)
    c.execute("DELETE FROM 世代证据 WHERE 口号=?", (口号,))
    c.commit()
    return {"口号": 口号, "证据态": "无"}


# ---------------------------------------------------------------------------
# 占位读闸（跟描述符列；灯/戳在场且同值为必要证据条件）
# ---------------------------------------------------------------------------

def 世代读闸(c, 结点号: str) -> dict:
    """占位放行前的世代读闸。返回放行摘要；不满足即抛 世代异常（失败闭）。"""
    初始化世代(c)
    node = c.execute(
        "SELECT * FROM 枚举树 WHERE 结点号=?", (结点号,)
    ).fetchone()
    if not node:
        raise 世代异常(f"枚举树结点不存在：{结点号}", 码_结点不存在, 状态=404)
    口号 = node["口号"]
    port = _口行(c, 口号)
    wm = _确保水位(c, 口号)

    # 1) 飞行中：世代数字冻结在旧水位，交错对撞一律失败闭
    if wm["态"] == "升代中":
        raise 世代异常(
            f"口{口号}升代飞行中，世代数字冻结于旧水位 {wm['现行世代']}，"
            f"占位对撞不放行（目标 {wm['飞行世代']} 尚未生效）",
            码_飞行冻结,
        )
    if port["冻结"] == "是":
        raise 世代异常(f"宿主口 {口号} 已冻结", 码_口冻结)

    # 2) 唯一权威源：描述符本世代列，严格整数（手改字串 => 世代幽灵整拒）
    d = c.execute(
        "SELECT 世代 FROM 描述符本 WHERE 结点号=?", (结点号,)
    ).fetchone()
    if d is None:
        raise 世代异常(f"结点 {结点号} 缺描述符行，无世代权威", 码_世代幽灵)
    列世代 = _整数世代(d["世代"], f"结点{结点号}描述符列")

    # 3) 树旁证据灯/戳必须在场且亮
    ev = _证据行(c, 口号)
    if ev is None or ev["灯态"] != "亮" or not ev["戳号"]:
        raise 世代异常(
            f"口{口号}枚举树世代证据灯/戳缺失或已撕，"
            f"拒绝按旧代 {列世代} 放行占位",
            码_证据缺失,
        )
    灯世代 = _整数世代(ev["灯世代"], f"口{口号}世代灯")

    # 4) 列与灯并行混写、数值打架 => 双权威当场红
    if 灯世代 != 列世代:
        raise 世代异常(
            f"描述符列世代 {列世代} 与树旁灯世代 {灯世代} 不一致："
            f"列灯并行双权威，当场红，禁止择一放行",
            码_双权威,
        )
    if wm["现行世代"] != 列世代:
        raise 世代异常(
            f"水位世代 {wm['现行世代']} 与权威列世代 {列世代} 漂移",
            码_双权威,
        )

    return {
        "放行": True,
        "口号": 口号,
        "结点号": 结点号,
        "权威源": 权威源,
        "世代": 列世代,
        "证据戳号": ev["戳号"],
        "证据态": ev["灯态"],
    }


def 世代钉占位(c, 结点号: str, 接口序: int = 0, 幂等键: str = "") -> dict:
    """经过世代读闸的占位钉入：闸不过整笔拒，绝不按旧代往下走。"""
    闸 = 世代读闸(c, 结点号)
    口号 = 闸["口号"]
    if 幂等键:
        old = c.execute(
            "SELECT * FROM 接口占位 WHERE 幂等键=? AND 态='钉'", (幂等键,)
        ).fetchone()
        if old:
            return {
                "占位号": old["占位号"],
                "结点号": old["结点号"],
                "口号": old["口号"],
                "接口序": old["接口序"],
                "态": old["态"],
                "钉世代": old["钉世代"] if "钉世代" in old.keys() else 0,
                "幂等": True,
            }
    clash = c.execute(
        "SELECT * FROM 接口占位 WHERE 结点号=? AND 接口序=? AND 态='钉'",
        (结点号, 接口序),
    ).fetchone()
    if clash:
        raise 世代异常(
            f"结点 {结点号} 接口序 {接口序} 已钉（占位号 {clash['占位号']}）",
            码_接口已钉,
        )
    ts = 现在()
    占位号 = 新号("占")
    c.execute(
        """
        INSERT INTO 接口占位
          (占位号,结点号,口号,接口序,态,幂等键,钉时,释时,钉世代)
        VALUES (?,?,?,?, '钉', ?, ?, '', ?)
        """,
        (占位号, 结点号, 口号, 接口序, 幂等键 or "", ts, 闸["世代"]),
    )
    c.execute(
        "UPDATE 宿主口册 SET 态='忙', 更新时=? WHERE 口号=?",
        (ts, 口号),
    )
    c.commit()
    return {
        "占位号": 占位号,
        "结点号": 结点号,
        "口号": 口号,
        "接口序": 接口序,
        "态": "钉",
        "钉世代": 闸["世代"],
        "权威源": 权威源,
        "证据戳号": 闸["证据戳号"],
    }


# ---------------------------------------------------------------------------
# 核证：世代摘要 + 证据有无 + 口态 + 核对点
# ---------------------------------------------------------------------------

def _口核证行(c, p) -> dict:
    口号 = p["口号"]
    root = _根结点(c, 口号)
    钉中 = c.execute(
        "SELECT COUNT(*) FROM 接口占位 WHERE 口号=? AND 态='钉'", (口号,)
    ).fetchone()[0]

    # 空口无树：世代核证不适用，记过而非世代故障（与基础枚口核的空口判定一致）
    if root is None:
        return {
            "口号": 口号,
            "口态": p["态"],
            "有树": False,
            "适用": False,
            "根结点号": "",
            "树根": 0,
            "钉中": 钉中,
            "世代": None,
            "世代摘要": {
                "权威源": 权威源,
                "列世代": None,
                "灯世代": None,
                "水位世代": None,
                "旧水位": None,
                "飞行目标世代": None,
                "飞行中": False,
            },
            "证据有无": False,
            "证据态": "无",
            "证据戳号": "",
            "飞行中": False,
            "核对点": [
                {"点": "无树", "态": "过", "码": "", "详情": "空口无枚举树，世代核证不适用"}
            ],
            "核对": "过",
        }

    wm = _确保水位(c, 口号)
    ev = _证据行(c, 口号)

    核对点: list[dict] = []

    def 点(名: str, 过: bool, 码: str = "", 详情: str = "") -> None:
        核对点.append({"点": 名, "态": "过" if 过 else "破", "码": 码, "详情": 详情})

    # 权威源唯一
    源唯一 = (wm["权威源"] == 权威源)
    点("权威源唯一", 源唯一, "" if 源唯一 else 码_双权威,
       f"权威源={wm['权威源']}（本题只留 {权威源}）")

    # 列世代整数（幽灵检测）
    列世代 = None
    列整数 = False
    if root is not None:
        d = c.execute(
            "SELECT 世代 FROM 描述符本 WHERE 结点号=?", (root["结点号"],)
        ).fetchone()
        if d is not None:
            列世代 = d["世代"]
            列整数 = isinstance(列世代, int) and not isinstance(列世代, bool)
    点("世代列整数", 列整数, "" if 列整数 else 码_世代幽灵,
       f"描述符本.世代={列世代!r}")

    # 证据有无
    证据有 = bool(ev is not None and ev["灯态"] == "亮" and ev["戳号"])
    证据态 = ev["灯态"] if ev is not None else "无"
    灯世代 = ev["灯世代"] if ev is not None else None
    点("世代证据在", 证据有, "" if 证据有 else 码_证据缺失,
       f"灯/戳态={证据态}, 戳号={ev['戳号'] if ev else ''}")

    # 列灯同源（双权威检测）
    if 证据有 and 列整数 and isinstance(灯世代, int):
        同源 = 灯世代 == 列世代
        点("列灯同源", 同源, "" if 同源 else 码_双权威,
           f"列世代={列世代} / 灯世代={灯世代}")
    elif not 证据有:
        点("列灯同源", False, 码_证据缺失, "证据缺失，无法对拍")
    else:
        点("列灯同源", False, 码_世代幽灵, "世代值非整数，无法对拍")

    # 水位跟列
    水位世代 = wm["现行世代"]
    水位跟 = 列整数 and 水位世代 == 列世代
    点("水位跟列", 水位跟, "" if 水位跟 else 码_双权威,
       f"水位={水位世代} / 列={列世代}")

    # 有树仍挂旧代即错：该口所有描述符行里，低于现行权威世代的计数
    旧挂 = 0
    if 列整数:
        旧挂 = c.execute(
            """
            SELECT COUNT(*) FROM 描述符本 d
            JOIN 枚举树 t ON t.结点号 = d.结点号
            WHERE t.口号=? AND d.世代 < ?
            """,
            (口号, 水位世代),
        ).fetchone()[0]
    点("无旧代挂树", 旧挂 == 0, "" if 旧挂 == 0 else "世代旧挂",
       f"挂在旧代的描述符行={旧挂}")

    # 飞行冻结
    飞行中 = wm["态"] == "升代中"
    if 飞行中:
        点("飞行世代冻结", True, "",
           f"升代在飞：对外仍认旧水位 {水位世代}，目标 {wm['飞行世代']} 未生效")
    else:
        点("飞行世代冻结", True, "", "稳定，无在飞升代")

    行过 = all(k["态"] == "过" for k in 核对点)

    return {
        "口号": 口号,
        "口态": p["态"],
        "有树": True,
        "适用": True,
        "根结点号": root["结点号"],
        "树根": c.execute(
            "SELECT COUNT(*) FROM 枚举树 WHERE 口号=? AND 父结点=''", (口号,)
        ).fetchone()[0],
        "钉中": 钉中,
        "世代": 列世代 if 列整数 else None,
        "世代摘要": {
            "权威源": 权威源,
            "列世代": 列世代 if 列整数 else None,
            "灯世代": 灯世代 if isinstance(灯世代, int) else None,
            "水位世代": 水位世代,
            "旧水位": wm["旧水位"],
            "飞行目标世代": wm["飞行世代"],
            "飞行中": 飞行中,
        },
        "证据有无": 证据有,
        "证据态": 证据态,
        "证据戳号": ev["戳号"] if ev is not None else "",
        "飞行中": 飞行中,
        "核对点": 核对点,
        "核对": "过" if 行过 else "破",
    }


def 核证世代(c, 口号: str | None = None) -> dict:
    """核证世代：吐世代摘要、证据有无、口态、核对点；有一树挂旧代即全红。"""
    初始化世代(c)
    if 口号:
        ports = [dict(_口行(c, 口号))]
    else:
        ports = [dict(r) for r in c.execute("SELECT * FROM 宿主口册 ORDER BY 口号")]
    口摘要 = [_口核证行(c, p) for p in ports]
    全过 = all(r["核对"] == "过" for r in 口摘要)
    飞行中口 = [r["口号"] for r in 口摘要 if r["飞行中"]]
    核对点总览 = [
        {"口号": r["口号"], **k} for r in 口摘要 for k in r["核对点"]
    ]
    return {
        "权威源": 权威源,
        "权威源唯一": True,
        "全过": 全过,
        "飞行中": 飞行中口,
        "口摘要": 口摘要,
        "核对点总览": 核对点总览,
    }


# ---------------------------------------------------------------------------
# 夹具料装载 / seed 预置
# ---------------------------------------------------------------------------

def 装载料(c, 料: dict) -> dict:
    """把 ``夹具*料.json`` 的场景料装进当前库（分测加载用）。

    料 schema 见 fixtures/夹具升代后再钉料.json 与 撕证旧代料.json。
    仅做插入，调用方负责给一个干净库。
    """
    初始化世代(c)
    插脊枚举.初始化(c)
    for p in 料.get("端口", []):
        c.execute(
            "INSERT INTO 宿主口册(口号,名,态,冻结,更新时) VALUES(?,?,?,?,?)",
            (p["口号"], p.get("名", p["口号"]), p.get("态", "有树"),
             p.get("冻结", "否"), p.get("更新时", 现在())),
        )
    for t in 料.get("树", []):
        c.execute(
            """
            INSERT INTO 枚举树(结点号,口号,父结点,层深,类码摘要,名,入树时)
            VALUES(?,?,?,?,?,?,?)
            """,
            (t["结点号"], t["口号"], t.get("父结点", ""), t.get("层深", 0),
             t.get("类码摘要", "00"), t.get("名", "外设"), t.get("入树时", 现在())),
        )
    for d in 料.get("描述符", []):
        c.execute(
            "INSERT INTO 描述符本(结点号,厂商,产品,配置摘要,世代,写时) VALUES(?,?,?,?,?,?)",
            (d["结点号"], d.get("厂商", "Acme"), d.get("产品", "外设"),
             d.get("配置摘要", "cfg0"), d["世代"], d.get("写时", 现在())),
        )
    for e in 料.get("证据灯", []):
        c.execute(
            """
            INSERT INTO 世代证据(口号,结点号,灯世代,灯态,戳号,盖时,撕时)
            VALUES(?,?,?,?,?,?,?)
            """,
            (e["口号"], e.get("结点号", ""), e.get("灯世代", 1),
             e.get("灯态", "亮"), e.get("戳号", ""),
             e.get("盖时", 现在()), e.get("撕时", "")),
        )
    for w in 料.get("水位", []):
        c.execute(
            """
            INSERT INTO 世代钉水位
              (口号,权威源,现行世代,旧水位,态,飞行令牌,飞行世代,飞行起时,更新时)
            VALUES(?,?,?,?,?,?,?,?,?)
            """,
            (w["口号"], w.get("权威源", 权威源), w.get("现行世代", 1),
             w.get("旧水位", w.get("现行世代", 1)), w.get("态", "稳"),
             w.get("飞行令牌", ""), w.get("飞行世代"),
             w.get("飞行起时", ""), w.get("更新时", 现在())),
        )
    for r in 料.get("占位", []):
        c.execute(
            """
            INSERT INTO 接口占位
              (占位号,结点号,口号,接口序,态,幂等键,钉时,释时,钉世代)
            VALUES(?,?,?,?,?,?,?,?,?)
            """,
            (r["占位号"], r["结点号"], r["口号"], r.get("接口序", 0),
             r.get("态", "钉"), r.get("幂等键", ""), r.get("钉时", 现在()),
             r.get("释时", ""), r.get("钉世代", 0)),
        )
    c.commit()
    return {"装入端口": len(料.get("端口", [])), "料名": 料.get("料名", "")}


def 预置口甲旧代(c) -> dict:
    """seed 预置：口甲有树且旧世代一行（口乙作邻口隔离对照）。

    幂等：口甲已有枚举树则不动，避免覆盖现场。
    """
    初始化世代(c)
    ts = 现在()
    if c.execute("SELECT COUNT(*) FROM 宿主口册 WHERE 口号='口甲'").fetchone()[0] == 0:
        c.execute(
            "INSERT INTO 宿主口册(口号,名,态,冻结,更新时) VALUES(?,?,?,?,?)",
            ("口甲", "前面板甲口", "有树", "否", ts),
        )
    if c.execute("SELECT COUNT(*) FROM 枚举树 WHERE 口号='口甲'").fetchone()[0] == 0:
        结甲 = "结-口甲-旧代"
        c.execute(
            "INSERT INTO 枚举树(结点号,口号,父结点,层深,类码摘要,名,入树时) "
            "VALUES(?,?,?,?,?,?,?)",
            (结甲, "口甲", "", 0, "08", "存储棒甲", ts),
        )
        # seed 预置口甲有树且旧世代一行：世代=1
        c.execute(
            "INSERT INTO 描述符本(结点号,厂商,产品,配置摘要,世代,写时) "
            "VALUES(?,?,?,?,?,?)",
            (结甲, "DemoVid", "存储棒甲", "cfg1", 1, ts),
        )
        c.execute(
            """
            INSERT INTO 世代证据(口号,结点号,灯世代,灯态,戳号,盖时,撕时)
            VALUES('口甲',?,1,'亮','戳-口甲-旧代',?,'')
            ON CONFLICT(口号) DO UPDATE SET 灯态='亮'
            """,
            (结甲, ts),
        )
        c.execute(
            """
            INSERT INTO 世代钉水位
              (口号,权威源,现行世代,旧水位,态,飞行令牌,飞行世代,飞行起时,更新时)
            VALUES('口甲',? ,1,1,'稳','',NULL,'',?)
            ON CONFLICT(口号) DO UPDATE SET 权威源=excluded.权威源
            """,
            (权威源, ts),
        )
        c.execute(
            "UPDATE 宿主口册 SET 态='有树', 更新时=? WHERE 口号='口甲'", (ts,)
        )
    # 邻口 口乙：独立旧代水位，供邻口世代隔离对照
    if c.execute("SELECT COUNT(*) FROM 宿主口册 WHERE 口号='口乙'").fetchone()[0] == 0:
        c.execute(
            "INSERT INTO 宿主口册(口号,名,态,冻结,更新时) VALUES(?,?,?,?,?)",
            ("口乙", "扩展坞乙口", "有树", "否", ts),
        )
    if c.execute("SELECT COUNT(*) FROM 枚举树 WHERE 口号='口乙'").fetchone()[0] == 0:
        结乙 = "结-口乙-旧代"
        c.execute(
            "INSERT INTO 枚举树(结点号,口号,父结点,层深,类码摘要,名,入树时) "
            "VALUES(?,?,?,?,?,?,?)",
            (结乙, "口乙", "", 0, "09", "扩展坞", ts),
        )
        c.execute(
            "INSERT INTO 描述符本(结点号,厂商,产品,配置摘要,世代,写时) "
            "VALUES(?,?,?,?,?,?)",
            (结乙, "DemoVid", "扩展坞", "cfg9", 1, ts),
        )
        c.execute(
            """
            INSERT INTO 世代证据(口号,结点号,灯世代,灯态,戳号,盖时,撕时)
            VALUES('口乙',?,1,'亮','戳-口乙-旧代',?,'')
            ON CONFLICT(口号) DO UPDATE SET 灯态='亮'
            """,
            (结乙, ts),
        )
        c.execute(
            """
            INSERT INTO 世代钉水位
              (口号,权威源,现行世代,旧水位,态,飞行令牌,飞行世代,飞行起时,更新时)
            VALUES('口乙',? ,1,1,'稳','',NULL,'',?)
            ON CONFLICT(口号) DO UPDATE SET 权威源=excluded.权威源
            """,
            (权威源, ts),
        )
        c.execute(
            "UPDATE 宿主口册 SET 态='有树', 更新时=? WHERE 口号='口乙'", (ts,)
        )
    c.commit()
    return 核证世代(c)
