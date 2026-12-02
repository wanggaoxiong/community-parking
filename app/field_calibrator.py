"""Mobile-First Platform Field Geo & Unit-Door Calibrator (`/field-calibrate`).

Controlled strictly by Platform Admin (`admin_token`) or a time-boxed Platform-issued
`survey_token` (`?survey=fs_...`). Never exposes cameras, credentials, ads, or stall deletion.
"""

from __future__ import annotations

import html


def render_field_calibrator_html(community_name: str, workspace_id: str = "default") -> str:
    esc = html.escape
    ws_js = esc(workspace_id or "default")
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"/>
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#F5F5F7"/>
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#0B0F17"/>
<title>{esc(community_name)} · 现场大门与单元门校准台</title>
<style>
:root{{color-scheme:light dark;--bg:#f5f5f7;--card:#ffffff;--sub:#f1f5f9;--text:#1d1d1f;--muted:#64748b;--line:rgba(15,23,42,0.09);--green:#059669;--blue:#0071e3;--amber:#d97706}}
@media (prefers-color-scheme: dark){{:root{{--bg:#0b0f17;--card:#151b26;--sub:#1e293b;--text:#f8fafc;--muted:#94a3b8;--line:rgba(148,163,184,0.18);--green:#10b981;--blue:#38bdf8;--amber:#f59e0b}}}}
*{{box-sizing:border-box;-webkit-tap-highlight-color:transparent}}
body{{margin:0;padding:12px 12px 44px;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC",sans-serif}}
.shell{{max-width:680px;margin:0 auto;display:flex;flex-direction:column;gap:11px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px;box-shadow:0 4px 18px rgba(15,23,42,0.05)}}
h1{{margin:2px 0 0;font-size:18px;letter-spacing:-0.01em}}
.eyebrow{{font-size:11.5px;font-weight:700;color:var(--blue)}}
.muted{{font-size:12px;color:var(--muted);margin:0}}
.seg{{display:grid;grid-template-columns:repeat(3,1fr);background:var(--sub);padding:3px;border-radius:11px;gap:3px}}
.seg button{{height:34px;border:none;border-radius:8px;background:transparent;color:var(--muted);font-size:12.5px;font-weight:700;cursor:pointer}}
.seg button.active{{background:var(--card);color:var(--text);box-shadow:0 1px 4px rgba(0,0,0,0.1)}}
.btn{{min-height:46px;padding:0 15px;border-radius:12px;border:none;background:var(--blue);color:#fff;font-size:14px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:6px}}
.btn:disabled{{opacity:0.55;cursor:not-allowed}}
.btn-green{{background:var(--green)}}
.btn-ghost{{background:var(--sub);color:var(--text);border:1px solid var(--line);min-height:38px;font-size:12.5px}}
.inp{{min-height:42px;width:100%;padding:0 12px;border-radius:11px;border:1px solid var(--line);background:var(--sub);color:var(--text);font-size:14px}}
.stage{{position:relative;width:100%;height:260px;border-radius:14px;overflow:hidden;background:#f8fafc;border:1px solid var(--line);touch-action:manipulation}}
@media (prefers-color-scheme: dark){{.stage{{background:#0f172a}}}}
.stage svg{{width:100%;height:100%;display:block;cursor:crosshair}}
.stage-tip{{position:absolute;top:8px;left:10px;padding:4px 10px;border-radius:999px;background:rgba(15,23,42,0.72);backdrop-filter:blur(6px);color:#fff;font-size:11px;font-weight:600;pointer-events:none}}
.node-list{{display:grid;grid-template-columns:repeat(auto-fill,minmax(145px,1fr));gap:7px;max-height:220px;overflow-y:auto;padding:2px}}
.node-chip{{padding:9px 10px;border-radius:12px;border:1.5px solid var(--line);background:var(--sub);text-align:left;cursor:pointer;display:flex;flex-direction:column;gap:3px}}
.node-chip.active{{border-color:var(--blue);background:rgba(0,113,227,0.08)}}
.node-chip strong{{font-size:13px;display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.node-chip span{{font-size:11px;color:var(--muted)}}
.node-chip.is-done span{{color:var(--green);font-weight:700}}
.row{{display:flex;gap:8px;align-items:center}}
</style>
</head>
<body>
<div class="shell">
  <header class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
      <div>
        <div class="eyebrow">📍 平台空间校准专页 · 仅校准门位与地理锚点</div>
        <h1 id="fcTitle">{esc(community_name)}</h1>
      </div>
      <span id="fcProgressPill" style="padding:4px 10px;border-radius:999px;background:var(--sub);font-size:12px;font-weight:800;">0 / 0 已实测</span>
    </div>
  </header>

  <section id="fcAuthCard" class="card" hidden>
    <strong style="font-size:14.5px;display:block;margin-bottom:8px;">🔐 请输入平台管理口令或使用限时踩点专链</strong>
    <div class="row">
      <input id="fcTokenInp" type="password" class="inp" placeholder="输入平台管理口令 (admin_token)"/>
      <button id="fcSaveTokenBtn" type="button" class="btn">进入</button>
    </div>
    <p id="fcAuthErr" style="color:#dc2626;font-size:12px;margin:6px 0 0;"></p>
  </section>

  <section id="fcMainWork" class="card" style="display:flex;flex-direction:column;gap:11px;">
    <div class="seg" id="fcKindSeg">
      <button type="button" class="active" data-filter="all">全部门位</button>
      <button type="button" data-filter="gate">🚧 小区大门</button>
      <button type="button" data-filter="unit">🚪 单元入户门</button>
    </div>

    <div id="fcNodeList" class="node-list"></div>

    <div style="padding:11px 12px;border-radius:14px;background:var(--sub);display:flex;flex-direction:column;gap:9px;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <strong id="fcSelectedTitle" style="font-size:14.5px;">请选择要校准的大门或单元门</strong>
        <span id="fcAccBadge" class="muted">等待采集</span>
      </div>

      <div class="stage">
        <svg id="fcMapSvg" viewBox="0 0 145 100" preserveAspectRatio="xMidYMid meet"></svg>
        <div class="stage-tip">👆 轻触图上道路边缘可微调该门的入户门图标位置</div>
      </div>

      <button id="fcSampleGpsBtn" type="button" class="btn btn-green" style="width:100%;">
        📍 我正站在此门口 · 2.5秒滤波采集并保存
      </button>

      <details>
        <summary style="font-size:12px;color:var(--muted);cursor:pointer;">手动输入/微调经纬度或仅保存图上门位</summary>
        <div class="row" style="margin-top:8px;">
          <input id="fcManualCoordsInp" type="text" class="inp" placeholder="纬度, 经度（可留空仅保存图上门位）"/>
          <button id="fcSaveManualBtn" type="button" class="btn btn-ghost" style="flex-shrink:0;">保存当前调整</button>
        </div>
      </details>
      <p id="fcStatusMsg" class="muted"></p>
    </div>
  </section>
</div>
<script>
(function(){{
  const WS = "{ws_js}";
  const params = new URLSearchParams(location.search);
  const surveyTok = (params.get("survey") || params.get("survey_token") || "").trim();
  const LS_ADM = "cp_admin_tok_" + WS;
  let admTok = localStorage.getItem(LS_ADM) || (params.get("admin_token") || "").trim();
  if (admTok) localStorage.setItem(LS_ADM, admTok);

  let state = {{ data: null, filter: "all", selKind: "", selId: "", draftDoorX: null, draftDoorY: null }};
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
  const apiUrl = (p) => {{
    const u = new URL(p, location.origin);
    if (WS !== "default") u.searchParams.set("ws", WS);
    if (surveyTok) u.searchParams.set("survey_token", surveyTok);
    return u.toString();
  }};
  const hdrs = () => ({{ "Content-Type": "application/json", "X-Workspace-Admin-Token": admTok, "X-Parking-Token": admTok }});

  async function loadState() {{
    const r = await fetch(apiUrl("/api/field-survey/state"), {{ headers: hdrs(), cache: "no-store" }});
    if (r.status === 401 || r.status === 403) {{
      const d = await r.json().catch(() => ({{}}));
      document.getElementById("fcAuthCard").hidden = false;
      document.getElementById("fcMainWork").style.display = "none";
      document.getElementById("fcAuthErr").textContent = d.error || "请输入平台管理口令";
      return;
    }}
    document.getElementById("fcAuthCard").hidden = true;
    document.getElementById("fcMainWork").style.display = "flex";
    const d = await r.json();
    state.data = d;
    if (d.community_name) document.getElementById("fcTitle").textContent = d.community_name;
    const allNodes = [...(d.gates || []).map((g) => ({{ ...g, _k: "gate", _id: g.gate_id }})), ...(d.units || []).map((u) => ({{ ...u, _k: "unit", _id: u.unit_id }}))];
    const doneCnt = allNodes.filter((n) => n.has_gps).length;
    document.getElementById("fcProgressPill").textContent = `${{doneCnt}} / ${{allNodes.length}} 已实测 GPS`;
    if (!state.selId && allNodes.length) {{
      state.selKind = allNodes[0]._k;
      state.selId = allNodes[0]._id;
    }}
    syncSelectionDefaults();
    renderList();
    renderMap();
  }}

  function getSelectedObj() {{
    if (!state.data) return null;
    if (state.selKind === "gate") return (state.data.gates || []).find((g) => g.gate_id === state.selId) || null;
    return (state.data.units || []).find((u) => u.unit_id === state.selId) || null;
  }}

  function syncSelectionDefaults() {{
    const obj = getSelectedObj();
    if (!obj) return;
    state.draftDoorX = state.selKind === "gate" ? obj.x : obj.door_x;
    state.draftDoorY = state.selKind === "gate" ? obj.y : obj.door_y;
    document.getElementById("fcSelectedTitle").textContent =
      (state.selKind === "gate" ? "🚧 大门：" : "🚪 单元门：") + (obj.name || obj._id);
    const cInp = document.getElementById("fcManualCoordsInp");
    cInp.value = obj.has_gps ? `${{obj.lat}}, ${{obj.lon}}` : "";
    document.getElementById("fcAccBadge").textContent = obj.has_gps ? "🟢 已存实测经纬度" : (state.data.anchor_count >= 2 ? "🔵 全局双点已推算（可门口实测精修）" : "⚪ 待现场采集");
  }}

  function renderList() {{
    const d = state.data || {{}};
    const items = [];
    if (state.filter !== "unit") (d.gates || []).forEach((g) => items.push({{ k: "gate", id: g.gate_id, title: "🚧 " + g.name, has: g.has_gps }}));
    if (state.filter !== "gate") (d.units || []).forEach((u) => items.push({{ k: "unit", id: u.unit_id, title: "🚪 " + u.name, has: u.has_gps }}));
    document.getElementById("fcNodeList").innerHTML = items.map((it) => `
      <button type="button" class="node-chip ${{it.k === state.selKind && it.id === state.selId ? "active" : ""}} ${{it.has ? "is-done" : ""}}" data-k="${{it.k}}" data-id="${{esc(it.id)}}">
        <strong>${{esc(it.title)}}</strong>
        <span>${{it.has ? "🟢 已现场实测" : (d.anchor_count >= 2 ? "🔵 自动推算就绪" : "⚪ 待门口踩点")}}</span>
      </button>`).join("");
  }}

  function renderMap() {{
    const d = state.data;
    const svg = document.getElementById("fcMapSvg");
    if (!d || !svg) return;
    const ww = Number(d.world_w || 145), wh = Number(d.world_h || 100);
    const px = (v) => +((Number(v || 0) / 100) * ww).toFixed(2);
    const py = (v) => +((Number(v || 0) / 100) * wh).toFixed(2);
    svg.setAttribute("viewBox", `0 0 ${{ww.toFixed(2)}} ${{wh.toFixed(2)}}`);
    let h = "";
    (d.roads || []).forEach((r) => {{
      const pts = (r.points || []).map(([x, y]) => `${{px(x)}},${{py(y)}}`).join(" ");
      if (pts) {{
        h += `<polyline points="${{pts}}" fill="none" stroke="rgba(30,41,59,0.22)" stroke-width="${{(r.width || 4.4) + 0.6}}" stroke-linecap="round" stroke-linejoin="round"/>`;
        h += `<polyline points="${{pts}}" fill="none" stroke="#e2e8f0" stroke-width="${{r.width || 4.4}}" stroke-linecap="round" stroke-linejoin="round"/>`;
      }}
    }});
    (d.walkways || []).forEach((w) => {{
      const pts = (w.points || []).map(([x, y]) => `${{px(x)}},${{py(y)}}`).join(" ");
      if (pts) h += `<polyline points="${{pts}}" fill="none" stroke="#0d9488" stroke-width="0.9" stroke-dasharray="1.1,1.6" stroke-linecap="round"/>`;
    }});
    (d.units || []).forEach((u) => {{
      const isSel = state.selKind === "unit" && state.selId === u.unit_id;
      const ux = px(u.map_x), uy = py(u.map_y);
      const lbl = u.unit_id.replace("-", "栋") + "单元";
      const bw = Math.max(8, lbl.length * 2.1);
      h += `<g data-pick-unit="${{esc(u.unit_id)}}" style="cursor:pointer;">
        <rect x="${{(ux - bw/2).toFixed(2)}}" y="${{(uy - 2.3).toFixed(2)}}" width="${{bw.toFixed(2)}}" height="4.6" rx="1.5" fill="${{isSel ? "#0071e3" : "#ffffff"}}" stroke="${{isSel ? "#ffffff" : "#64748b"}}" stroke-width="0.5"/>
        <text x="${{ux.toFixed(2)}}" y="${{(uy + 0.9).toFixed(2)}}" text-anchor="middle" font-size="2.5" font-weight="700" fill="${{isSel ? "#ffffff" : "#0f172a"}}">${{esc(lbl)}}</text>
      </g>`;
    }});
    (d.gates || []).forEach((g) => {{
      const isSel = state.selKind === "gate" && state.selId === g.gate_id;
      const gx = px(isSel && state.draftDoorX != null ? state.draftDoorX : g.x);
      const gy = py(isSel && state.draftDoorY != null ? state.draftDoorY : g.y);
      h += `<g data-pick-gate="${{esc(g.gate_id)}}" style="cursor:pointer;">
        <rect x="${{(gx - 7).toFixed(2)}}" y="${{(gy - 2.6).toFixed(2)}}" width="14" height="5.2" rx="2.6" fill="${{isSel ? "#059669" : "#0f172a"}}" stroke="#fff" stroke-width="0.6"/>
        <text x="${{gx.toFixed(2)}}" y="${{(gy + 0.9).toFixed(2)}}" text-anchor="middle" font-size="2.5" font-weight="700" fill="#fff">${{esc(g.name)}}</text>
      </g>`;
    }});
    if (state.selKind === "unit" && state.draftDoorX != null) {{
      const dx = px(state.draftDoorX), dy = py(state.draftDoorY);
      h += `<circle cx="${{dx.toFixed(2)}}" cy="${{dy.toFixed(2)}}" r="3.8" fill="rgba(5,150,105,0.24)"/>`;
      h += `<circle cx="${{dx.toFixed(2)}}" cy="${{dy.toFixed(2)}}" r="2.1" fill="#059669" stroke="#ffffff" stroke-width="0.7"/>`;
      h += `<text x="${{dx.toFixed(2)}}" y="${{(dy - 3.2).toFixed(2)}}" text-anchor="middle" font-size="2.9" font-weight="900" fill="#047857" style="paint-order:stroke;stroke:#fff;stroke-width:1px;">🚪入户门</text>`;
    }}
    svg.innerHTML = h;
  }}

  document.getElementById("fcKindSeg").addEventListener("click", (e) => {{
    const b = e.target.closest("[data-filter]");
    if (!b) return;
    state.filter = b.dataset.filter;
    document.querySelectorAll("#fcKindSeg button").forEach((x) => x.classList.toggle("active", x === b));
    renderList();
  }});

  document.getElementById("fcNodeList").addEventListener("click", (e) => {{
    const b = e.target.closest("[data-id]");
    if (!b) return;
    state.selKind = b.dataset.k;
    state.selId = b.dataset.id;
    syncSelectionDefaults();
    renderList();
    renderMap();
  }});

  document.getElementById("fcMapSvg").addEventListener("click", (e) => {{
    const uNode = e.target.closest("[data-pick-unit]");
    if (uNode) {{
      state.selKind = "unit"; state.selId = uNode.dataset.pickUnit;
      syncSelectionDefaults(); renderList(); renderMap();
      return;
    }}
    const gNode = e.target.closest("[data-pick-gate]");
    if (gNode) {{
      state.selKind = "gate"; state.selId = gNode.dataset.pickGate;
      syncSelectionDefaults(); renderList(); renderMap();
      return;
    }}
    const svg = document.getElementById("fcMapSvg");
    const pt = svg.createSVGPoint();
    pt.x = e.clientX; pt.y = e.clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm || !state.data) return;
    const loc = pt.matrixTransform(ctm.inverse());
    state.draftDoorX = +((loc.x / Number(state.data.world_w || 145)) * 100).toFixed(2);
    state.draftDoorY = +((loc.y / Number(state.data.world_h || 100)) * 100).toFixed(2);
    document.getElementById("fcStatusMsg").textContent = `📌 已微调图上门位至 (${{state.draftDoorX}}, ${{state.draftDoorY}})，点保存或采集GPS即可落库`;
    renderMap();
  }});

  async function saveCalibration(latVal, lonVal, accM) {{
    const msg = document.getElementById("fcStatusMsg");
    const r = await fetch(apiUrl("/api/field-survey/calibrate-node"), {{
      method: "POST",
      headers: hdrs(),
      body: JSON.stringify({{
        node_kind: state.selKind,
        node_id: state.selId,
        map_x: state.draftDoorX,
        map_y: state.draftDoorY,
        lat: latVal,
        lon: lonVal,
        accuracy_m: accM || null,
      }}),
    }});
    const d = await r.json();
    if (!r.ok || !d.ok) {{
      msg.style.color = "#dc2626";
      msg.textContent = "❌ " + (d.error || "保存失败");
      return;
    }}
    msg.style.color = "var(--green)";
    msg.textContent = `✅ 已保存「${{d.updated_label}}」校准参数（全小区当前共 ${{d.anchor_count}} 个实测地理锚点）`;
    await loadState();
  }}

  document.getElementById("fcSampleGpsBtn").addEventListener("click", () => {{
    if (!navigator.geolocation) {{
      document.getElementById("fcStatusMsg").textContent = "⚠️ 当前环境不支持浏览器定位（请使用 HTTPS 域名打开）";
      return;
    }}
    const btn = document.getElementById("fcSampleGpsBtn");
    const badge = document.getElementById("fcAccBadge");
    btn.disabled = true;
    btn.textContent = "⏳ 正在连续采样滤波 (2.5秒)…";
    const samples = [];
    const wid = navigator.geolocation.watchPosition(
      (pos) => {{
        samples.push({{ lat: pos.coords.latitude, lon: pos.coords.longitude, acc: Math.max(3, pos.coords.accuracy || 20) }});
        const bestAcc = Math.round(Math.min(...samples.map((s) => s.acc)));
        badge.textContent = `📡 实时精度 ±${{bestAcc}}m (${{samples.length}}帧)`;
      }},
      () => {{}},
      {{ enableHighAccuracy: true, maximumAge: 0, timeout: 6000 }}
    );
    setTimeout(async () => {{
      navigator.geolocation.clearWatch(wid);
      btn.disabled = false;
      btn.textContent = "📍 我正站在此门口 · 2.5秒滤波采集并保存";
      if (!samples.length) {{
        document.getElementById("fcStatusMsg").textContent = "⚠️ 未读取到手机GPS信号，请确认已在HTTPS下允许浏览器定位权限";
        return;
      }}
      // Inverse-variance (1/acc^2) weighted average after trimming worst outlier
      samples.sort((a, b) => a.acc - b.acc);
      const kept = samples.length > 2 ? samples.slice(0, samples.length - 1) : samples;
      let wSum = 0, latSum = 0, lonSum = 0;
      kept.forEach((s) => {{ const w = 1 / (s.acc * s.acc); wSum += w; latSum += s.lat * w; lonSum += s.lon * w; }});
      const finalLat = +(latSum / wSum).toFixed(6);
      const finalLon = +(lonSum / wSum).toFixed(6);
      const bestAcc = Math.round(kept[0].acc);
      document.getElementById("fcManualCoordsInp").value = `${{finalLat}}, ${{finalLon}}`;
      badge.textContent = bestAcc <= 15 ? `🟢 精度极佳 (±${{bestAcc}}m)` : (bestAcc <= 28 ? `🟡 精度良好 (±${{bestAcc}}m)` : `🟠 楼间信号偏弱 (±${{bestAcc}}m·建议退向门外空旷处再采)`);
      await saveCalibration(finalLat, finalLon, bestAcc);
    }}, 2500);
  }});

  document.getElementById("fcSaveManualBtn").addEventListener("click", async () => {{
    const raw = document.getElementById("fcManualCoordsInp").value.trim();
    let latV = null, lonV = null;
    if (raw) {{
      const p = raw.split(/[,，\\s]+/).map(Number);
      if (p.length >= 2 && Number.isFinite(p[0]) && Number.isFinite(p[1])) {{ latV = p[0]; lonV = p[1]; }}
    }}
    await saveCalibration(latV, lonV, null);
  }});

  document.getElementById("fcSaveTokenBtn").addEventListener("click", () => {{
    admTok = document.getElementById("fcTokenInp").value.trim();
    localStorage.setItem(LS_ADM, admTok);
    loadState();
  }});

  loadState();
}})();
</script>
</body>
</html>"""
