import React, { useCallback, useEffect, useMemo, useState } from "react";
import { get, post } from "../api.js";
import { 证据灯徽 } from "../世代组件.jsx";

export default function 接口占位() {
  const [rows, setRows] = useState([]);
  const [树行, set树行] = useState([]);
  const [核证, set核证] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [结点号, set结点号] = useState("");
  const [接口序, set接口序] = useState(0);
  const [钉中, set钉中] = useState(false);

  const load = useCallback(async () => {
    const [占, 树, 核] = await Promise.all([
      get("/api/接口占位"),
      get("/api/枚举树"),
      get("/api/世代/核证"),
    ]);
    setRows(占);
    set树行(树);
    set核证(核);
    set结点号((cur) => cur || (树[0]?.结点号 ?? ""));
  }, []);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  const 核by口 = useMemo(() => {
    const m = {};
    (核证?.口摘要 || []).forEach((r) => {
      m[r.口号] = r;
    });
    return m;
  }, [核证]);

  const 证据口 = (核证?.口摘要 || []).filter((r) => r.适用 !== false);

  async function 释(占位号) {
    setErr("");
    setMsg("");
    try {
      await post(`/api/释占位/${占位号}`);
      setMsg(`已释 ${占位号}`);
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  }

  async function 世代钉(e) {
    e.preventDefault();
    setErr("");
    setMsg("");
    set钉中(true);
    try {
      const out = await post("/api/世代/钉占位", {
        结点号,
        接口序: Number(接口序) || 0,
      });
      setMsg(`世代闸放行：已钉 ${out.占位号}，跟世代 ${out.钉世代}（权威源 ${out.权威源}）`);
      await load();
    } catch (ex) {
      // 世代证缺 / 世代幽灵 / 双权威 / 飞行冻结 等错码已由 api.js 拼成 [错码] 消息
      setErr(String(ex.message || ex));
    } finally {
      set钉中(false);
    }
  }

  return (
    <section>
      <h2 className="块题">接口占位</h2>
      <p className="说明">
        钉住接口序才能用设备；释钉后才允许净拔。下方「世代闸钉占位」走描述符世代钉读闸：
        跟<b className="权威标">描述符本世代列</b>，且树旁证据灯/戳须在场同值；
        撕证、手改字串、列灯双权威、升代飞行中一律失败闭。
      </p>
      <div className="行钮">
        <button className="次" type="button" onClick={() => load().catch((e) => setErr(String(e.message || e)))}>
          刷新
        </button>
        {核证 ? (
          <span className={核证.全过 ? "徽通 权威条" : "徽破 权威条"}>
            世代核证：{核证.全过 ? "全过" : "有破"}
          </span>
        ) : null}
      </div>
      {msg ? <p className="提示 通">{msg}</p> : null}
      {err ? <p className="提示 错">{err}</p> : null}

      {证据口.length > 0 ? (
        <div className="证据条带">
          {证据口.map((r) => (
            <div className={`证据卡 ${r.核对 === "过" ? "通" : "破"}`} key={r.口号}>
              <div className="证据卡头">
                <b>{r.口号}</b>
                <span className="口态标">{r.口态}</span>
              </div>
              <证据灯徽 行={r} />
            </div>
          ))}
        </div>
      ) : null}

      <form className="闸表单" onSubmit={世代钉}>
        <label>
          结点
          <select value={结点号} onChange={(e) => set结点号(e.target.value)}>
            {树行.length === 0 ? <option value="">（无树结点）</option> : null}
            {树行.map((t) => (
              <option key={t.结点号} value={t.结点号}>
                {t.口号} · {t.名} · {t.结点号}
              </option>
            ))}
          </select>
        </label>
        <label>
          接口序
          <input
            type="number"
            min={0}
            value={接口序}
            onChange={(e) => set接口序(e.target.value)}
          />
        </label>
        <button type="submit" disabled={钉中 || !结点号}>
          {钉中 ? "世代闸核对中…" : "世代闸钉占位"}
        </button>
        <span className="表单注">独立路径 POST /api/世代/钉占位，不复用旧插写入口</span>
      </form>

      <div className="表外">
        <table>
          <thead>
            <tr>
              <th>占位号</th>
              <th>口号</th>
              <th>结点号</th>
              <th>接口序</th>
              <th>态</th>
              <th>钉世代</th>
              <th>本口世代证据</th>
              <th>钉时</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={9}>暂无占位行</td>
              </tr>
            ) : (
              rows.map((r) => {
                const 核行 = 核by口[r.口号];
                return (
                  <tr key={r.占位号}>
                    <td className="字淡">{r.占位号}</td>
                    <td>
                      <b>{r.口号}</b>
                    </td>
                    <td className="字淡">{r.结点号}</td>
                    <td>{r.接口序}</td>
                    <td>
                      <span className={r.态 === "钉" ? "徽通" : "字淡"}>{r.态}</span>
                    </td>
                    <td>
                      {r.钉世代 && r.钉世代 > 0 ? (
                        <span className="世代值">{r.钉世代}</span>
                      ) : (
                        <span className="字淡" title="旧路径占位，未经世代闸">
                          旧闸外
                        </span>
                      )}
                    </td>
                    <td>
                      <证据灯徽 行={核行} 带世代={false} />
                    </td>
                    <td className="字淡">{r.钉时}</td>
                    <td>
                      {r.态 === "钉" ? (
                        <button type="button" className="次" onClick={() => 释(r.占位号)}>
                          释钉
                        </button>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
