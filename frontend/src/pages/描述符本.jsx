import React, { useCallback, useEffect, useState } from "react";
import { get } from "../api.js";
import { 证据灯徽 } from "../世代组件.jsx";

export default function 描述符本() {
  const [rows, setRows] = useState([]);
  const [核证, set核证] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    setErr("");
    try {
      const [本, 核] = await Promise.all([
        get("/api/描述符本"),
        get("/api/世代/核证"),
      ]);
      setRows(本);
      set核证(核);
    } catch (e) {
      setErr(String(e.message || e));
    }
  }, []);

  useEffect(() => {
    load().catch((e) => setErr(String(e.message || e)));
  }, [load]);

  const 核by根结点 = {};
  (核证?.口摘要 || []).forEach((r) => {
    if (r.根结点号) 核by根结点[r.根结点号] = r;
  });

  const cols = ["结点号", "厂商", "产品", "配置摘要", "写时"];

  return (
    <section>
      <h2 className="块题">描述符本</h2>
      <p className="说明">
        结点对应的厂商 / 产品 / 配置摘要。<b className="权威标">世代列是本题唯一权威源（只读）</b>
        ：只能经「POST /api/世代/升代」拨高一格，页面不提供手改；树旁世代灯/戳是同事务盖下的证据，
        与本列同源对拍。
      </p>
      <div className="行钮">
        <button className="次" type="button" onClick={() => load()}>
          刷新
        </button>
        <span className="权威条">
          权威源：<b>{核证?.权威源 || "描述符列"}</b>
          {核证 ? (
            <span className={核证.全过 ? "徽通" : "徽破"}>
              世代核证 {核证.全过 ? "全过" : "有破"}
            </span>
          ) : null}
        </span>
      </div>
      {msg ? <p className="提示">{msg}</p> : null}
      {err ? <p className="提示 错">{err}</p> : null}

      <div className="表外">
        <table>
          <thead>
            <tr>
              {cols.map((c) => (
                <th key={c}>{c}</th>
              ))}
              <th>
                世代
                <span className="只读标" title="世代列只读，禁止手改字串">
                  只读·权威列
                </span>
              </th>
              <th>世代证据同源</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={cols.length + 2}>暂无行</td>
              </tr>
            ) : (
              rows.map((r) => {
                const 核行 = 核by根结点[r.结点号];
                const 是整数 = Number.isInteger(r.世代);
                const 同源 = 核行 && 核行.世代摘要?.列世代 === r.世代;
                return (
                  <tr key={r.结点号}>
                    {cols.map((c) => (
                      <td key={c}>{String(r[c] ?? "")}</td>
                    ))}
                    <td>
                      <span
                        className={`世代值 ${是整数 ? "" : "幽灵"}`}
                        title={
                          是整数
                            ? "描述符本.世代（只读整数列）"
                            : "世代列出现非整数手改字串：世代幽灵，整口拒"
                        }
                      >
                        {String(r.世代 ?? "")}
                      </span>
                    </td>
                    <td>
                      {核行 ? (
                        <>
                          <证据灯徽 行={核行} />
                          <span className={同源 ? "徽通 对拍" : "徽破 对拍"}>
                            {同源 ? "同源对拍一致" : "列灯/摘要不一致"}
                          </span>
                        </>
                      ) : (
                        <span className="字淡">—</span>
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
