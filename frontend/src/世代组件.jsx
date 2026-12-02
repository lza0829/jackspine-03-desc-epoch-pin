import React from "react";

// 世代证据灯/戳徽标：行 = /api/世代/核证 的 口摘要 元素
export function 证据灯徽({ 行, 带世代 = true }) {
  if (!行) return <span className="灯 空">无核证</span>;
  if (行.适用 === false) {
    return (
      <span className="灯 空" title="空口无树，世代证据不适用">
        <i className="灯点" aria-hidden="true" />
        空口
      </span>
    );
  }
  if (行.证据有无) {
    return (
      <span
        className="灯 亮"
        title={`世代证据戳 ${行.证据戳号}；列世代 ${行.世代}`}
      >
        <i className="灯点" aria-hidden="true" />
        灯亮{带世代 ? ` · 世代 ${行.世代 ?? "?"}` : ""}
        <span className="戳号">{行.证据戳号}</span>
      </span>
    );
  }
  return (
    <span className="灯 撕" title="树旁世代证据灯/戳缺失或已撕，占位闸失败闭">
      <i className="灯点" aria-hidden="true" />
      灯撕 · 无证据{带世代 && 行.世代 != null ? `（列停 ${行.世代}）` : ""}
    </span>
  );
}

// 世代摘要：权威源 / 列 / 灯 / 水位 / 飞行目标
export function 世代摘要块({ 摘要 }) {
  if (!摘要) return null;
  const 字段 = [
    ["权威源", 摘要.权威源],
    ["列世代", 摘要.列世代 ?? "—"],
    ["灯世代", 摘要.灯世代 ?? "—"],
    ["水位世代", 摘要.水位世代 ?? "—"],
    ["旧水位", 摘要.旧水位 ?? "—"],
  ];
  return (
    <div className="世代格">
      {字段.map(([k, v]) => (
        <span className="世代字段" key={k}>
          <em>{k}</em>
          <b>{String(v)}</b>
        </span>
      ))}
      {摘要.飞行中 ? (
        <span className="世代字段 飞">
          <em>飞行目标</em>
          <b>{摘要.飞行目标世代 ?? "?"}（数字冻结旧水位）</b>
        </span>
      ) : null}
    </div>
  );
}

// 核对点清单：每个核对点同屏展示 过/破 与错码、详情
export function 核对点清单({ 点 }) {
  if (!Array.isArray(点) || 点.length === 0) return null;
  return (
    <ul className="核对点">
      {点.map((k, i) => (
        <li key={`${k.点}-${i}`} className={k.态 === "过" ? "点过" : "点破"}>
          <span className="点态">{k.态 === "过" ? "✓" : "✕"}</span>
          <span className="点名">{k.点}</span>
          {k.码 ? <span className="点码">{k.码}</span> : null}
          {k.详情 ? <span className="点详情">{k.详情}</span> : null}
        </li>
      ))}
    </ul>
  );
}

// 单个口的世代核证卡（枚口核页同屏使用）
export function 世代口卡({ 行, on升代, 忙 }) {
  const 可升 = 行.适用 !== false && !行.飞行中;
  return (
    <div className={`世代卡 ${行.核对 === "过" ? "通" : "破"}`}>
      <div className="世代卡头">
        <div className="世代卡名">
          <b>{行.口号}</b>
          <span className="口态标">{行.口态}</span>
          <span className={行.核对 === "过" ? "徽通" : "徽破"}>
            世代核对 {行.核对}
          </span>
        </div>
        <div className="世代卡右">
          <证据灯徽 行={行} />
          {on升代 && 可升 ? (
            <button
              type="button"
              className="次 升代钮"
              disabled={!!忙}
              onClick={() => on升代(行.口号)}
              title="把描述符世代列拨高一格，并同事务重盖树旁证据灯/戳"
            >
              {忙 === 行.口号 ? "升代中…" : "升代一格"}
            </button>
          ) : null}
          {行.飞行中 ? <span className="徽破">升代飞行中·数字冻结</span> : null}
        </div>
      </div>
      <世代摘要块 摘要={行.世代摘要} />
      <核对点清单 点={行.核对点} />
    </div>
  );
}
