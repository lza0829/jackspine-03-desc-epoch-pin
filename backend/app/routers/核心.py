from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules import 插脊枚举, 描述符世代钉

api = APIRouter()


class 插入(BaseModel):
    口号: str
    厂商: str = "Acme"
    产品: str = "外设"
    类码: str = "00"
    配置: str = "cfg0"
    幂等键: str = ""


class 钉入(BaseModel):
    结点号: str
    接口序: int = 0
    幂等键: str = ""


class 口号入(BaseModel):
    口号: str = "口甲"


class 升代入(BaseModel):
    口号: str = "口甲"
    期望世代: int | None = None


class 世代钉入(BaseModel):
    结点号: str
    接口序: int = 0
    幂等键: str = ""


def _世代异常转(e: 描述符世代钉.世代异常) -> HTTPException:
    # 错码放进 detail，测试与前端都可断言；升代/核证路径彼此独立。
    return HTTPException(
        status_code=e.状态,
        detail={"错码": e.错码, "消息": str(e)},
    )


def _rows(sql: str, args=()):
    c = 连接()
    try:
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


@api.get("/api/健康")
def 健康():
    return {"ok": True, "名": "插脊"}


@api.get("/api/总览")
def 总览():
    c = 连接()
    try:
        return 插脊枚举.总览(c)
    finally:
        c.close()


@api.post("/api/演示清台")
def 演示清台():
    c = 连接()
    try:
        return 插脊枚举.演示清台(c)
    finally:
        c.close()


@api.post("/api/演示插棒")
def 演示插棒(body: 口号入 = 口号入()):
    c = 连接()
    try:
        return 插脊枚举.演示插棒(c, body.口号)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.get("/api/宿主口")
def 宿主口():
    return _rows("SELECT * FROM 宿主口册 ORDER BY 口号")


@api.get("/api/插拔流水")
def 插拔流水():
    return _rows("SELECT * FROM 插拔流水 ORDER BY 记时 DESC, 流水号 DESC")


@api.get("/api/枚举树")
def 枚举树():
    return _rows("SELECT * FROM 枚举树 ORDER BY 口号, 层深, 结点号")


@api.get("/api/描述符本")
def 描述符本():
    return _rows("SELECT * FROM 描述符本 ORDER BY 结点号")


@api.get("/api/接口占位")
def 接口占位():
    return _rows("SELECT * FROM 接口占位 ORDER BY 钉时 DESC")


@api.get("/api/热拔账")
def 热拔账():
    return _rows("SELECT * FROM 热拔账 ORDER BY 记时 DESC")


@api.get("/api/空桩")
def 空桩():
    return _rows("SELECT * FROM 空桩 ORDER BY 名")


@api.post("/api/插")
def 插(body: 插入):
    c = 连接()
    try:
        return 插脊枚举.插(
            c,
            body.口号,
            厂商=body.厂商,
            产品=body.产品,
            类码=body.类码,
            配置=body.配置,
            幂等键=body.幂等键,
        )
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/api/钉占位")
def 钉占位(body: 钉入):
    c = 连接()
    try:
        return 插脊枚举.钉占位(c, body.结点号, body.接口序, body.幂等键)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/api/释占位/{占位号}")
def 释占位(占位号: str):
    c = 连接()
    try:
        return 插脊枚举.释占位(c, 占位号)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/api/拔")
def 拔(body: 口号入):
    c = 连接()
    try:
        return 插脊枚举.拔(c, body.口号)
    except 插脊枚举.脊异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.get("/api/枚口核")
def 枚口核(口号: str | None = None):
    c = 连接()
    try:
        out = 插脊枚举.枚口核(c, 口号)
        # 组合层把世代摘要/证据有无并进枚口核行；世代逻辑全部在描述符世代钉模块。
        try:
            核 = 描述符世代钉.核证世代(c, 口号)
            世代by口 = {r["口号"]: r for r in 核["口摘要"]}
            for r in out["行"]:
                g = 世代by口.get(r["口号"])
                if g:
                    r["世代"] = g["世代"]
                    r["世代摘要"] = g["世代摘要"]
                    r["证据有无"] = g["证据有无"]
                    r["证据态"] = g["证据态"]
                    r["世代核对"] = g["核对"]
                    r["飞行中"] = g["飞行中"]
            out["世代核证"] = {
                "权威源": 核["权威源"],
                "全过": 核["全过"],
                "飞行中": 核["飞行中"],
            }
        except 描述符世代钉.世代异常:
            # 口不存在等情形交给基础枚口核自身的异常处理
            pass
        return out
    finally:
        c.close()


# ---------------------------------------------------------------------------
# 描述符世代钉：升代与核证世代分路径，不复用插写入口
# ---------------------------------------------------------------------------

@api.post("/api/世代/升代")
def 世代升代(body: 升代入):
    c = 连接()
    try:
        try:
            return 描述符世代钉.升代(c, body.口号, body.期望世代)
        except 描述符世代钉.世代异常 as e:
            raise _世代异常转(e) from e
    finally:
        c.close()


@api.get("/api/世代/核证")
def 世代核证(口号: str | None = None):
    c = 连接()
    try:
        try:
            return 描述符世代钉.核证世代(c, 口号)
        except 描述符世代钉.世代异常 as e:
            raise _世代异常转(e) from e
    finally:
        c.close()


@api.get("/api/世代/读闸")
def 世代读闸(结点号: str):
    c = 连接()
    try:
        try:
            return 描述符世代钉.世代读闸(c, 结点号)
        except 描述符世代钉.世代异常 as e:
            raise _世代异常转(e) from e
    finally:
        c.close()


@api.post("/api/世代/钉占位")
def 世代钉占位路由(body: 世代钉入):
    c = 连接()
    try:
        try:
            return 描述符世代钉.世代钉占位(
                c, body.结点号, body.接口序, body.幂等键
            )
        except 描述符世代钉.世代异常 as e:
            raise _世代异常转(e) from e
    finally:
        c.close()
