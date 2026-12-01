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
      <h2 style="margin:0;">🎫 门岗访客极速核验 / 📷 拍车牌放行</h2>
      <span style="font-size:11px;color:var(--green);font-weight:700;">内存识牌·零原图落盘</span>
    </div>
    <div class="row" style="margin-bottom:8px;">
      <input id="pGateInp" type="text" class="inp" maxlength="20" placeholder="输 4 位通行码（如 8392）或车牌号"/>
      <button id="pGateVerifyBtn" type="button" class="btn">核验</button>
    </div>
    <div class="row">
      <button id="pGateSnapBtn" type="button" class="btn btn-green" style="flex:1;">📷 拍车牌自动核验 / 补绑放行</button>
      <input id="pGateCamInp" type="file" accept="image/*" capture="environment" hidden/>
      <input id="pBindSnapInp" type="file" accept="image/*" capture="environment" hidden/>
    </div>
    <div id="pGateResult" style="margin-top:8px;"></div>
  </section>

  <section class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <h2 style="margin:0;">🚧 待清障 / 违停 / 相机巡检工单</h2>
      <button id="pRefreshBtn" type="button" class="btn btn-ghost">↻ 刷新</button>
    </div>
    <div id="pTicketsBox" style="display:flex;flex-direction:column;gap:8px;">加载中…</div>
  </section>

  <section class="card">
    <h2>🚨 随手拍违停上报 &amp; 查访客挪车电话</h2>
    <div class="row" style="margin-bottom:8px;">
      <select id="pVioTypeSel" class="inp" style="flex:1;">
        <option value="no_parking_violation">🚒 非停车区/消防通道违停</option>
        <option value="multi_stall_straddle">🚗↔️🚗 一车跨占多车位</option>
      </select>
      <input id="pVioLocInp" type="text" class="inp" style="flex:1;" placeholder="位置（如 3栋南门消防道）"/>
    </div>
    <div class="row">
      <input id="pVioPlateInp" type="text" class="inp" style="flex:1;" placeholder="车牌号（或点右侧拍照识牌）"/>
      <button id="pVioSnapBtn" type="button" class="btn btn-ghost">📷 拍违停</button>
      <input id="pVioCamInp" type="file" accept="image/*" capture="environment" hidden/>
      <button id="pVioSubmitBtn" type="button" class="btn" style="background:var(--amber);">上报通知物业</button>
    </div>
    <div id="pVioFeedback" class="muted" style="margin-top:8px;"></div>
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
      <div style="font-size:18px;font-weight:800;color:var(--green);margin:2px 0 6px;">余 ${{z.effective_free}} / ${{z.total_capacity}}</div>
      <button type="button" class="btn btn-ghost" style="width:100%;min-height:36px;font-size:12px;" data-audit-zid="${{esc(z.zone_id)}}" data-audit-cur="${{z.effective_free}}">📋 盘点校准余位</button>
    </div>`).join("");
  }}

  async function compressImageToDataUrl(file) {{
    return new Promise((resolve, reject) => {{
      const reader = new FileReader();
      reader.onerror = reject;
      reader.onload = () => {{
        const img = new Image();
        img.onerror = reject;
        img.onload = () => {{
          const maxE = 640;
          let w = img.width, h = img.height;
          if (Math.max(w, h) > maxE) {{
            const s = maxE / Math.max(w, h);
            w = Math.round(w * s); h = Math.round(h * s);
          }}
          const c = document.createElement("canvas");
          c.width = w; c.height = h;
          c.getContext("2d").drawImage(img, 0, 0, w, h);
          resolve(c.toDataURL("image/jpeg", 0.8));
        }};
        img.src = reader.result;
      }};
      reader.readAsDataURL(file);
    }});
  }}

  let pendingBindQuery = "";
  function renderGateResult(d) {{
    const box = document.getElementById("pGateResult");
    if (!d.ok) {{
      box.innerHTML = `<div style="color:#dc2626;font-weight:700;">❌ ${{esc(d.error || "核验未通过")}}</div>`;
      return;
    }}
    if (!d.matched || !d.pass) {{
      box.innerHTML = `<div style="color:var(--amber);font-weight:700;">⚠️ ${{esc(d.message || "未找到有效预约单")}}</div>`;
      return;
    }}
    const p = d.pass;
    const guideTxt = d.parking_guide?.primary ? `推荐停：${{d.parking_guide.primary.zone_name}}（余${{d.parking_guide.primary.effective_free}}位）` : "";
    if (d.admitted) {{
      box.innerHTML = `<div style="padding:12px;border-radius:12px;background:rgba(5,150,105,0.12);color:var(--green);font-weight:700;">
        ✅ 已核验放行：${{esc(p.pass_kind_label)}} · 访问 ${{esc(p.unit_name)}} ${{p.plate_number ? "· 车牌 " + esc(p.plate_number) : ""}}<br/>
        <span style="font-size:12px;">${{esc(guideTxt)}}</span>
      </div>`;
      return;
    }}
    pendingBindQuery = p.pass_code;
    box.innerHTML = `<div class="ticket" style="border-color:var(--green);">
      <div><strong>🎫 ${{esc(p.pass_kind_label)}} · 通行码 ${{esc(p.pass_code)}}</strong></div>
      <div style="font-size:13px;">受访：<strong>${{esc(p.unit_name)}}</strong> · ${{p.plate_number ? "已绑车牌 <strong>" + esc(p.plate_number) + "</strong>" : "⚠️ 尚未绑车牌"}}</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        ${{!p.plate_number ? `<button type="button" class="btn" id="pSnapBindAdmitBtn" style="flex:1;">📷 顺手拍车牌补绑放行</button>` : ""}}
        ${{!d.needs_plate_binding ? `<button type="button" class="btn btn-green" id="pDirectAdmitBtn" style="flex:1;">✅ 确认核验放行</button>` : ""}}
      </div>
    </div>`;
    document.getElementById("pDirectAdmitBtn")?.addEventListener("click", async (ev) => {{
      ev.currentTarget.disabled = true;
      const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ query: p.pass_code, confirm_admit: true }}) }});
      renderGateResult(await r.json());
    }});
    document.getElementById("pSnapBindAdmitBtn")?.addEventListener("click", () => document.getElementById("pBindSnapInp").click());
  }}

  document.getElementById("pGateVerifyBtn").addEventListener("click", async () => {{
    const q = document.getElementById("pGateInp").value.trim();
    if (!q) return;
    const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ query: q, confirm_admit: false }}) }});
    renderGateResult(await r.json());
  }});
  document.getElementById("pGateSnapBtn").addEventListener("click", () => document.getElementById("pGateCamInp").click());
  document.getElementById("pGateCamInp").addEventListener("change", async (e) => {{
    const f = e.target.files?.[0]; e.target.value = "";
    if (!f) return;
    const box = document.getElementById("pGateResult");
    box.textContent = "⏳ 正在内存识别车牌…";
    const b64 = await compressImageToDataUrl(f);
    const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ image_base64: b64, confirm_admit: true, method: "plate_ocr" }}) }});
    renderGateResult(await r.json());
  }});
  document.getElementById("pBindSnapInp").addEventListener("change", async (e) => {{
    const f = e.target.files?.[0]; e.target.value = "";
    if (!f || !pendingBindQuery) return;
    const b64 = await compressImageToDataUrl(f);
    const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ query: pendingBindQuery, image_base64: b64, confirm_admit: true, method: "snap_bind" }}) }});
    renderGateResult(await r.json());
  }});

  document.getElementById("pVioSnapBtn").addEventListener("click", () => document.getElementById("pVioCamInp").click());
  document.getElementById("pVioCamInp").addEventListener("change", async (e) => {{
    const f = e.target.files?.[0]; e.target.value = "";
    if (!f) return;
    const fb = document.getElementById("pVioFeedback");
    fb.textContent = "⏳ 正在识别违停车牌并上报…";
    const b64 = await compressImageToDataUrl(f);
    const r = await fetch("/api/patrol/report-violation" + qsWs, {{
      method: "POST", headers: hdrs(),
      body: JSON.stringify({{ violation_type: document.getElementById("pVioTypeSel").value, location_note: document.getElementById("pVioLocInp").value.trim(), image_base64: b64 }})
    }});
    const d = await r.json();
    if (d.plate_number) document.getElementById("pVioPlateInp").value = d.plate_number;
    const callHtml = d.visitor_contact?.visitor_phone ? ` · <a href="tel:${{esc(d.visitor_contact.visitor_phone)}}" style="color:var(--accent);font-weight:700;">📞 拨打访客挪车(${{esc(d.visitor_contact.unit_name)}})</a>` : "";
    fb.innerHTML = r.ok ? `✅ 已上报物业待办${{d.plate_number ? "（车牌 " + esc(d.plate_number) + "）" : ""}}${{callHtml}}` : `❌ ${{esc(d.error || "上报失败")}}`;
    loadPatrol();
  }});
  document.getElementById("pVioSubmitBtn").addEventListener("click", async () => {{
    const fb = document.getElementById("pVioFeedback");
    const r = await fetch("/api/patrol/report-violation" + qsWs, {{
      method: "POST", headers: hdrs(),
      body: JSON.stringify({{ violation_type: document.getElementById("pVioTypeSel").value, location_note: document.getElementById("pVioLocInp").value.trim(), plate_number: document.getElementById("pVioPlateInp").value.trim() }})
    }});
    const d = await r.json();
    const callHtml = d.visitor_contact?.visitor_phone ? ` · <a href="tel:${{esc(d.visitor_contact.visitor_phone)}}" style="color:var(--accent);font-weight:700;">📞 拨打访客挪车(${{esc(d.visitor_contact.unit_name)}})</a>` : "";
    fb.innerHTML = r.ok ? `✅ 已上报物业并推送告警${{callHtml}}` : `❌ ${{esc(d.error || "上报失败")}}`;
    loadPatrol();
  }});
  document.getElementById("pZonesBox").addEventListener("click", async (e) => {{
    const b = e.target.closest("[data-audit-zid]");
    if (!b) return;
    const raw = window.prompt("请输入现场实际空闲车位数：", b.dataset.auditCur || "0");
    if (raw === null) return;
    const cnt = Math.max(0, parseInt(raw, 10) || 0);
    await fetch("/api/patrol/spot-audit" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ zone_id: b.dataset.auditZid, free_count: cnt }}) }});
    await loadPatrol();
  }});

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
