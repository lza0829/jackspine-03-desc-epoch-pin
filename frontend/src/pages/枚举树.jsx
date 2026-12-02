import React, { useCallback, useEffect, useState } from "react";
import { get } from "../api.js";
import { 证据灯徽 } from "../世代组件.jsx";

export default function 枚举树() {
  const [rows, setRows] = useState([]);
  const [核证, set核证] = useState(null);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setErr("");
    try {
      const [树, 核] = await Promise.all([
        get("/api/枚举树"),
        get("/api/世代/核证"),
      ]);
      setRows(树);
      set核证(核);
    } catch (e) {
      setErr(String(e.message || e));
    }
  }, []);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  const 核by口 = {};
  (核证?.口摘要 || []).forEach((r) => {
    核by口[r.口号] = r;
  });

  const 证据口 = (核证?.口摘要 || []).filter((r) => r.适用 !== false);

  return (
    <section>
      <h2 className="块题">枚举树</h2>
      <p className="说明">
        插上后按描述符长出的结点树。树旁<b className="权威标">世代证据灯/戳</b>
        是升代事务同盖的传播证据：灯亮且世代与描述符列同源才放行占位；
        灯被撕即失败闭，列灯数值打架当场红。
      </p>
      <div className="行钮">
        <button className="次" type="button" onClick={() => load()}>
          刷新
        </button>
        {核证 ? (
          <span className={核证.全过 ? "徽通 权威条" : "徽破 权威条"}>
            世代核证：{核证.全过 ? "全过" : "有破"}（权威源 {核证.权威源}）
          </span>
        ) : null}
      </div>
      {err ? <p className="提示 错">{err}</p> : null}

      {证据口.length > 0 ? (
        <div className="证据条带">
          {证据口.map((r) => (
            <div className={`证据卡 ${r.核对 === "过" ? "通" : "破"}`} key={r.口号}>
              <div className="证据卡头">
                <b>{r.口号}</b>
                <span className="口态标">{r.口态}</span>
                <span className={r.核对 === "过" ? "徽通" : "徽破"}>{r.核对}</span>
              </div>
              <证据灯徽 行={r} />
              <div className="证据小字">
                列世代 {r.世代 ?? "—"} ／ 灯世代 {r.世代摘要?.灯世代 ?? "—"} ／
                水位 {r.世代摘要?.水位世代 ?? "—"}
              </div>
            </div>
          ))}
        </div>
      ) : null}

      <div className="表外">
        <table>
          <thead>
            <tr>
              <th>结点号</th>
              <th>口号</th>
              <th>层深</th>
              <th>类码摘要</th>
              <th>名</th>
              <th>入树时</th>
              <th>世代证据灯/戳</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={7}>暂无树行（先在总览台演示插棒或 POST /api/插）</td>
              </tr>
            ) : (
              rows.map((r) => {
                const 核行 = 核by口[r.口号];
                return (
                  <tr key={r.结点号}>
                    <td className="字淡">{r.结点号}</td>
                    <td>
                      <b>{r.口号}</b>
                    </td>
                    <td>{r.层深}</td>
                    <td>{r.类码摘要}</td>
                    <td>
                      <span style={{ paddingLeft: `${(r.层深 || 0) * 1.1}rem` }}>
                        {r.父结点 ? "└ " : "● "}
                        {r.名}
                      </span>
                    </td>
                    <td className="字淡">{r.入树时}</td>
                    <td>
                      <证据灯徽 行={核行} />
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
