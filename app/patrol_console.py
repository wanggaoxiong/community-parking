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
:root{{color-scheme:light dark;--bg:#f2f4f7;--card:#ffffff;--sub:#f5f7fa;--text:#1d1d1f;--muted:#6e6e73;--line:rgba(15,23,42,0.09);--green:#059669;--amber:#d97706;--accent:#0071e3}}
@media (prefers-color-scheme: dark){{:root{{--bg:#0b0f17;--card:#161b26;--sub:#1e293b;--text:#f8fafc;--muted:#94a3b8;--line:rgba(148,163,184,0.18);--green:#10b981;--amber:#f59e0b;--accent:#38bdf8}}}}
[hidden]{{display:none !important}}
*{{box-sizing:border-box;-webkit-tap-highlight-color:transparent}}
body{{margin:0;padding:12px 12px 40px;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC",sans-serif}}
.shell{{max-width:720px;margin:0 auto;display:flex;flex-direction:column;gap:10px}}
.card{{background:var(--card);border:0.5px solid var(--line);border-radius:18px;padding:13px 14px;box-shadow:0 2px 14px rgba(15,23,42,0.04)}}
h1{{margin:1px 0 0;font-size:17px;letter-spacing:-0.015em}}
.muted{{font-size:12px;color:var(--muted);margin:0}}
.btn{{min-height:42px;padding:0 13px;border-radius:11px;border:none;background:var(--accent);color:#fff;font-size:13px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:5px;text-decoration:none;flex-shrink:0;white-space:nowrap;transition:transform 0.1s ease,opacity 0.15s ease}}
.btn:active{{transform:scale(0.97)}}
.btn:disabled{{opacity:0.55;cursor:not-allowed}}
.btn-green{{background:var(--green)}}
.btn-ghost{{background:var(--sub);color:var(--text);border:0.5px solid var(--line);min-height:38px;font-size:12.5px;font-weight:650}}
.btn-icon{{min-width:38px;padding:0 10px}}
.inp{{min-height:42px;width:100%;padding:0 12px;border-radius:11px;border:1px solid var(--line);background:var(--sub);color:var(--text);font-size:16px}}
.row > .inp{{flex:1;min-width:0}}
/* Independent Collapsible Bento Section Cards */
.fold-head{{display:flex;align-items:center;justify-content:space-between;gap:8px;cursor:pointer;user-select:none}}
.fold-title-wrap{{display:flex;align-items:center;gap:8px;min-width:0}}
.fold-ic{{width:28px;height:28px;border-radius:8px;background:var(--sub);color:var(--text);display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;border:0.5px solid var(--line)}}
.fold-head h2{{margin:0;font-size:14.5px;font-weight:750;letter-spacing:-0.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.fold-right{{display:inline-flex;align-items:center;gap:7px;flex-shrink:0}}
.fold-pill{{padding:2.5px 8px;border-radius:999px;background:var(--sub);border:0.5px solid var(--line);font-size:11px;font-weight:650;color:var(--muted);white-space:nowrap}}
.fold-pill.is-ok{{background:rgba(5,150,105,0.1);color:var(--green);border-color:rgba(5,150,105,0.22)}}
.fold-pill.is-warn{{background:rgba(217,119,6,0.12);color:var(--amber);border-color:rgba(217,119,6,0.26)}}
.fold-chev{{color:var(--muted);transition:transform 0.18s ease;display:inline-flex}}
.fold-card.is-folded .fold-chev{{transform:rotate(-90deg)}}
.fold-body{{margin-top:11px;padding-top:11px;border-top:0.5px solid var(--line)}}
.fold-card.is-folded .fold-body{{display:none}}
.sub-fold{{margin-top:8px;padding:7px 10px;border-radius:11px;background:var(--sub);border:0.5px solid var(--line);font-size:12px}}
.sub-fold summary{{cursor:pointer;color:var(--muted);font-weight:600;list-style:none;display:flex;align-items:center;justify-content:space-between}}
.sub-fold summary::-webkit-details-marker{{display:none}}
/* 4-Wheel Mechanical Combination Lock Drum */
.lock-bar{{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 12px;border-radius:14px;background:var(--sub);border:0.5px solid var(--line);margin-bottom:8px}}
.lock-lbl{{font-size:11.5px;font-weight:700;color:var(--muted);line-height:1.3}}
.lock-lbl em{{display:block;font-style:normal;font-size:10.5px;font-weight:500;opacity:0.8}}
.drum-stage{{position:relative;display:inline-grid;grid-template-columns:repeat(4,46px);gap:6px;height:84px;flex-shrink:0}}
.drum-lens{{position:absolute;left:-2px;right:-2px;top:28px;height:28px;border-radius:8px;background:rgba(0,113,227,0.09);border-top:1px solid rgba(0,113,227,0.32);border-bottom:1px solid rgba(0,113,227,0.32);pointer-events:none;z-index:2}}
.drum-col{{position:relative;height:84px;overflow-y:scroll;scroll-snap-type:y mandatory;scrollbar-width:none;-ms-overflow-style:none;-webkit-overflow-scrolling:touch;padding:28px 0;border-radius:10px;background:repeating-linear-gradient(180deg,transparent 0 5px,rgba(15,23,42,0.028) 5px 6px),var(--card);border:0.5px solid var(--line);box-shadow:inset 0 3px 6px rgba(0,0,0,0.07);mask-image:linear-gradient(to bottom,rgba(0,0,0,0.22) 0%,#000 32%,#000 68%,rgba(0,0,0,0.22) 100%);-webkit-mask-image:linear-gradient(to bottom,rgba(0,0,0,0.22) 0%,#000 32%,#000 68%,rgba(0,0,0,0.22) 100%)}}
.drum-col::-webkit-scrollbar{{display:none}}
.drum-item{{height:28px;scroll-snap-align:center;display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:800;color:var(--muted);font-variant-numeric:tabular-nums;user-select:none;cursor:pointer;transition:color 0.12s ease,transform 0.12s ease}}
.drum-item.is-selected{{color:var(--accent);font-size:20px;transform:scale(1.06)}}
.row{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}}
.lights{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:8px 0}}
.lbox{{padding:9px 10px;border-radius:12px;background:var(--sub);border:0.5px solid var(--line);display:flex;align-items:center;gap:8px}}
.ldot{{width:10px;height:10px;border-radius:50%;flex-shrink:0}}
.l-red .ldot{{background:#ef4444;box-shadow:0 0 0 3px rgba(239,68,68,0.16)}}
.l-yel .ldot{{background:#eab308;box-shadow:0 0 0 3px rgba(234,179,8,0.18)}}
.l-org .ldot{{background:#f97316;box-shadow:0 0 0 3px rgba(249,115,22,0.18)}}
.lbox strong{{font-size:18px;font-weight:800;display:block;line-height:1.1;font-variant-numeric:tabular-nums}}
.lbox span{{font-size:11.5px;color:var(--muted)}}
.ticket{{padding:10px 12px;border-radius:12px;background:var(--sub);border:1px solid rgba(217,119,6,0.32);display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}}
.preset-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:7px;margin-bottom:8px}}
.zone-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(145px,1fr));gap:7px;margin-top:8px}}
.zone-box{{padding:8px 10px;border-radius:10px;background:var(--sub);border:0.5px solid var(--line);display:flex;justify-content:space-between;align-items:center;font-size:12px}}
/* Apple iOS Action Sheet & Live Camera Viewfinder */
.act-overlay{{position:fixed;inset:0;z-index:900;background:rgba(15,23,42,0.42);backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);display:flex;align-items:flex-end;justify-content:center;padding:12px 12px max(14px,env(safe-area-inset-bottom))}}
.act-sheet{{width:100%;max-width:420px;display:flex;flex-direction:column;gap:8px}}
.act-group{{background:var(--card);border-radius:16px;overflow:hidden;border:0.5px solid var(--line);box-shadow:0 12px 32px rgba(0,0,0,0.18)}}
.act-hint{{padding:10px 14px 8px;font-size:11.5px;color:var(--muted);text-align:center;border-bottom:0.5px solid var(--line)}}
.act-item{{width:100%;height:50px;border:none;background:transparent;color:var(--accent);font-size:16px;font-weight:650;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:8px}}
.act-item + .act-item{{border-top:0.5px solid var(--line)}}
.act-item:active{{background:var(--sub)}}
.act-cancel{{width:100%;height:50px;border:0.5px solid var(--line);border-radius:16px;background:var(--card);color:var(--text);font-size:16px;font-weight:750;cursor:pointer;box-shadow:0 8px 24px rgba(0,0,0,0.14)}}
.cam-sheet{{width:100%;max-width:460px;background:var(--card);border-radius:20px;padding:14px;border:0.5px solid var(--line);display:flex;flex-direction:column;gap:10px}}
.cam-box{{position:relative;width:100%;aspect-ratio:16/10;background:#000;border-radius:14px;overflow:hidden}}
.cam-box video{{width:100%;height:100%;object-fit:cover;display:block}}
@media (max-width:520px){{.lights{{grid-template-columns:1fr}}}}
</style>
</head>
<body>
<div class="shell">
  <header class="card" style="padding:11px 13px;">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
      <div style="display:flex;align-items:center;gap:9px;min-width:0;">
        <img src="/brand/steward-patrol-shield.svg" alt="" width="34" height="34" style="border-radius:9px;flex-shrink:0;"/>
        <div style="min-width:0;">
          <div style="font-size:10.5px;font-weight:700;color:var(--green);">物业巡逻管家工作台 · 零原图智巡</div>
          <h1 id="pCommTitle" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(community_name)}</h1>
        </div>
      </div>
      <div class="row" style="gap:6px;">
        <button id="pSoundToggleBtn" type="button" class="btn btn-ghost btn-icon" aria-pressed="true" title="开关拨轮齿轮咔嗒音效">音效</button>
        <button id="pSharePortalBtn" type="button" class="btn btn-ghost">分享</button>
        <a href="/{f'w/{ws_js}/' if ws_js != 'default' else ''}" class="btn btn-ghost">大图</a>
      </div>
    </div>
  </header>

  <section id="pAuthCard" class="card" hidden>
    <h2 style="margin:0 0 8px;font-size:14.5px;">请输入物业巡检/门岗口令</h2>
    <div class="row" style="flex-wrap:nowrap;">
      <input id="pTokInp" type="text" style="-webkit-text-security:disc;" autocomplete="off" class="inp" placeholder="输入物业巡检口令"/>
      <button id="pSaveTokBtn" type="button" class="btn">解锁</button>
    </div>
    <p id="pAuthErr" style="color:#dc2626;font-size:12.5px;margin:8px 0 0;"></p>
  </section>

  <!-- 独立折叠区 1：全区车位自动巡检三色看板 -->
  <section class="card fold-card" data-fold-id="kanban">
    <div class="fold-head" data-fold-toggle="kanban" role="button" tabindex="0" aria-expanded="true">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M3 12.5V8M8 12.5V3.5M13 12.5V6"/></svg>
        </span>
        <h2>全区车位自动巡检看板</h2>
      </div>
      <div class="fold-right">
        <span id="pKanbanFoldPill" class="fold-pill">同步中…</span>
        <button id="pRefreshBtn" type="button" class="btn btn-ghost btn-icon" style="min-height:30px;padding:0 8px;" title="立即刷新">↻</button>
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <p class="muted" id="pBoardSummary" style="margin-bottom:6px;">正在同步全院总余位与自动巡检状态…</p>
      <div class="lights">
        <div class="lbox l-red"><span class="ldot"></span><div><strong id="pRedCnt">0</strong><span>禁停区违停</span></div></div>
        <div class="lbox l-yel"><span class="ldot"></span><div><strong id="pYelCnt">0</strong><span>一车占多位</span></div></div>
        <div class="lbox l-org"><span class="ldot"></span><div><strong id="pOrgCnt">0</strong><span>电瓶车/杂物霸位</span></div></div>
      </div>
      <div id="pTicketsBox" style="display:flex;flex-direction:column;gap:7px;"></div>
      <div id="pZonesBox" class="zone-grid"></div>
    </div>
  </section>

  <!-- 独立折叠区 2：门岗访客极速核验 & 车牌补绑 -->
  <section class="card fold-card" data-fold-id="gate">
    <div class="fold-head" data-fold-toggle="gate" role="button" tabindex="0" aria-expanded="true">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="2.2" y="3.5" width="11.6" height="9" rx="1.8"/><path d="M5.5 8l1.8 1.8 3.4-3.6"/></svg>
        </span>
        <h2>门岗访客核验与识牌放行</h2>
      </div>
      <div class="fold-right">
        <span class="fold-pill is-ok">内存识牌即焚</span>
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <div class="lock-bar">
        <div class="lock-lbl">拨轮验码<em>竖滑4位咔嗒即验</em></div>
        <div id="pCodeWheels" class="drum-stage" role="group" aria-label="4位通行码竖向滚动密码锁">
          <div class="drum-lens" aria-hidden="true"></div>
          <div class="drum-col" data-wheel="0" aria-label="第1位数字"></div>
          <div class="drum-col" data-wheel="1" aria-label="第2位数字"></div>
          <div class="drum-col" data-wheel="2" aria-label="第3位数字"></div>
          <div class="drum-col" data-wheel="3" aria-label="第4位数字"></div>
        </div>
        <button id="pDrumResetBtn" type="button" class="btn btn-ghost" style="min-height:34px;padding:0 10px;" title="密码轮归零">↺</button>
      </div>
      <div class="row" style="flex-wrap:nowrap;">
        <button id="pGateImgBtn" type="button" class="btn btn-green" title="一键调起手机拍照或从相册选图识别车牌">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.2 5.2h2.1l1.1-1.6h5.2l1.1 1.6h2.1a1.2 1.2 0 0 1 1.2 1.2v5.8a1.2 1.2 0 0 1-1.2 1.2H2.2A1.2 1.2 0 0 1 1 12.2V6.4a1.2 1.2 0 0 1 1.2-1.2Z"/><circle cx="8" cy="9.1" r="2.2"/></svg>
          <span>拍牌/选图</span>
        </button>
        <input id="pGateInp" type="text" class="inp" maxlength="24" placeholder="输车牌或语音报码"/>
        <button id="pGateVoiceBtn" type="button" class="btn btn-ghost" aria-label="语音输入">语音</button>
        <button id="pGateVerifyBtn" type="button" class="btn">核验</button>
        <input id="pGateCamInp" type="file" accept="image/*" capture="environment" hidden/>
        <input id="pGateAlbumInp" type="file" accept="image/*" hidden/>
        <input id="pBindCamInp" type="file" accept="image/*" capture="environment" hidden/>
        <input id="pBindAlbumInp" type="file" accept="image/*" hidden/>
      </div>
      <details id="pGateCamDetails" class="sub-fold" hidden>
        <summary><span>调取固定道闸相机抓拍核验（设备可选）</span><span>▾</span></summary>
        <div class="row" style="margin-top:7px;flex-wrap:nowrap;">
          <select id="pGateLiveCamSel" class="inp" style="min-height:36px;font-size:14px;"></select>
          <button id="pGateLiveCamBtn" type="button" class="btn btn-ghost" style="min-height:36px;">抓拍核验</button>
        </div>
      </details>
      <div id="pGateResult" style="margin-top:8px;"></div>
    </div>
  </section>

  <!-- 独立折叠区 3：巡逻异常随手拍 & 查访客挪车 -->
  <section class="card fold-card" data-fold-id="vio">
    <div class="fold-head" data-fold-toggle="vio" role="button" tabindex="0" aria-expanded="true">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2.2 14.2 13H1.8L8 2.2Z"/><path d="M8 6.4v3.2M8 11.4h.01"/></svg>
        </span>
        <h2>巡逻违停上报与查挪车</h2>
      </div>
      <div class="fold-right">
        <span class="fold-pill">随手拍</span>
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <div class="row" style="margin-bottom:8px;">
        <select id="pVioTypeSel" class="inp" style="flex:1;min-width:170px;">
          <option value="no_parking_violation">禁停区 / 消防道违停</option>
          <option value="multi_stall_straddle">停车不规范（一车占多位）</option>
          <option value="ebike_occupying_stall">电瓶车 / 杂物占机动车位</option>
        </select>
        <input id="pVioLocInp" type="text" class="inp" style="flex:1;min-width:130px;" placeholder="位置（如 3栋南侧）"/>
      </div>
      <div class="row" style="flex-wrap:nowrap;">
        <button id="pVioImgBtn" type="button" class="btn btn-ghost" title="拍照或从相册选图识别车牌">
          <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.2 5.2h2.1l1.1-1.6h5.2l1.1 1.6h2.1a1.2 1.2 0 0 1 1.2 1.2v5.8a1.2 1.2 0 0 1-1.2 1.2H2.2A1.2 1.2 0 0 1 1 12.2V6.4a1.2 1.2 0 0 1 1.2-1.2Z"/><circle cx="8" cy="9.1" r="2.2"/></svg>
          <span>拍照/选图</span>
        </button>
        <input id="pVioPlateInp" type="text" class="inp" placeholder="车牌号（可识图自动填入）"/>
        <input id="pVioCamInp" type="file" accept="image/*" capture="environment" hidden/>
        <input id="pVioAlbumInp" type="file" accept="image/*" hidden/>
        <button id="pVioSubmitBtn" type="button" class="btn" style="background:var(--amber);">上报</button>
      </div>
      <div id="pVioFeedback" class="muted" style="margin-top:8px;"></div>
    </div>
  </section>

  <!-- 独立折叠区 4：院内便民急事置顶广播（低频默认可收折） -->
  <section class="card fold-card is-folded" data-fold-id="notice">
    <div class="fold-head" data-fold-toggle="notice" role="button" tabindex="0" aria-expanded="false">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.2h2.4L10 3.2v9.6l-4.6-3H3a1 1 0 0 1-1-1V7.2a1 1 0 0 1 1-1Z"/><path d="M12.2 5.6a3.4 3.4 0 0 1 0 4.8"/></svg>
        </span>
        <h2>发布院内便民急事广播</h2>
      </div>
      <div class="fold-right">
        <span class="fold-pill">全站置顶</span>
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <div class="preset-grid">
        <button type="button" class="btn btn-ghost js-preset" data-ttl="台风强降雨防砸车提醒：请勿停高大乔木下">台风预警</button>
        <button type="button" class="btn btn-ghost js-preset" data-ttl="今日园林修剪树枝：请留意现场安全锥引导">树木修剪</button>
        <button type="button" class="btn btn-ghost js-preset" data-ttl="消防通道清障提醒：请保持主环路畅通">消防畅通</button>
      </div>
      <div class="row" style="flex-wrap:nowrap;">
        <input id="pNoticeInp" type="text" class="inp" maxlength="60" placeholder="输入物业温馨提示（60字内）"/>
        <button id="pPubNoticeBtn" type="button" class="btn">发布</button>
      </div>
      <p id="pNoticeMsg" class="muted" style="margin-top:6px;"></p>
    </div>
  </section>
</div>

<!-- iOS 风格拍照 / 相册二选一抽屉（单按钮入口，明确分流现场拍摄与相册选图） -->
<div id="pPhotoActionSheet" class="act-overlay" hidden role="dialog" aria-modal="true" aria-label="选择图片来源">
  <div class="act-sheet">
    <div class="act-group">
      <div class="act-hint">纯内存识别车牌 · 原图识别后毫秒级销毁</div>
      <button type="button" id="pActTakePhotoBtn" class="act-item">
        <svg viewBox="0 0 16 16" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M2.2 5.2h2.1l1.1-1.6h5.2l1.1 1.6h2.1a1.2 1.2 0 0 1 1.2 1.2v5.8a1.2 1.2 0 0 1-1.2 1.2H2.2A1.2 1.2 0 0 1 1 12.2V6.4a1.2 1.2 0 0 1 1.2-1.2Z"/><circle cx="8" cy="9.1" r="2.2"/></svg>
        <span>现场拍照识牌</span>
      </button>
      <button type="button" id="pActPickAlbumBtn" class="act-item">
        <svg viewBox="0 0 16 16" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2.5" width="12" height="11" rx="2"/><circle cx="5.6" cy="6.2" r="1.1"/><path d="m2.5 11.8 3.6-3.4 2.6 2.4 2-1.8 2.8 2.8"/></svg>
        <span>从相册选择图片</span>
      </button>
    </div>
    <button type="button" id="pActCancelBtn" class="act-cancel">取消</button>
  </div>
</div>

<!-- 实时摄像头取景窗（支持手机与电脑浏览器直接拍照） -->
<div id="pLiveCamModal" class="act-overlay" hidden role="dialog" aria-modal="true" aria-label="对准车牌拍摄">
  <div class="cam-sheet">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <strong style="font-size:14.5px;">对准车牌拍摄识别</strong>
      <button type="button" id="pCloseLiveCamBtn" class="btn btn-ghost" style="min-height:32px;padding:0 10px;">关闭</button>
    </div>
    <div class="cam-box"><video id="pLiveCamVideo" autoplay playsinline muted></video></div>
    <div style="display:flex;justify-content:center;gap:10px;">
      <button type="button" id="pCaptureLiveCamBtn" class="btn btn-green" style="flex:1;">按下快门识牌</button>
    </div>
  </div>
</div>
<script>
(function(){{
  const WS = "{ws_js}";
  const LS_K = "cp_patrol_tok_" + WS;
  const LS_SND = "cp_patrol_snd_" + WS;
  const LS_FOLDS = "cp_patrol_folds_" + WS;
  let tok = localStorage.getItem(LS_K) || new URLSearchParams(location.search).get("token") || "";
  if (tok) localStorage.setItem(LS_K, tok);
  let soundOn = localStorage.getItem(LS_SND) !== "0";
  const qsWs = WS !== "default" ? "?ws=" + encodeURIComponent(WS) : "";
  const hdrs = () => ({{ "Content-Type": "application/json", "X-Workspace-Admin-Token": tok, "X-Parking-Token": tok }});
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));

  // Zero-dependency WebAudio Mechanical Gear Detent Click (`咔嗒` sound)
  let gearAudioCtx = null;
  const ensureGearAudio = () => {{
    if (!soundOn) return null;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    if (!gearAudioCtx) {{
      try {{ gearAudioCtx = new AC(); }} catch (_) {{ return null; }}
    }}
    if (gearAudioCtx.state === "suspended") {{
      gearAudioCtx.resume().catch(() => {{}});
    }}
    return gearAudioCtx;
  }};
  document.addEventListener("pointerdown", () => {{ ensureGearAudio(); }}, {{ passive: true }});
  document.addEventListener("touchstart", () => {{ ensureGearAudio(); }}, {{ passive: true }});

  const playGearClick = (isLockIn = false) => {{
    const ctxA = ensureGearAudio();
    if (!ctxA) return;
    try {{
      const now = ctxA.currentTime;
      // 1) Crisp metallic tooth engagement (`triangle` 1720Hz -> 420Hz in 12ms)
      const osc1 = ctxA.createOscillator();
      const g1 = ctxA.createGain();
      osc1.type = "triangle";
      osc1.frequency.setValueAtTime(isLockIn ? 2100 : 1720, now);
      osc1.frequency.exponentialRampToValueAtTime(isLockIn ? 760 : 420, now + 0.013);
      g1.gain.setValueAtTime(0.16, now);
      g1.gain.exponentialRampToValueAtTime(0.001, now + 0.015);
      osc1.connect(g1);
      g1.connect(ctxA.destination);
      osc1.start(now);
      osc1.stop(now + 0.016);

      // 2) Tactile housing thud (`sine` 250Hz -> 95Hz in 15ms)
      const osc2 = ctxA.createOscillator();
      const g2 = ctxA.createGain();
      osc2.type = "sine";
      osc2.frequency.setValueAtTime(250, now);
      osc2.frequency.exponentialRampToValueAtTime(95, now + 0.015);
      g2.gain.setValueAtTime(0.09, now);
      g2.gain.exponentialRampToValueAtTime(0.001, now + 0.017);
      osc2.connect(g2);
      g2.connect(ctxA.destination);
      osc2.start(now);
      osc2.stop(now + 0.018);
    }} catch (_) {{}}
  }};

  const syncSoundBtnUI = () => {{
    const sb = document.getElementById("pSoundToggleBtn");
    if (!sb) return;
    sb.setAttribute("aria-pressed", soundOn ? "true" : "false");
    sb.textContent = soundOn ? "音效:开" : "静音";
    sb.style.color = soundOn ? "var(--accent)" : "var(--muted)";
  }};
  syncSoundBtnUI();
  document.getElementById("pSoundToggleBtn")?.addEventListener("click", () => {{
    soundOn = !soundOn;
    localStorage.setItem(LS_SND, soundOn ? "1" : "0");
    syncSoundBtnUI();
    if (soundOn) playGearClick(true);
  }});

  // Independent Collapsible Bento Sections (persisted per guard browser)
  let foldState = {{}};
  try {{ foldState = JSON.parse(localStorage.getItem(LS_FOLDS) || "{{}}") || {{}}; }} catch (_) {{}}
  document.querySelectorAll(".fold-card[data-fold-id]").forEach((secEl) => {{
    const fid = secEl.getAttribute("data-fold-id");
    if (Object.prototype.hasOwnProperty.call(foldState, fid)) {{
      secEl.classList.toggle("is-folded", Boolean(foldState[fid]));
    }}
    const headEl = secEl.querySelector("[data-fold-toggle]");
    headEl?.setAttribute("aria-expanded", secEl.classList.contains("is-folded") ? "false" : "true");
    headEl?.addEventListener("click", (ev) => {{
      if (ev.target.closest("button")) return;
      const nowFolded = secEl.classList.toggle("is-folded");
      headEl.setAttribute("aria-expanded", nowFolded ? "false" : "true");
      foldState[fid] = nowFolded;
      try {{ localStorage.setItem(LS_FOLDS, JSON.stringify(foldState)); }} catch (_) {{}}
    }});
  }});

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
    const rCnt = Number(lg.red_no_parking_count ?? 0);
    const yCnt = Number(lg.yellow_straddle_count ?? 0);
    const oCnt = Number(lg.orange_ebike_blocked_count ?? 0);
    const totAlerts = rCnt + yCnt + oCnt;
    document.getElementById("pBoardSummary").textContent =
      `全区共 ${{bd.total_capacity ?? 0}} 位 · 净余 ${{bd.total_effective_free ?? 0}} 位 · 在线巡检相机 ${{bd.monitored_cameras_count ?? 0}} 台`;
    document.getElementById("pRedCnt").textContent = String(rCnt);
    document.getElementById("pYelCnt").textContent = String(yCnt);
    document.getElementById("pOrgCnt").textContent = String(oCnt);
    const kPill = document.getElementById("pKanbanFoldPill");
    if (kPill) {{
      kPill.className = "fold-pill " + (totAlerts > 0 ? "is-warn" : "is-ok");
      kPill.textContent = totAlerts > 0
        ? `${{totAlerts}} 项待处置 · 余${{bd.total_effective_free ?? 0}}`
        : `全绿 · 余${{bd.total_effective_free ?? 0}}/${{bd.total_capacity ?? 0}}`;
    }}

    const camDetails = document.getElementById("pGateCamDetails");
    const camSel = document.getElementById("pGateLiveCamSel");
    const camBtn = document.getElementById("pGateLiveCamBtn");
    const cams = bd.gate_cameras || [];
    if (!cams.length) {{
      if (camDetails) camDetails.hidden = true;
    }} else {{
      if (camDetails) camDetails.hidden = false;
      camSel.innerHTML = cams.map((c) => `<option value="${{esc(c.camera_id)}}">${{esc(c.name)}}</option>`).join("");
      camSel.hidden = cams.length === 1;
      camBtn.textContent = cams.length === 1 ? `${{cams[0].name}}抓拍` : "抓拍核验";
    }}

    const tBox = document.getElementById("pTicketsBox");
    const list = data.tickets || [];
    if (!list.length) {{
      tBox.innerHTML = '<div style="padding:9px 12px;border-radius:11px;background:rgba(5,150,105,0.09);color:var(--green);font-weight:700;font-size:12.5px;">自动巡检全绿畅通，无违停、跨位或电瓶车霸位</div>';
    }} else {{
      tBox.innerHTML = list.map((t) => `<div class="ticket">
        <strong style="font-size:13px;">${{esc(t.summary)}}</strong>
        <button type="button" class="btn btn-green" style="min-height:36px;font-size:12.5px;" data-tid="${{esc(t.ticket_id)}}">已处置恢复</button>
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
    document.getElementById("pSnapBindAdmitBtn")?.addEventListener("click", () => openPhotoChoiceSheet("bind"));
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
        playGearClick(false);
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
            playGearClick(true);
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
  // Unified iOS Action Sheet (`现场拍照` vs `从相册选择`) + Live Viewfinder
  let activePhotoTarget = "gate";
  let liveStream = null;
  const closePhotoSheet = () => {{ document.getElementById("pPhotoActionSheet").hidden = true; }};
  const closeLiveCam = () => {{
    document.getElementById("pLiveCamModal").hidden = true;
    if (liveStream) {{ liveStream.getTracks().forEach((t) => t.stop()); liveStream = null; }}
  }};
  const openPhotoChoiceSheet = (targetKind) => {{
    activePhotoTarget = targetKind;
    document.getElementById("pPhotoActionSheet").hidden = false;
  }};
  document.getElementById("pActCancelBtn").addEventListener("click", closePhotoSheet);
  document.getElementById("pPhotoActionSheet").addEventListener("click", (ev) => {{
    if (ev.target.id === "pPhotoActionSheet") closePhotoSheet();
  }});
  document.getElementById("pCloseLiveCamBtn").addEventListener("click", closeLiveCam);

  const submitCapturedBase64 = async (b64) => {{
    if (activePhotoTarget === "vio") {{
      const fb = document.getElementById("pVioFeedback");
      fb.textContent = "正在识别车牌并上报…";
      const r = await fetch("/api/patrol/report-violation" + qsWs, {{
        method: "POST", headers: hdrs(),
        body: JSON.stringify({{ violation_type: document.getElementById("pVioTypeSel").value, location_note: document.getElementById("pVioLocInp").value.trim(), image_base64: b64 }})
      }});
      const d = await r.json();
      if (d.plate_number) document.getElementById("pVioPlateInp").value = d.plate_number;
      const callHtml = d.visitor_contact?.visitor_phone ? ` · <a href="tel:${{esc(d.visitor_contact.visitor_phone)}}" style="color:var(--accent);font-weight:700;">拨打访客挪车(${{esc(d.visitor_contact.unit_name)}})</a>` : "";
      fb.innerHTML = r.ok ? `已上报待办${{d.plate_number ? "（" + esc(d.plate_number) + "）" : ""}}${{callHtml}}` : `${{esc(d.error || "上报失败")}}`;
      loadPatrol();
      return;
    }}
    if (activePhotoTarget === "bind" && pendingBindQuery) {{
      const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ query: pendingBindQuery, image_base64: b64, confirm_admit: true, method: "snap_bind" }}) }});
      renderGateResult(await r.json());
      return;
    }}
    document.getElementById("pGateResult").textContent = "正在内存识别车牌…";
    const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ image_base64: b64, confirm_admit: true, method: "plate_ocr" }}) }});
    renderGateResult(await r.json());
  }};

  document.getElementById("pActTakePhotoBtn").addEventListener("click", async () => {{
    closePhotoSheet();
    const camInp = document.getElementById(activePhotoTarget === "vio" ? "pVioCamInp" : activePhotoTarget === "bind" ? "pBindCamInp" : "pGateCamInp");
    const isMobileUA = /iphone|ipad|ipod|android/i.test(navigator.userAgent || "");
    if (!isMobileUA && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {{
      try {{
        liveStream = await navigator.mediaDevices.getUserMedia({{ video: {{ facingMode: {{ ideal: "environment" }} }}, audio: false }});
        const vid = document.getElementById("pLiveCamVideo");
        vid.srcObject = liveStream;
        document.getElementById("pLiveCamModal").hidden = false;
        return;
      }} catch (_) {{}}
    }}
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.isSecureContext) {{
      try {{
        liveStream = await navigator.mediaDevices.getUserMedia({{ video: {{ facingMode: {{ ideal: "environment" }} }}, audio: false }});
        const vid = document.getElementById("pLiveCamVideo");
        vid.srcObject = liveStream;
        document.getElementById("pLiveCamModal").hidden = false;
        return;
      }} catch (_) {{}}
    }}
    camInp?.click();
  }});

  document.getElementById("pActPickAlbumBtn").addEventListener("click", () => {{
    closePhotoSheet();
    const albInp = document.getElementById(activePhotoTarget === "vio" ? "pVioAlbumInp" : activePhotoTarget === "bind" ? "pBindAlbumInp" : "pGateAlbumInp");
    albInp?.click();
  }});

  document.getElementById("pCaptureLiveCamBtn").addEventListener("click", async () => {{
    const vid = document.getElementById("pLiveCamVideo");
    if (!vid || !vid.videoWidth) return;
    const maxE = 640;
    let w = vid.videoWidth, h = vid.videoHeight;
    if (Math.max(w, h) > maxE) {{ const s = maxE / Math.max(w, h); w = Math.round(w * s); h = Math.round(h * s); }}
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    c.getContext("2d").drawImage(vid, 0, 0, w, h);
    const b64 = c.toDataURL("image/jpeg", 0.82);
    closeLiveCam();
    await submitCapturedBase64(b64);
  }});

  const makeFileChangeHandler = (targetKind) => async (e) => {{
    const f = e.target.files?.[0]; e.target.value = "";
    if (!f) return;
    activePhotoTarget = targetKind;
    const b64 = await compressImageToDataUrl(f);
    await submitCapturedBase64(b64);
  }};

  document.getElementById("pGateImgBtn").addEventListener("click", () => openPhotoChoiceSheet("gate"));
  document.getElementById("pVioImgBtn").addEventListener("click", () => openPhotoChoiceSheet("vio"));
  document.getElementById("pGateCamInp").addEventListener("change", makeFileChangeHandler("gate"));
  document.getElementById("pGateAlbumInp").addEventListener("change", makeFileChangeHandler("gate"));
  document.getElementById("pBindCamInp").addEventListener("change", makeFileChangeHandler("bind"));
  document.getElementById("pBindAlbumInp").addEventListener("change", makeFileChangeHandler("bind"));
  document.getElementById("pVioCamInp").addEventListener("change", makeFileChangeHandler("vio"));
  document.getElementById("pVioAlbumInp").addEventListener("change", makeFileChangeHandler("vio"));

  document.getElementById("pGateLiveCamBtn").addEventListener("click", async () => {{
    const cid = document.getElementById("pGateLiveCamSel").value;
    if (!cid) return;
    document.getElementById("pGateResult").textContent = "正在调取入口摄像头画面核验…";
    const r = await fetch("/api/patrol/verify-visitor" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ camera_id: cid, confirm_admit: true, method: "plate_ocr" }}) }});
    renderGateResult(await r.json());
  }});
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
