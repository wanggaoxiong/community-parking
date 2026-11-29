"""Mobile-First Property Guard Patrol Console (`/patrol`).

Designed for security guards and property stewards walking the yard with a phone or iPad:
- Large `>=48px` touch targets, automatic light/dark mode, zero desktop complexity.
- Scoped strictly to `patrol_token` (or `admin_token`): 1-tap clearance ticket resolution
  and 10-second `PUBLIC` emergency notice publishing (never exposes `/api/reset` or DB deletion).
"""

from __future__ import annotations

import html


def render_patrol_guard_html(community_name: str, workspace_id: str = "default") -> str:
    esc = html.escape
    ws_js = esc(workspace_id or "default")
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"/>
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#F2F4F7"/>
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#0B0F17"/>
<title>{esc(community_name)} · 物业巡逻管家工作台</title>
<style>
:root{{color-scheme:light dark;--bg:#f2f4f7;--card:#ffffff;--sub:#f8fafc;--text:#1d1d1f;--muted:#6e6e73;--line:rgba(15,23,42,0.09);--green:#059669;--amber:#d97706;--accent:#0071e3}}
@media (prefers-color-scheme: dark){{:root{{--bg:#0b0f17;--card:#161b26;--sub:#1e293b;--text:#f8fafc;--muted:#94a3b8;--line:rgba(148,163,184,0.18);--green:#10b981;--amber:#f59e0b;--accent:#38bdf8}}}}
*{{box-sizing:border-box;-webkit-tap-highlight-color:transparent}}
body{{margin:0;padding:14px 14px 40px;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC",sans-serif}}
.shell{{max-width:680px;margin:0 auto;display:flex;flex-direction:column;gap:12px}}
.card{{background:var(--card);border:0.5px solid var(--line);border-radius:18px;padding:16px;box-shadow:0 4px 18px rgba(0,0,0,0.05)}}
h1{{margin:2px 0 4px;font-size:19px}}
h2{{margin:0 0 10px;font-size:15.5px}}
.muted{{font-size:12.5px;color:var(--muted);margin:0}}
.btn{{min-height:48px;padding:0 16px;border-radius:12px;border:none;background:var(--accent);color:#fff;font-size:14.5px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:6px}}
.btn:disabled{{opacity:0.55;cursor:not-allowed}}
.btn-green{{background:var(--green)}}
.btn-ghost{{background:var(--sub);color:var(--text);border:0.5px solid var(--line);min-height:44px;font-size:13px}}
.inp{{min-height:48px;width:100%;padding:0 14px;border-radius:12px;border:1px solid var(--line);background:var(--sub);color:var(--text);font-size:15px}}
.row{{display:flex;gap:8px;align-items:center}}
.ticket{{padding:12px;border-radius:14px;background:var(--sub);border:1px solid rgba(217,119,6,0.35);display:flex;flex-direction:column;gap:8px}}
.preset-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px;margin-bottom:10px}}
.zone-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}}
.zone-box{{padding:10px 12px;border-radius:12px;background:var(--sub);border:0.5px solid var(--line)}}
</style>
</head>
<body>
<div class="shell">
  <header class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
      <div>
        <div style="font-size:11.5px;font-weight:700;color:var(--green);">🛡️ 物业一线巡检 · 零复杂菜单</div>
        <h1 id="pCommTitle">{esc(community_name)}</h1>
      </div>
      <a href="/{f'w/{ws_js}/' if ws_js != 'default' else ''}" class="btn btn-ghost">🗺️ 车主图</a>
    </div>
  </header>

  <section id="pAuthCard" class="card" hidden>
    <h2>🔐 请输入巡逻/管理口令</h2>
    <div class="row">
      <input id="pTokInp" type="text" style="-webkit-text-security:disc;" autocomplete="off" class="inp" placeholder="输入物业巡检口令"/>
      <button id="pSaveTokBtn" type="button" class="btn">进入</button>
    </div>
    <p id="pAuthErr" style="color:#dc2626;font-size:12.5px;margin:8px 0 0;"></p>
  </section>

  <section class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <h2 style="margin:0;">🚧 待清障 / 相机扶正工单</h2>
      <button id="pRefreshBtn" type="button" class="btn btn-ghost">↻ 刷新</button>
    </div>
    <div id="pTicketsBox" style="display:flex;flex-direction:column;gap:8px;">加载中…</div>
  </section>

  <section class="card">
    <h2>📢 10 秒发布院内应急公益通知</h2>
    <p class="muted" style="margin-bottom:10px;">点选预设或输入通知，立即置顶展示在全体业主看图端（零商业打扰）：</p>
    <div class="preset-grid">
      <button type="button" class="btn btn-ghost js-preset" data-ttl="🌀 台风强降雨防砸车提醒：请勿停高大乔木下">🌀 台风预警</button>
      <button type="button" class="btn btn-ghost js-preset" data-ttl="🌳 今日园林修剪树枝：请留意现场安全锥引导">🌳 树木修剪</button>
      <button type="button" class="btn btn-ghost js-preset" data-ttl="🚒 消防通道临时清障演练：请保持主环路畅通">🚒 消防清障</button>
    </div>
    <div class="row" style="flex-direction:column;align-items:stretch;">
      <input id="pNoticeInp" type="text" class="inp" maxlength="60" placeholder="输入简短物业温馨提示（60字以内）"/>
      <button id="pPubNoticeBtn" type="button" class="btn">📢 立即发布置顶公益通知</button>
    </div>
    <p id="pNoticeMsg" class="muted" style="margin-top:8px;"></p>
  </section>

  <section class="card">
    <h2>📊 各片区实时空位巡览</h2>
    <div id="pZonesBox" class="zone-grid"></div>
  </section>
</div>
<script>
(function(){{
  const WS = "{ws_js}";
  const LS_K = "cp_patrol_tok_" + WS;
  let tok = localStorage.getItem(LS_K) || new URLSearchParams(location.search).get("token") || "";
  if (tok) localStorage.setItem(LS_K, tok);
  const qsWs = WS !== "default" ? "?ws=" + encodeURIComponent(WS) : "";
  const hdrs = () => ({{ "Content-Type": "application/json", "X-Workspace-Admin-Token": tok, "X-Parking-Token": tok }});
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));

  async function loadPatrol() {{
    const r = await fetch("/api/patrol/overview" + qsWs, {{ headers: hdrs() }});
    if (r.status === 401 || r.status === 429) {{
      const d = await r.json().catch(() => ({{}}));
      document.getElementById("pAuthCard").hidden = false;
      document.getElementById("pAuthErr").textContent = tok ? (d.error || "❌ 口令不正确，请核对") : "";
      return;
    }}
    document.getElementById("pAuthCard").hidden = true;
    const data = await r.json();
    const tBox = document.getElementById("pTicketsBox");
    const list = data.tickets || [];
    if (!list.length) {{
      tBox.innerHTML = '<div style="padding:12px;border-radius:12px;background:rgba(5,150,105,0.1);color:var(--green);font-weight:700;">✅ 当前院内畅通，无占道或偏移待办工单</div>';
    }} else {{
      tBox.innerHTML = list.map((t) => `<div class="ticket">
        <strong>⚠️ ${{esc(t.summary)}}</strong>
        <button type="button" class="btn btn-green" data-tid="${{esc(t.ticket_id)}}">${{t.ticket_type === "camera_drifted" ? "🔧 已扶正相机支架 · 恢复推荐" : "✅ 已移走占道物 · 恢复空闲车位"}}</button>
      </div>`).join("");
    }}
    const zBox = document.getElementById("pZonesBox");
    zBox.innerHTML = (data.zones || []).map((z) => `<div class="zone-box">
      <div style="font-size:12.5px;font-weight:700;">${{esc(z.name)}}</div>
      <div style="font-size:18px;font-weight:800;color:var(--green);margin-top:2px;">余 ${{z.effective_free}} / ${{z.total_capacity}}</div>
    </div>`).join("");
  }}

  document.getElementById("pSaveTokBtn").addEventListener("click", async (e) => {{
    const b = e.currentTarget; b.disabled = true;
    tok = document.getElementById("pTokInp").value.trim();
    localStorage.setItem(LS_K, tok);
    try {{ await loadPatrol(); }} finally {{ b.disabled = false; }}
  }});
  document.getElementById("pRefreshBtn").addEventListener("click", loadPatrol);
  document.getElementById("pTicketsBox").addEventListener("click", async (e) => {{
    const btn = e.target.closest("[data-tid]");
    if (!btn) return;
    btn.disabled = true; btn.textContent = "⏳ 正在核销恢复…";
    try {{
      await fetch("/api/patrol/resolve" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ ticket_id: btn.dataset.tid }}) }});
      await loadPatrol();
    }} finally {{ btn.disabled = false; }}
  }});
  document.querySelectorAll(".js-preset").forEach((b) => b.addEventListener("click", () => {{
    document.getElementById("pNoticeInp").value = b.dataset.ttl || "";
  }}));
  document.getElementById("pPubNoticeBtn").addEventListener("click", async (e) => {{
    const btn = e.currentTarget;
    const title = document.getElementById("pNoticeInp").value.trim();
    const msg = document.getElementById("pNoticeMsg");
    if (!title) {{ msg.textContent = "⚠️ 请先点选预设或输入提示内容"; return; }}
    btn.disabled = true; btn.textContent = "⏳ 发布中…";
    try {{
      const r = await fetch("/api/patrol/emergency-notice" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ title }}) }});
      const d = await r.json();
      msg.style.color = r.ok ? "var(--green)" : "#dc2626";
      msg.textContent = r.ok ? "✅ 已置顶同步至全体业主寻位端！" : ("❌ " + (d.error || "发布失败"));
      if (r.ok) document.getElementById("pNoticeInp").value = "";
    }} finally {{ btn.disabled = false; btn.textContent = "📢 立即发布置顶公益通知"; }}
  }});
  loadPatrol();
}})();
</script>
</body>
</html>"""
