import React, { useCallback, useEffect, useState } from "react";
import { get, post } from "../api.js";
import { 世代口卡 } from "../世代组件.jsx";

export default function 枚口核() {
  const [base, setBase] = useState(null);
  const [核证, set核证] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [忙, set忙] = useState("");

  const load = useCallback(async () => {
    setErr("");
    try {
      const [核, 证] = await Promise.all([
        get("/api/枚口核"),
        get("/api/世代/核证"),
      ]);
      setBase(核);
      set核证(证);
    } catch (e) {
      setErr(String(e.message || e));
    }
  }, []);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  async function 升代(口号) {
    setErr("");
    setMsg("");
    set忙(口号);
    try {
      const out = await post("/api/世代/升代", { 口号 });
      setMsg(
        `口 ${口号} 升代成功：${out.旧世代} → ${out.新世代}（戳 ${out.证据戳号 || ""}）`,
      );
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    } finally {
      set忙("");
    }
  }

  const 基行 = base?.行 || [];
  const 口卡 = 核证?.口摘要 || [];
  const 世代全过 = 核证?.全过 ?? base?.世代核证?.全过;
  const 总过 = base?.全过 && 世代全过;

  return (
    <section>
      <h2 className="块题">枚口核</h2>
      <p className="说明">
        同屏核对两件事：① 口态与树根、钉中占位的基础票据；②
        <b className="权威标">描述符世代（唯一权威列）</b>
        与树旁证据灯/戳、水位的同源核证。每张世代卡吐出
        <b>世代摘要、证据有无、口态、核对点</b>；升代走独立路径
        <code> POST /api/世代/升代</code>，升代后必须拿到新世代证据。
      </p>
      <div className="行钮">
        <button className="次" type="button" onClick={() => load()}>
          刷新
        </button>
        <span className={base?.全过 ? "徽通" : "徽破"}>
          口态核：{base ? (base.全过 ? "全过" : "有破") : "加载中"}
        </span>
        <span className={世代全过 ? "徽通 权威条" : "徽破 权威条"}>
          世代核证：{世代全过 != null ? (世代全过 ? "全过" : "有破") : "加载中"}
          {核证 ? `（权威源 ${核证.权威源}）` : ""}
        </span>
        {总过 != null ? (
          <span className={总过 ? "徽通" : "徽破"}>总核 {总过 ? "过" : "破"}</span>
        ) : null}
      </div>
      {msg ? <p className="提示 通">{msg}</p> : null}
      {err ? <p className="提示 错">{err}</p> : null}

      <h3 className="小节题">世代核证同屏（世代摘要 · 证据有无 · 口态 · 核对点）</h3>
      <div className="世代卡组">
        {口卡.length === 0 ? (
          <p className="字淡">暂无口摘要。</p>
        ) : (
          口卡.map((r) => (
            <世代口卡 key={r.口号} 行={r} on升代={升代} 忙={忙} />
          ))
        )}
      </div>

      <h3 className="小节题">口态基础核（含并入的世代字段）</h3>
      <div className="表外">
        <table>
          <thead>
            <tr>
              <th>口号</th>
              <th>口态</th>
              <th>树根</th>
              <th>钉中</th>
              <th>口态核对</th>
              <th>世代列</th>
              <th>证据有无</th>
              <th>证据态</th>
              <th>世代核对</th>
              <th>飞行中</th>
            </tr>
          </thead>
          <tbody>
            {基行.length === 0 ? (
              <tr>
                <td colSpan={10}>暂无口行</td>
              </tr>
            ) : (
              基行.map((r) => (
                <tr key={r.口号}>
                  <td>
                    <b>{r.口号}</b>
                  </td>
                  <td>
                    <span className="口态标">{r.口态}</span>
                  </td>
                  <td>{r.树根}</td>
                  <td>{r.钉中}</td>
                  <td>
                    <span className={r.核对 === "过" ? "徽通" : "徽破"}>{r.核对}</span>
                  </td>
                  <td>
                    {typeof r.世代 === "number" ? (
                      <span className="世代值">{r.世代}</span>
                    ) : (
                      <span className="字淡">—</span>
                    )}
                  </td>
                  <td>
                    {r.证据有无 ? (
                      <span className="徽通">有</span>
                    ) : r.证据有无 === false ? (
                      <span className="徽破">无</span>
                    ) : (
                      <span className="字淡">—</span>
                    )}
                  </td>
                  <td>{r.证据态 ?? "—"}</td>
                  <td>
                    {r.世代核对 ? (
                      <span className={r.世代核对 === "过" ? "徽通" : "徽破"}>
                        {r.世代核对}
                      </span>
                    ) : (
                      <span className="字淡">—</span>
                    )}
                  </td>
                  <td>{r.飞行中 ? <span className="徽破">冻结中</span> : "否"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
