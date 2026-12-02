async function 读错误(r) {
  const t = await r.text();
  let data = null;
  try {
    data = t ? JSON.parse(t) : null;
  } catch {
    data = t;
  }
  const detail = data && data.detail;
  if (detail && typeof detail === "object") {
    // 世代钉等模块的结构化错码：{错码, 消息}
    const 码 = detail.错码 || detail.code || "";
    const 消息 = detail.消息 || detail.message || JSON.stringify(detail);
    return new Error(码 ? `[${码}] ${消息}` : String(消息));
  }
  const msg = (typeof detail === "string" && detail) || t || r.statusText;
  return new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
}

export async function get(path) {
  const r = await fetch(path);
  if (!r.ok) throw await 读错误(r);
  return r.json();
}

export async function post(path, body = {}) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw await 读错误(r);
  const t = await r.text();
  try {
    return t ? JSON.parse(t) : null;
  } catch {
    return t;
  }
}
