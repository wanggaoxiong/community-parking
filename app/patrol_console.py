"""Mobile-First Property Guard Patrol & Auto-Inspection Console (`/patrol`).

Designed for security guards and property stewards walking the yard or sitting at the gatehouse:
- Automatic Camera Yard Inspection Kanban with 3-Light Anomaly Detection (`🔴 禁停违停`, `🟡 一车占多位`, `🟠 电瓶车/杂物霸位`).
- Gate Verification Triad (`4位码/车牌` + `🎤 语音智能校准` + `📷 手机拍照` / `🖼️ 相册选图` / `📹 调已接相机一键核验`).
- Steward 1-Tap Community Share Card (`🔗 推广给业主/访客`).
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
<link rel="icon" type="image/svg+xml" href="/brand/steward-patrol-shield.svg"/>
<title>{esc(community_name)} · 物业巡逻管家工作台</title>
<style>
:root{{color-scheme:light dark;--bg:#f2f4f7;--card:#ffffff;--sub:#f8fafc;--text:#1d1d1f;--muted:#6e6e73;--line:rgba(15,23,42,0.09);--green:#059669;--amber:#d97706;--accent:#0071e3}}
@media (prefers-color-scheme: dark){{:root{{--bg:#0b0f17;--card:#161b26;--sub:#1e293b;--text:#f8fafc;--muted:#94a3b8;--line:rgba(148,163,184,0.18);--green:#10b981;--amber:#f59e0b;--accent:#38bdf8}}}}
*{{box-sizing:border-box;-webkit-tap-highlight-color:transparent}}
body{{margin:0;padding:12px 12px 40px;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC",sans-serif}}
.shell{{max-width:720px;margin:0 auto;display:flex;flex-direction:column;gap:11px}}
.card{{background:var(--card);border:0.5px solid var(--line);border-radius:18px;padding:14px;box-shadow:0 4px 18px rgba(0,0,0,0.05)}}
h1{{margin:1px 0 2px;font-size:17.5px}}
h2{{margin:0 0 8px;font-size:15px}}
.muted{{font-size:12px;color:var(--muted);margin:0}}
.btn{{min-height:44px;padding:0 14px;border-radius:11px;border:none;background:var(--accent);color:#fff;font-size:13.5px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:5px;text-decoration:none;flex-shrink:0;white-space:nowrap}}
.btn:disabled{{opacity:0.55;cursor:not-allowed}}
.btn-green{{background:var(--green)}}
.btn-ghost{{background:var(--sub);color:var(--text);border:0.5px solid var(--line);min-height:40px;font-size:12.5px}}
.inp{{min-height:44px;width:100%;padding:0 12px;border-radius:11px;border:1px solid var(--line);background:var(--sub);color:var(--text);font-size:16px}}
.row > .inp{{flex:1;min-width:0}}
.lock-bar{{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 12px;border-radius:14px;background:var(--sub);border:0.5px solid var(--line);margin-bottom:8px}}
.lock-lbl{{font-size:11.5px;font-weight:700;color:var(--muted);line-height:1.25}}
.lock-lbl em{{display:block;font-style:normal;font-size:10.5px;font-weight:500;opacity:0.8}}
.drum-stage{{position:relative;display:inline-grid;grid-template-columns:repeat(4,46px);gap:6px;height:84px;flex-shrink:0}}
.drum-lens{{position:absolute;left:-2px;right:-2px;top:28px;height:28px;border-radius:8px;background:rgba(0,113,227,0.09);border-top:1px solid rgba(0,113,227,0.32);border-bottom:1px solid rgba(0,113,227,0.32);pointer-events:none;z-index:2}}
.drum-col{{position:relative;height:84px;overflow-y:scroll;scroll-snap-type:y mandatory;scrollbar-width:none;-ms-overflow-style:none;-webkit-overflow-scrolling:touch;padding:28px 0;border-radius:10px;background:repeating-linear-gradient(180deg,transparent 0 5px,rgba(15,23,42,0.025) 5px 6px),var(--card);border:0.5px solid var(--line);box-shadow:inset 0 3px 6px rgba(0,0,0,0.07);mask-image:linear-gradient(to bottom,rgba(0,0,0,0.22) 0%,#000 32%,#000 68%,rgba(0,0,0,0.22) 100%);-webkit-mask-image:linear-gradient(to bottom,rgba(0,0,0,0.22) 0%,#000 32%,#000 68%,rgba(0,0,0,0.22) 100%)}}
.drum-col::-webkit-scrollbar{{display:none}}
.drum-item{{height:28px;scroll-snap-align:center;display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:800;color:var(--muted);font-variant-numeric:tabular-nums;user-select:none;cursor:pointer;transition:color 0.12s ease,transform 0.12s ease}}
.drum-item.is-selected{{color:var(--accent);font-size:20px;transform:scale(1.06)}}
.row{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}}
.lights{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:10px 0}}
.lbox{{padding:10px;border-radius:13px;background:var(--sub);border:1px solid var(--line);display:flex;align-items:center;gap:8px}}
.ldot{{width:11px;height:11px;border-radius:50%;flex-shrink:0}}
.l-red .ldot{{background:#ef4444;box-shadow:0 0 0 3px rgba(239,68,68,0.18)}}
.l-yel .ldot{{background:#eab308;box-shadow:0 0 0 3px rgba(234,179,8,0.2)}}
.l-org .ldot{{background:#f97316;box-shadow:0 0 0 3px rgba(249,115,22,0.2)}}
.lbox strong{{font-size:19px;font-weight:800;display:block;line-height:1.1}}
.lbox span{{font-size:11.5px;color:var(--muted)}}
.ticket{{padding:11px 12px;border-radius:13px;background:var(--sub);border:1px solid rgba(217,119,6,0.35);display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}}
.preset-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;margin-bottom:8px}}
.zone-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(145px,1fr));gap:7px;margin-top:8px}}
.zone-box{{padding:9px 11px;border-radius:11px;background:var(--sub);border:0.5px solid var(--line);display:flex;justify-content:space-between;align-items:center;font-size:12.5px}}
@media (max-width:520px){{.lights{{grid-template-columns:1fr}}}}
</style>
</head>
<body>
<div class="shell">
  <header class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
      <div style="display:flex;align-items:center;gap:10px;min-width:0;">
        <img src="/brand/steward-patrol-shield.svg" alt="" width="36" height="36" style="border-radius:9px;flex-shrink:0;"/>
        <div style="min-width:0;">
          <div style="font-size:11px;font-weight:700;color:var(--green);">物业执勤工作台 · 零原图智巡</div>
          <h1 id="pCommTitle" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(community_name)}</h1>
        </div>
      </div>
      <div class="row">
        <button id="pSharePortalBtn" type="button" class="btn btn-ghost">推广分享</button>
        <a href="/{f'w/{ws_js}/' if ws_js != 'default' else ''}" class="btn btn-ghost">全屏大图</a>
      </div>
    </div>
  </header>

  <section id="pAuthCard" class="card" hidden>
    <h2>🔐 请输入物业巡检/门岗口令</h2>
    <div class="row" style="flex-wrap:nowrap;">
      <input id="pTokInp" type="text" style="-webkit-text-security:disc;" autocomplete="off" class="inp" placeholder="输入物业巡检口令"/>
      <button id="pSaveTokBtn" type="button" class="btn">解锁</button>
    </div>
    <p id="pAuthErr" style="color:#dc2626;font-size:12.5px;margin:8px 0 0;"></p>
  </section>

  <section class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <div>
        <h2 style="margin:0;">📊 全区车位自动巡检三色看板</h2>
        <p class="muted" id="pBoardSummary">正在同步全院总余位与自动巡检状态…</p>
      </div>
      <button id="pRefreshBtn" type="button" class="btn btn-ghost">↻ 刷新</button>
    </div>
    <div class="lights">
      <div class="lbox l-red"><span class="ldot"></span><div><strong id="pRedCnt">0</strong><span>🚫 禁停区违停</span></div></div>
      <div class="lbox l-yel"><span class="ldot"></span><div><strong id="pYelCnt">0</strong><span>⚠️ 一车占多位</span></div></div>
      <div class="lbox l-org"><span class="ldot"></span><div><strong id="pOrgCnt">0</strong><span>🛵 电瓶车/杂物霸位</span></div></div>
    </div>
    <div id="pTicketsBox" style="display:flex;flex-direction:column;gap:7px;"></div>
    <div id="pZonesBox" class="zone-grid"></div>
  </section>

  <section class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <h2 style="margin:0;">🚧 门岗访客极速核验 &amp; 车牌补绑</h2>
      <span style="font-size:11px;color:var(--green);font-weight:700;">🛡️ 内存识牌即焚</span>
    </div>
    <div class="lock-bar">
      <div class="lock-lbl">拨轮验码<em>竖滑4位自动核验</em></div>
      <div id="pCodeWheels" class="drum-stage" role="group" aria-label="4位通行码竖向滚动密码锁">
        <div class="drum-lens" aria-hidden="true"></div>
        <div class="drum-col" data-wheel="0" aria-label="第1位数字"></div>
        <div class="drum-col" data-wheel="1" aria-label="第2位数字"></div>
        <div class="drum-col" data-wheel="2" aria-label="第3位数字"></div>
        <div class="drum-col" data-wheel="3" aria-label="第4位数字"></div>
      </div>
      <button id="pDrumResetBtn" type="button" class="btn btn-ghost" style="min-height:34px;padding:0 10px;" title="密码轮归零">↺</button>
    </div>
    <div class="row" style="flex-wrap:nowrap;margin-bottom:7px;">
      <input id="pGateInp" type="text" class="inp" maxlength="24" placeholder="或直接输车牌号 / 点右侧语音报码"/>
      <button id="pGateVoiceBtn" type="button" class="btn btn-ghost" aria-label="语音输入">语音</button>
      <button id="pGateVerifyBtn" type="button" class="btn">核验</button>
    </div>
    <div class="row">
      <button id="pGateSnapBtn" type="button" class="btn btn-green">📷 手机拍照</button>
      <button id="pGateAlbumBtn" type="button" class="btn btn-ghost">🖼️ 相册选图</button>
      <select id="pGateLiveCamSel" class="inp" style="flex:1;min-width:125px;"></select>
      <button id="pGateLiveCamBtn" type="button" class="btn btn-ghost">📹 调相机核验</button>
      <input id="pGateCamInp" type="file" accept="image/*" capture="environment" hidden/>
      <input id="pGateAlbumInp" type="file" accept="image/*" hidden/>
      <input id="pBindSnapInp" type="file" accept="image/*" capture="environment" hidden/>
    </div>
    <div id="pGateResult" style="margin-top:8px;"></div>
  </section>

  <section class="card">
    <h2>🚨 巡逻异常随手拍 &amp; 查访客挪车</h2>
    <div class="row" style="margin-bottom:8px;">
      <select id="pVioTypeSel" class="inp" style="flex:1;min-width:170px;">
        <option value="no_parking_violation">🚫 禁停区/消防道违停</option>
        <option value="multi_stall_straddle">⚠️ 停车不规范（一车占多位）</option>
        <option value="ebike_occupying_stall">🛵 电瓶车/杂物占机动车位</option>
      </select>
      <input id="pVioLocInp" type="text" class="inp" style="flex:1;min-width:140px;" placeholder="位置（如 3栋南侧）"/>
    </div>
    <div class="row">
      <input id="pVioPlateInp" type="text" class="inp" style="flex:1;min-width:140px;" placeholder="车牌号（可拍照识别）"/>
      <button id="pVioSnapBtn" type="button" class="btn btn-ghost">📷 拍照</button>
      <button id="pVioAlbumBtn" type="button" class="btn btn-ghost">🖼️ 选图</button>
      <input id="pVioCamInp" type="file" accept="image/*" capture="environment" hidden/>
      <input id="pVioAlbumInp" type="file" accept="image/*" hidden/>
      <button id="pVioSubmitBtn" type="button" class="btn" style="background:var(--amber);">上报待办</button>
    </div>
    <div id="pVioFeedback" class="muted" style="margin-top:8px;"></div>
  </section>

  <section class="card">
    <h2>📢 10 秒发布院内便民急事置顶广播</h2>
    <div class="preset-grid">
      <button type="button" class="btn btn-ghost js-preset" data-ttl="🌀 台风强降雨防砸车提醒：请勿停高大乔木下">🌀 台风预警</button>
      <button type="button" class="btn btn-ghost js-preset" data-ttl="🌳 今日园林修剪树枝：请留意现场安全锥引导">🌳 树木修剪</button>
      <button type="button" class="btn btn-ghost js-preset" data-ttl="🚒 消防通道清障提醒：请保持主环路畅通">🚒 消防畅通</button>
    </div>
    <div class="row" style="flex-wrap:nowrap;">
      <input id="pNoticeInp" type="text" class="inp" maxlength="60" placeholder="输入物业温馨提示（60字内）"/>
      <button id="pPubNoticeBtn" type="button" class="btn">发布</button>
    </div>
    <p id="pNoticeMsg" class="muted" style="margin-top:6px;"></p>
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

  document.getElementById("pSharePortalBtn").addEventListener("click", async () => {{
    const comm = document.getElementById("pCommTitle").textContent || "本小区";
    const u = new URL(WS !== "default" ? `/w/${{WS}}/` : "/", location.origin);
    const txt = `【${{comm}} · 实时空位伴航与访客通行】\\n打开即播离单元门最近空车位，支持车载免唤醒播报与业主生成访客码：${{u.toString()}}`;
    if (navigator.clipboard) await navigator.clipboard.writeText(txt).catch(() => {{}});
    alert("✅ 已复制小区寻位推广卡片，可直接粘贴到业主微信群！");
  }});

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
    const bd = data.inspection_board || {{}};
    const lg = bd.lights || {{}};
    document.getElementById("pBoardSummary").textContent =
      `全区共 ${{bd.total_capacity ?? 0}} 位 · 净余 ${{bd.total_effective_free ?? 0}} 位 · 在线巡检相机 ${{bd.monitored_cameras_count ?? 0}} 台`;
    document.getElementById("pRedCnt").textContent = String(lg.red_no_parking_count ?? 0);
    document.getElementById("pYelCnt").textContent = String(lg.yellow_straddle_count ?? 0);
    document.getElementById("pOrgCnt").textContent = String(lg.orange_ebike_blocked_count ?? 0);

    const camSel = document.getElementById("pGateLiveCamSel");
    const camBtn = document.getElementById("pGateLiveCamBtn");
    const cams = bd.gate_cameras || [];
    if (!cams.length) {{
      camSel.hidden = true;
      camBtn.hidden = true;
    }} else {{
      camBtn.hidden = false;
      camSel.innerHTML = cams.map((c) => `<option value="${{esc(c.camera_id)}}">📹 ${{esc(c.name)}}</option>`).join("");
      camSel.hidden = cams.length === 1;
      camBtn.textContent = cams.length === 1 ? `📹 ${{cams[0].name}}核验` : "📹 门岗相机核验";
    }}

    const tBox = document.getElementById("pTicketsBox");
    const list = data.tickets || [];
    if (!list.length) {{
      tBox.innerHTML = '<div style="padding:10px 12px;border-radius:11px;background:rgba(5,150,105,0.1);color:var(--green);font-weight:700;font-size:13px;">✅ 自动巡检全绿畅通，无违停、跨位或电瓶车霸位</div>';
    }} else {{
      tBox.innerHTML = list.map((t) => `<div class="ticket">
        <strong style="font-size:13px;">${{esc(t.summary)}}</strong>
        <button type="button" class="btn btn-green" style="min-height:36px;font-size:12.5px;" data-tid="${{esc(t.ticket_id)}}">✅ 已处置恢复</button>
      </div>`).join("");
    }}
    const zBox = document.getElementById("pZonesBox");
    zBox.innerHTML = (data.zones || []).map((z) => `<div class="zone-box">
      <span>${{esc(z.name)}}</span>
      <strong style="color:${{z.effective_free > 0 ? 'var(--green)' : 'var(--amber)'}};">余 ${{z.effective_free}}/${{z.total_capacity}}</strong>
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
    const hostBadge = p.host_verified
      ? `<span style="font-size:11.5px;color:#059669;font-weight:700;">[已核验：${{esc(p.host_display_name || "在册业主")}}]</span>`
      : `<span style="font-size:11.5px;color:#d97706;font-weight:700;">[${{esc(p.host_display_name ? "自填：" + p.host_display_name : "未核名册")}}]</span>`;
    const guideTxt = d.parking_guide?.primary ? `推荐停：${{d.parking_guide.primary.zone_name}}（余${{d.parking_guide.primary.effective_free}}位）` : "";
    if (d.admitted) {{
      box.innerHTML = `<div style="padding:11px;border-radius:11px;background:rgba(5,150,105,0.12);color:var(--green);font-weight:700;">
        ✅ 已核验放行：${{esc(p.pass_kind_label)}} · 访问 ${{esc(p.unit_name)}} ${{hostBadge}} ${{p.plate_number ? "· 车牌 " + esc(p.plate_number) : ""}}<br/>
        <span style="font-size:12px;">${{esc(guideTxt)}}</span>
      </div>`;
      return;
    }}
    pendingBindQuery = p.pass_code;
    box.innerHTML = `<div class="ticket" style="border-color:var(--green);">
      <div><strong>🎫 ${{esc(p.pass_kind_label)}} · 码 ${{esc(p.pass_code)}}</strong> · 受访 ${{esc(p.unit_name)}} ${{hostBadge}} ${{p.plate_number ? "(" + esc(p.plate_number) + ")" : "(未绑车牌)"}}</div>
      <div class="row">
        ${{!p.plate_number ? `<button type="button" class="btn" id="pSnapBindAdmitBtn">📷 拍车牌补绑放行</button>` : ""}}
        ${{!d.needs_plate_binding ? `<button type="button" class="btn btn-green" id="pDirectAdmitBtn">✅ 确认放行</button>` : ""}}
      </div>
    </div>`;
    document.getElementById("pDirectAdmitBtn")?.addEventListener("click", async (ev) => {{
      ev.currentTarget.disabled = true;
      const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ query: p.pass_code, confirm_admit: true }}) }});
      renderGateResult(await r.json());
    }});
    document.getElementById("pSnapBindAdmitBtn")?.addEventListener("click", () => document.getElementById("pBindSnapInp").click());
  }}

  const runGateVerifyQuery = async (qStr) => {{
    const q = String(qStr || "").trim();
    if (!q) return;
    document.getElementById("pGateResult").textContent = "正在核验…";
    try {{
      const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ query: q, confirm_admit: false }}) }});
      renderGateResult(await r.json());
    }} catch (_err) {{
      document.getElementById("pGateResult").innerHTML = '<div style="color:var(--amber);font-weight:700;">网络波动，请轻触「核验」重试</div>';
    }}
  }};

  document.getElementById("pGateVerifyBtn").addEventListener("click", () => {{
    runGateVerifyQuery(document.getElementById("pGateInp").value);
  }});

  // 4-Wheel Mechanical Combination Lock Drum (`["·", "0".."9"]`, 28px item pitch)
  const DRUM_SLOTS = ["·", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"];
  const ITEM_H = 28;
  const wheelCols = Array.from(document.querySelectorAll("#pCodeWheels .drum-col"));
  const wheelVals = ["·", "·", "·", "·"];
  let drumDebounce = null;
  let lastAutoCode = "";
  let programmaticSpin = false;

  const syncDrumsFromCode = (code4) => {{
    if (!/^\\d{{4}}$/.test(code4)) return;
    programmaticSpin = true;
    lastAutoCode = code4;
    wheelCols.forEach((col, wIdx) => {{
      const d = code4.charAt(wIdx);
      const slotIdx = DRUM_SLOTS.indexOf(d);
      if (slotIdx >= 0) {{
        wheelVals[wIdx] = d;
        col.scrollTo({{ top: slotIdx * ITEM_H, behavior: "smooth" }});
        col.querySelectorAll(".drum-item").forEach((it, ii) => it.classList.toggle("is-selected", ii === slotIdx));
      }}
    }});
    setTimeout(() => {{ programmaticSpin = false; }}, 420);
  }};

  wheelCols.forEach((col, wIdx) => {{
    col.innerHTML = DRUM_SLOTS.map((ch, idx) => `<div class="drum-item${{idx === 0 ? " is-selected" : ""}}" data-sidx="${{idx}}">${{ch}}</div>`).join("");
    col.addEventListener("click", (ev) => {{
      const it = ev.target.closest("[data-sidx]");
      if (!it) return;
      col.scrollTo({{ top: Number(it.getAttribute("data-sidx")) * ITEM_H, behavior: "smooth" }});
    }});
    col.addEventListener("scroll", () => {{
      const idx = Math.max(0, Math.min(DRUM_SLOTS.length - 1, Math.round(col.scrollTop / ITEM_H)));
      const nextVal = DRUM_SLOTS[idx];
      if (wheelVals[wIdx] !== nextVal) {{
        wheelVals[wIdx] = nextVal;
        if (navigator.vibrate) try {{ navigator.vibrate(6); }} catch (_) {{}}
        col.querySelectorAll(".drum-item").forEach((it, ii) => it.classList.toggle("is-selected", ii === idx));
      }}
      if (programmaticSpin) return;
      if (drumDebounce) clearTimeout(drumDebounce);
      if (wheelVals.every((v) => v !== "·")) {{
        const code4 = wheelVals.join("");
        document.getElementById("pGateInp").value = code4;
        drumDebounce = setTimeout(() => {{
          if (code4 !== lastAutoCode) {{
            lastAutoCode = code4;
            runGateVerifyQuery(code4);
          }}
        }}, 340);
      }}
    }}, {{ passive: true }});
  }});

  document.getElementById("pDrumResetBtn")?.addEventListener("click", () => {{
    programmaticSpin = true;
    lastAutoCode = "";
    document.getElementById("pGateInp").value = "";
    document.getElementById("pGateResult").innerHTML = "";
    wheelCols.forEach((col, wIdx) => {{
      wheelVals[wIdx] = "·";
      col.scrollTo({{ top: 0, behavior: "smooth" }});
      col.querySelectorAll(".drum-item").forEach((it, ii) => it.classList.toggle("is-selected", ii === 0));
    }});
    setTimeout(() => {{ programmaticSpin = false; }}, 380);
  }});
  document.getElementById("pGateInp").addEventListener("input", (ev) => {{
    const v = ev.target.value.trim();
    if (/^\\d{{4}}$/.test(v)) syncDrumsFromCode(v);
  }});
  let pSrActive = null;
  document.getElementById("pGateVoiceBtn").addEventListener("click", (ev) => {{
    const btn = ev.currentTarget;
    if (pSrActive) {{ try {{ pSrActive.stop(); }} catch(_e) {{}} return; }}
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {{ document.getElementById("pGateInp").focus(); return; }}
    const sr = new SR(); sr.lang = "zh-CN";
    pSrActive = sr;
    const resetBtn = () => {{ pSrActive = null; btn.textContent = "语音"; btn.style.background = ""; btn.style.color = ""; }};
    const wd = setTimeout(() => {{ try {{ sr.stop(); }} catch(_e) {{}} resetBtn(); }}, 12000);
    sr.onstart = () => {{ btn.textContent = "聆听中"; btn.style.background = "#d97706"; btn.style.color = "#fff"; }};
    sr.onspeechend = () => {{ try {{ sr.stop(); }} catch(_e) {{}} }};
    sr.onerror = () => {{ clearTimeout(wd); resetBtn(); }};
    sr.onend = () => {{ clearTimeout(wd); resetBtn(); }};
    sr.onresult = async (e2) => {{
      clearTimeout(wd);
      const raw = e2.results?.[0]?.[0]?.transcript || "";
      const clean = raw.replace(/[\\s·•\\-_.,，。！？、!?:：;；]+/g, "").toUpperCase();
      resetBtn();
      if (clean) {{
        document.getElementById("pGateInp").value = clean;
        const m4 = clean.match(/(\\d{{4}})/);
        if (m4) syncDrumsFromCode(m4[1]);
        runGateVerifyQuery(clean);
      }}
    }};
    sr.start();
  }});
  const handleGateImgFile = async (e) => {{
    const f = e.target.files?.[0]; e.target.value = "";
    if (!f) return;
    document.getElementById("pGateResult").textContent = "⏳ 正在内存识别车牌…";
    const b64 = await compressImageToDataUrl(f);
    const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ image_base64: b64, confirm_admit: true, method: "plate_ocr" }}) }});
    renderGateResult(await r.json());
  }};
  document.getElementById("pGateSnapBtn").addEventListener("click", () => document.getElementById("pGateCamInp").click());
  document.getElementById("pGateAlbumBtn").addEventListener("click", () => document.getElementById("pGateAlbumInp").click());
  document.getElementById("pGateCamInp").addEventListener("change", handleGateImgFile);
  document.getElementById("pGateAlbumInp").addEventListener("change", handleGateImgFile);
  document.getElementById("pGateLiveCamBtn").addEventListener("click", async () => {{
    const cid = document.getElementById("pGateLiveCamSel").value;
    if (!cid) return;
    document.getElementById("pGateResult").textContent = "⏳ 正在调取入口摄像头画面核验…";
    const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ camera_id: cid, confirm_admit: true, method: "plate_ocr" }}) }});
    renderGateResult(await r.json());
  }});
  document.getElementById("pBindSnapInp").addEventListener("change", async (e) => {{
    const f = e.target.files?.[0]; e.target.value = "";
    if (!f || !pendingBindQuery) return;
    const b64 = await compressImageToDataUrl(f);
    const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ query: pendingBindQuery, image_base64: b64, confirm_admit: true, method: "snap_bind" }}) }});
    renderGateResult(await r.json());
  }});

  const handleVioImgFile = async (e) => {{
    const f = e.target.files?.[0]; e.target.value = "";
    if (!f) return;
    const fb = document.getElementById("pVioFeedback");
    fb.textContent = "⏳ 正在识别车牌并上报…";
    const b64 = await compressImageToDataUrl(f);
    const r = await fetch("/api/patrol/report-violation" + qsWs, {{
      method: "POST", headers: hdrs(),
      body: JSON.stringify({{ violation_type: document.getElementById("pVioTypeSel").value, location_note: document.getElementById("pVioLocInp").value.trim(), image_base64: b64 }})
    }});
    const d = await r.json();
    if (d.plate_number) document.getElementById("pVioPlateInp").value = d.plate_number;
    const callHtml = d.visitor_contact?.visitor_phone ? ` · <a href="tel:${{esc(d.visitor_contact.visitor_phone)}}" style="color:var(--accent);font-weight:700;">📞 拨打访客挪车(${{esc(d.visitor_contact.unit_name)}})</a>` : "";
    fb.innerHTML = r.ok ? `✅ 已上报待办${{d.plate_number ? "（" + esc(d.plate_number) + "）" : ""}}${{callHtml}}` : `❌ ${{esc(d.error || "上报失败")}}`;
    loadPatrol();
  }};
  document.getElementById("pVioSnapBtn").addEventListener("click", () => document.getElementById("pVioCamInp").click());
  document.getElementById("pVioAlbumBtn").addEventListener("click", () => document.getElementById("pVioAlbumInp").click());
  document.getElementById("pVioCamInp").addEventListener("change", handleVioImgFile);
  document.getElementById("pVioAlbumInp").addEventListener("change", handleVioImgFile);
  document.getElementById("pVioSubmitBtn").addEventListener("click", async () => {{
    const fb = document.getElementById("pVioFeedback");
    const r = await fetch("/api/patrol/report-violation" + qsWs, {{
      method: "POST", headers: hdrs(),
      body: JSON.stringify({{ violation_type: document.getElementById("pVioTypeSel").value, location_note: document.getElementById("pVioLocInp").value.trim(), plate_number: document.getElementById("pVioPlateInp").value.trim() }})
    }});
    const d = await r.json();
    const callHtml = d.visitor_contact?.visitor_phone ? ` · <a href="tel:${{esc(d.visitor_contact.visitor_phone)}}" style="color:var(--accent);font-weight:700;">📞 拨打访客挪车(${{esc(d.visitor_contact.unit_name)}})</a>` : "";
    fb.innerHTML = r.ok ? `✅ 已上报物业待办${{callHtml}}` : `❌ ${{esc(d.error || "上报失败")}}`;
    loadPatrol();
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
    btn.disabled = true; btn.textContent = "⏳ 恢复中…";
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
    btn.disabled = true;
    try {{
      const r = await fetch("/api/patrol/emergency-notice" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ title }}) }});
      const d = await r.json();
      msg.style.color = r.ok ? "var(--green)" : "#dc2626";
      msg.textContent = r.ok ? "✅ 已置顶同步至全体业主端！" : ("❌ " + (d.error || "发布失败"));
      if (r.ok) document.getElementById("pNoticeInp").value = "";
    }} finally {{ btn.disabled = false; }}
  }});
  loadPatrol();
}})();
</script>
</body>
</html>"""
