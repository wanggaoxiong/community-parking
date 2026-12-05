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
:root{{color-scheme:light dark;--cp-font-scale:1;--cp-badge-scale:1;--bg:#f2f4f7;--card:#ffffff;--sub:#f5f7fa;--text:#1d1d1f;--muted:#6e6e73;--line:rgba(15,23,42,0.09);--green:#059669;--amber:#d97706;--accent:#0071e3;--active-tint:rgba(0,113,227,0.065);--active-border:rgba(0,113,227,0.28)}}
@media (prefers-color-scheme: dark){{:root{{--bg:#0b0f17;--card:#161b26;--sub:#1e293b;--text:#f8fafc;--muted:#94a3b8;--line:rgba(148,163,184,0.18);--green:#10b981;--amber:#f59e0b;--accent:#38bdf8;--active-tint:rgba(56,189,248,0.095);--active-border:rgba(56,189,248,0.34)}}}}
/* Selective Reading-Only [Aa] Scale: locks topbar, buttons & 4-wheel lock drum at 100%, scales key figures & summaries */
html.font-scale-lg{{--cp-font-scale:1.14;--cp-badge-scale:1.09}}
html.font-scale-xl{{--cp-font-scale:1.26;--cp-badge-scale:1.16}}
[hidden]{{display:none !important}}
*{{box-sizing:border-box;-webkit-tap-highlight-color:transparent}}
body{{margin:0;padding:12px 12px 44px;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC",sans-serif}}
.shell{{max-width:720px;margin:0 auto;display:flex;flex-direction:column;gap:10px}}
.card{{background:var(--card);border:0.5px solid var(--line);border-radius:18px;padding:13px 14px;box-shadow:0 2px 14px rgba(15,23,42,0.04);transition:background 0.2s ease,border-color 0.2s ease,box-shadow 0.2s ease}}
h1{{margin:1px 0 0;font-size:17px;letter-spacing:-0.015em}}
.muted{{font-size:12px;color:var(--muted);margin:0}}
.btn{{min-height:42px;padding:0 13px;border-radius:11px;border:none;background:var(--accent);color:#fff;font-size:13px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;gap:5px;text-decoration:none;flex-shrink:0;white-space:nowrap;transition:transform 0.1s ease,opacity 0.15s ease}}
.btn:active{{transform:scale(0.97)}}
.btn:disabled{{opacity:0.55;cursor:not-allowed}}
.btn-green{{background:var(--green)}}
.btn-ghost{{background:var(--sub);color:var(--text);border:0.5px solid var(--line);min-height:36px;font-size:12.5px;font-weight:650;padding:0 10px}}
.btn-icon{{min-width:36px;padding:0 9px}}
.hdr-bar{{display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap}}
.hdr-brand{{display:flex;align-items:center;gap:7px;flex:1 1 132px;min-width:0}}
.hdr-sub{{font-size:10.5px;font-weight:700;color:var(--green);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.hdr-tools{{display:inline-flex;align-items:center;gap:4px;flex-wrap:nowrap;margin-left:auto;max-width:100%}}
.btn-hdr{{min-height:32px;height:32px;padding:0 7.5px;font-size:12px;border-radius:9px}}
.inp{{min-height:42px;width:100%;padding:0 12px;border-radius:11px;border:1px solid var(--line);background:var(--sub);color:var(--text);font-size:16px}}
.row > .inp{{flex:1;min-width:0}}
/* Exclusive Accordion Cards with Subtle Active Workspace Tint */
.fold-card:not(.is-folded){{background:linear-gradient(180deg,var(--active-tint) 0%,var(--card) 56px);border-color:var(--active-border);box-shadow:0 6px 20px rgba(0,113,227,0.07)}}
.fold-card:not(.is-folded) .fold-ic{{background:var(--active-tint);color:var(--accent);border-color:var(--active-border)}}
.fold-head{{display:flex;align-items:center;justify-content:space-between;gap:8px;cursor:pointer;user-select:none}}
.fold-title-wrap{{display:flex;align-items:center;gap:8px;min-width:0}}
.fold-ic{{width:28px;height:28px;border-radius:8px;background:var(--sub);color:var(--text);display:inline-flex;align-items:center;justify-content:center;flex-shrink:0;border:0.5px solid var(--line);transition:background 0.18s ease,color 0.18s ease}}
.fold-head h2{{margin:0;font-size:calc(14.5px * var(--cp-badge-scale));font-weight:750;letter-spacing:-0.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.fold-right{{display:inline-flex;align-items:center;gap:6px;flex-shrink:0}}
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
/* Editable Global Preset Combobox (`常用 ▾` + `✕` delete + `＋存常用`) */
.combo-wrap{{position:relative;flex:1 1 220px;min-width:0;display:flex;gap:6px;align-items:center}}
.combo-box{{position:relative;flex:1;min-width:0;display:flex;align-items:center}}
.combo-box .inp{{padding-right:64px}}
.combo-trig{{position:absolute;right:5px;top:50%;transform:translateY(-50%);height:30px;padding:0 8px;border-radius:8px;border:0.5px solid var(--line);background:var(--card);color:var(--text);font-size:11.5px;font-weight:700;cursor:pointer;display:inline-flex;align-items:center;gap:3px}}
@media (max-width:520px){{.combo-wrap{{flex-basis:100%}}}}
.combo-menu{{position:absolute;left:0;right:0;top:calc(100% + 5px);z-index:80;background:var(--card);border:1px solid var(--line);border-radius:13px;box-shadow:0 12px 28px rgba(15,23,42,0.16);max-height:210px;overflow-y:auto;padding:5px}}
.combo-opt{{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:7px 9px;border-radius:9px;font-size:13px;cursor:pointer}}
.combo-opt:hover,.combo-opt:active{{background:var(--sub)}}
.combo-opt-txt{{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.combo-del{{width:24px;height:24px;border-radius:6px;border:none;background:transparent;color:var(--muted);font-size:13px;cursor:pointer;flex-shrink:0;display:inline-flex;align-items:center;justify-content:center}}
.combo-del:hover{{background:rgba(220,38,38,0.12);color:#dc2626}}
/* 4-Wheel Mechanical Combination Lock Drum (Strictly Locked Vertical Axis — Zero Horizontal Wiggle) */
.lock-bar{{display:flex;align-items:center;justify-content:center;gap:12px;padding:7px 12px;border-radius:14px;background:var(--sub);border:0.5px solid var(--line);margin-bottom:8px;touch-action:pan-y}}
.drum-stage{{position:relative;display:inline-grid;grid-template-columns:repeat(4,48px);gap:7px;height:84px;flex-shrink:0}}
.drum-lens{{position:absolute;left:-2px;right:-2px;top:28px;height:28px;border-radius:8px;background:rgba(0,113,227,0.09);border-top:1px solid rgba(0,113,227,0.32);border-bottom:1px solid rgba(0,113,227,0.32);pointer-events:none;z-index:2}}
.drum-col{{position:relative;width:48px;height:84px;overflow-x:hidden;overflow-y:scroll;touch-action:pan-y;overscroll-behavior:contain;scroll-snap-type:y mandatory;scrollbar-width:none;-ms-overflow-style:none;-webkit-overflow-scrolling:touch;padding:28px 0;border-radius:10px;background:repeating-linear-gradient(180deg,transparent 0 5px,rgba(15,23,42,0.028) 5px 6px),var(--card);border:0.5px solid var(--line);box-shadow:inset 0 3px 6px rgba(0,0,0,0.07);mask-image:linear-gradient(to bottom,rgba(0,0,0,0.22) 0%,#000 32%,#000 68%,rgba(0,0,0,0.22) 100%);-webkit-mask-image:linear-gradient(to bottom,rgba(0,0,0,0.22) 0%,#000 32%,#000 68%,rgba(0,0,0,0.22) 100%)}}
.drum-col::-webkit-scrollbar{{display:none}}
.drum-item{{width:100%;height:28px;scroll-snap-align:center;display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:800;color:var(--muted);font-variant-numeric:tabular-nums;user-select:none;cursor:pointer;transition:color 0.12s ease}}
.drum-item.is-selected{{color:var(--accent);font-size:20px;font-weight:900}}
.row{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}}
/* Horizontal 3-Lights on ALL screens including 360px-390px mobile */
.lights{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin:8px 0}}
.lbox{{padding:8px 8px;border-radius:12px;background:var(--sub);border:0.5px solid var(--line);display:flex;align-items:center;gap:6px;min-width:0}}
.lbox > div{{min-width:0;flex:1}}
.ldot{{width:9px;height:9px;border-radius:50%;flex-shrink:0}}
.l-red .ldot{{background:#ef4444;box-shadow:0 0 0 3px rgba(239,68,68,0.16)}}
.l-yel .ldot{{background:#eab308;box-shadow:0 0 0 3px rgba(234,179,8,0.18)}}
.l-org .ldot{{background:#f97316;box-shadow:0 0 0 3px rgba(249,115,22,0.18)}}
.lbox strong{{font-size:calc(17px * var(--cp-badge-scale));font-weight:800;display:block;line-height:1.1;font-variant-numeric:tabular-nums;white-space:nowrap}}
@media (max-width:390px){{.lbox{{padding:7px 6px;gap:5px}}.lbox strong{{font-size:calc(15.5px * var(--cp-badge-scale))}}.gate-act-row{{gap:5px}}.gate-act-row .btn{{padding:0 9px}}}}
.lbox span{{font-size:11px;color:var(--muted);display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.ticket{{padding:10px 12px;border-radius:12px;background:var(--sub);border:1px solid rgba(217,119,6,0.32);display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}}
.ticket strong,#pGateResult,#pBoardSummary,.p-today-lead{{font-size:calc(13.2px * var(--cp-font-scale));line-height:1.45;min-width:0;overflow-wrap:break-word}}
.zone-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:7px;margin-top:8px}}
.zone-box{{padding:8px 10px;border-radius:10px;background:var(--sub);border:0.5px solid var(--line);display:flex;justify-content:space-between;align-items:center;font-size:calc(12px * var(--cp-badge-scale));gap:6px}}
.zone-box span{{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}}
.zone-box strong{{white-space:nowrap;font-variant-numeric:tabular-nums;flex-shrink:0}}
.p-today-card{{padding:10px 13px;border-radius:16px;background:linear-gradient(135deg,var(--active-tint),var(--card));border:0.5px solid var(--active-border);display:flex;flex-direction:column;gap:6px}}
.p-today-top{{display:flex;justify-content:space-between;align-items:center;gap:8px}}
.p-today-top > .row{{flex-shrink:0}}
.p-today-tag{{font-size:11px;font-weight:750;color:var(--accent);display:inline-flex;align-items:center;gap:5px;white-space:nowrap;min-width:0;overflow:hidden}}
.p-today-tag svg{{flex-shrink:0}}
#pTodayDateLbl{{overflow:hidden;text-overflow:ellipsis}}
.p-toast{{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:960;padding:10px 16px;border-radius:999px;background:rgba(15,23,42,0.92);color:#fff;font-size:13px;font-weight:650;box-shadow:0 8px 24px rgba(0,0,0,0.22);white-space:nowrap;max-width:92vw;overflow:hidden;text-overflow:ellipsis}}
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
</style>
</head>
<body>
<div class="shell">
  <header class="card" style="padding:10px 12px;">
    <div class="hdr-bar">
      <div class="hdr-brand">
        <img src="/brand/steward-patrol-shield.svg" alt="" width="30" height="30" style="border-radius:8px;flex-shrink:0;"/>
        <div style="min-width:0;flex:1;">
          <div class="hdr-sub">物业巡逻管家</div>
          <h1 id="pCommTitle" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(community_name)}</h1>
        </div>
      </div>
      <div class="hdr-tools">
        <button id="pFontScaleBtn" type="button" class="btn btn-ghost btn-hdr" title="切换字号大小" aria-label="切换字号大小">Aa</button>
        <button id="pSoundToggleBtn" type="button" class="btn btn-ghost btn-hdr" aria-pressed="true" title="开关拨轮齿轮咔嗒音效">音效</button>
        <button id="pSharePortalBtn" type="button" class="btn btn-ghost btn-hdr">分享</button>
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

  <!-- Outlook 风格物业当班「今日重点简报条」（自动汇总违停待办、未绑牌来访车与置顶广播状态） -->
  <section id="pTodayCard" class="p-today-card" hidden aria-live="polite">
    <div class="p-today-top">
      <span class="p-today-tag">
        <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="8" cy="8" r="3"/><path d="M8 1.8v1.6M8 12.6v1.6M1.8 8h1.6M12.6 8h1.6M3.6 3.6l1.1 1.1M11.3 11.3l1.1 1.1M12.4 3.6l-1.1 1.1M4.7 11.3l-1.1 1.1"/></svg>
        <span id="pTodayDateLbl">当班今日简报</span>
      </span>
      <div class="row" style="gap:5px;flex-wrap:nowrap;">
        <button id="pTodayClearNoticeBtn" type="button" class="btn btn-ghost btn-hdr" hidden title="现场恢复后一键撤下置顶急事广播">撤下广播</button>
        <button id="pTodayJumpKanbanBtn" type="button" class="btn btn-ghost btn-hdr" hidden>去处置</button>
      </div>
    </div>
    <p id="pTodayLead" class="p-today-lead" style="margin:0;color:var(--text);font-weight:600;"></p>
  </section>

  <!-- 高频第 1 区（默认展开）：门岗访客极速核验 & 识牌放行 -->
  <section class="card fold-card" data-fold-id="gate">
    <div class="fold-head" data-fold-toggle="gate" role="button" tabindex="0" aria-expanded="true">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="2.2" y="3.5" width="11.6" height="9" rx="1.8"/><path d="M5.5 8l1.8 1.8 3.4-3.6"/></svg>
        </span>
        <h2>门岗访客核验与识牌放行</h2>
      </div>
      <div class="fold-right">
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <div class="lock-bar">
        <div id="pCodeWheels" class="drum-stage" role="group" aria-label="4位通行码滚轮锁">
          <div class="drum-lens" aria-hidden="true"></div>
          <div class="drum-col" data-wheel="0" aria-label="第1位数字"></div>
          <div class="drum-col" data-wheel="1" aria-label="第2位数字"></div>
          <div class="drum-col" data-wheel="2" aria-label="第3位数字"></div>
          <div class="drum-col" data-wheel="3" aria-label="第4位数字"></div>
        </div>
        <button id="pDrumResetBtn" type="button" class="btn btn-ghost" style="min-height:34px;padding:0 10px;" title="密码轮归零">↺</button>
      </div>
      <div class="row gate-act-row" style="flex-wrap:nowrap;">
        <button id="pGateImgBtn" type="button" class="btn btn-green" title="拍照或选图识牌">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.2 5.2h2.1l1.1-1.6h5.2l1.1 1.6h2.1a1.2 1.2 0 0 1 1.2 1.2v5.8a1.2 1.2 0 0 1-1.2 1.2H2.2A1.2 1.2 0 0 1 1 12.2V6.4a1.2 1.2 0 0 1 1.2-1.2Z"/><circle cx="8" cy="9.1" r="2.2"/></svg>
          <span>识牌</span>
        </button>
        <input id="pGateInp" type="text" class="inp" style="flex:1;min-width:0;" maxlength="10" placeholder="车牌或4位码"/>
        <button id="pGateVoiceBtn" type="button" class="btn btn-ghost" aria-label="语音输入">语音</button>
        <button id="pGateVerifyBtn" type="button" class="btn">核验</button>
        <input id="pGateCamInp" type="file" accept="image/*" capture="environment" hidden/>
        <input id="pGateAlbumInp" type="file" accept="image/*" hidden/>
        <input id="pBindCamInp" type="file" accept="image/*" capture="environment" hidden/>
        <input id="pBindAlbumInp" type="file" accept="image/*" hidden/>
      </div>
      <details id="pGateCamDetails" class="sub-fold" hidden>
        <summary><span>固定道闸相机抓拍</span><span>▾</span></summary>
        <div class="row" style="margin-top:7px;flex-wrap:nowrap;">
          <select id="pGateLiveCamSel" class="inp" style="min-height:36px;font-size:16px;"></select>
          <button id="pGateLiveCamBtn" type="button" class="btn btn-ghost" style="min-height:36px;">抓拍核验</button>
        </div>
      </details>
      <div id="pGateResult" style="margin-top:8px;"></div>
    </div>
  </section>

  <!-- 第 2 区（点开即互斥收起其他区）：巡逻违停上报与查挪车 -->
  <section class="card fold-card is-folded" data-fold-id="vio">
    <div class="fold-head" data-fold-toggle="vio" role="button" tabindex="0" aria-expanded="false">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2.2 14.2 13H1.8L8 2.2Z"/><path d="M8 6.4v3.2M8 11.4h.01"/></svg>
        </span>
        <h2>巡逻违停上报与查挪车</h2>
      </div>
      <div class="fold-right">
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <div class="row" style="margin-bottom:8px;">
        <select id="pVioTypeSel" class="inp" style="flex:1;min-width:165px;">
          <option value="no_parking_violation">禁停区 / 消防道违停</option>
          <option value="multi_stall_straddle">停车不规范（一车占多位）</option>
          <option value="ebike_occupying_stall">电瓶车 / 杂物占机动车位</option>
        </select>
        <div class="combo-wrap">
          <div class="combo-box">
            <input id="pVioLocInp" type="text" class="inp" maxlength="48" placeholder="违停位置（可点常用或手输）"/>
            <button id="pLocDropBtn" type="button" class="combo-trig" title="选择或删除全区常用位置">常用 ▾</button>
            <div id="pLocDropMenu" class="combo-menu" hidden></div>
          </div>
          <button id="pLocSavePresetBtn" type="button" class="btn btn-ghost" title="将当前输入位置存为全区物业共享常用项">＋存</button>
        </div>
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

  <!-- 第 3 区：全区车位自动巡检看板（标题胶囊常驻显示全绿/余位，点开三色灯一排横展） -->
  <section class="card fold-card is-folded" data-fold-id="kanban">
    <div class="fold-head" data-fold-toggle="kanban" role="button" tabindex="0" aria-expanded="false">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M3 12.5V8M8 12.5V3.5M13 12.5V6"/></svg>
        </span>
        <h2>全区车位自动巡检看板</h2>
      </div>
      <div class="fold-right">
        <span id="pKanbanFoldPill" class="fold-pill">同步中…</span>
        <button id="pRefreshBtn" type="button" class="btn btn-ghost btn-icon" style="min-height:28px;padding:0 7px;" title="立即刷新">↻</button>
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <p class="muted" id="pBoardSummary" style="margin-bottom:6px;">正在同步全院总余位与自动巡检状态…</p>
      <div class="lights">
        <div class="lbox l-red"><span class="ldot"></span><div style="min-width:0;"><strong id="pRedCnt">0</strong><span>禁停违停</span></div></div>
        <div class="lbox l-yel"><span class="ldot"></span><div style="min-width:0;"><strong id="pYelCnt">0</strong><span>占多位</span></div></div>
        <div class="lbox l-org"><span class="ldot"></span><div style="min-width:0;"><strong id="pOrgCnt">0</strong><span>电瓶/霸位</span></div></div>
      </div>
      <div id="pTicketsBox" style="display:flex;flex-direction:column;gap:7px;"></div>
      <div id="pZonesBox" class="zone-grid"></div>
    </div>
  </section>

  <!-- 第 4 区：院内便民急事置顶广播（全局可增删常用语下拉） -->
  <section class="card fold-card is-folded" data-fold-id="notice">
    <div class="fold-head" data-fold-toggle="notice" role="button" tabindex="0" aria-expanded="false">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.2h2.4L10 3.2v9.6l-4.6-3H3a1 1 0 0 1-1-1V7.2a1 1 0 0 1 1-1Z"/><path d="M12.2 5.6a3.4 3.4 0 0 1 0 4.8"/></svg>
        </span>
        <h2>发布院内便民急事广播</h2>
      </div>
      <div class="fold-right">
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <div class="row" style="flex-wrap:nowrap;">
        <div class="combo-wrap" style="min-width:0;">
          <div class="combo-box">
            <input id="pNoticeInp" type="text" class="inp" maxlength="60" placeholder="点选常用语或手输通知（60字内）"/>
            <button id="pNoticeDropBtn" type="button" class="combo-trig" title="选择或删除全区常用通知">常用 ▾</button>
            <div id="pNoticeDropMenu" class="combo-menu" hidden></div>
          </div>
          <button id="pNoticeSavePresetBtn" type="button" class="btn btn-ghost" title="存为全区物业共享常用通知">＋存</button>
        </div>
        <button id="pPubNoticeBtn" type="button" class="btn">发布</button>
      </div>
      <p id="pNoticeMsg" class="muted" style="margin-top:6px;"></p>
    </div>
  </section>

  <!-- 第 5 区：住户名册快捷维护（现场给同房号加配偶/家人、新户登记或过户重置） -->
  <section class="card fold-card is-folded" data-fold-id="roster">
    <div class="fold-head" data-fold-toggle="roster" role="button" tabindex="0" aria-expanded="false">
      <div class="fold-title-wrap">
        <span class="fold-ic" aria-hidden="true">
          <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="6.2" cy="5.5" r="2.3"/><path d="M2.2 13c.5-2.2 2-3.4 4-3.4s3.5 1.2 4 3.4M12.2 5.2v4M10.2 7.2h4"/></svg>
        </span>
        <h2>住户名册维护（加家人/新户）</h2>
      </div>
      <div class="fold-right">
        <span id="pRosterFoldPill" class="fold-pill" hidden></span>
        <span class="fold-chev" aria-hidden="true"><svg viewBox="0 0 12 12" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M2.5 4.2 6 7.8l3.5-3.6"/></svg></span>
      </div>
    </div>
    <div class="fold-body">
      <div class="row" style="margin-bottom:8px;">
        <select id="pRosterUnitSel" class="inp" style="flex:1;min-width:130px;"></select>
        <input id="pRosterRoomInp" type="text" class="inp" style="flex:0.8;min-width:95px;" maxlength="12" placeholder="房号(如302)"/>
      </div>
      <div class="row" style="flex-wrap:nowrap;">
        <input id="pRosterNameInp" type="text" class="inp" maxlength="16" placeholder="新增业主/家属姓名"/>
        <input id="pRosterPhoneInp" type="tel" class="inp" style="max-width:112px;" maxlength="4" placeholder="尾号4位(选)"/>
        <button id="pRosterAddBtn" type="button" class="btn btn-green">＋添加</button>
      </div>
      <div id="pRosterRoomList" class="muted" style="margin-top:8px;"></div>
      <details class="sub-fold" style="margin-top:8px;">
        <summary><span>批量粘贴 / AI 整理或过户重置</span><span>▾</span></summary>
        <textarea id="pRosterBatchTxt" class="inp" rows="3" style="height:auto;padding:8px 10px;margin-top:7px;font-size:14px;" placeholder="粘贴名单（如：8幢1单元302 王建国/陈敏 13800136688）"></textarea>
        <div class="row" style="margin-top:7px;justify-content:space-between;">
          <div class="row" style="gap:6px;">
            <button id="pRosterAiParseBtn" type="button" class="btn btn-ghost">AI整理导入</button>
            <button id="pRosterResetUnitBtn" type="button" class="btn btn-ghost" style="color:#dc2626;">本单元过户重置</button>
          </div>
        </div>
      </details>
    </div>
  </section>
</div>
<div id="pToast" class="p-toast" hidden></div>

<!-- iOS 风格拍照 / 相册二选一抽屉 -->
<div id="pPhotoActionSheet" class="act-overlay" hidden role="dialog" aria-modal="true" aria-label="选择图片来源">
  <div class="act-sheet">
    <div class="act-group">
      <div class="act-hint">选择车牌照片来源</div>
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
  const LS_FONT = "cp_font_scale";
  let tok = localStorage.getItem(LS_K) || new URLSearchParams(location.search).get("token") || "";
  if (tok) localStorage.setItem(LS_K, tok);
  let soundOn = localStorage.getItem(LS_SND) !== "0";
  const qsWs = WS !== "default" ? "?ws=" + encodeURIComponent(WS) : "";
  const hdrs = () => ({{ "Content-Type": "application/json", "X-Workspace-Admin-Token": tok, "X-Parking-Token": tok }});
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));

  let toastTimer = null;
  const showToast = (msg) => {{
    const t = document.getElementById("pToast");
    if (!t) return;
    t.textContent = msg;
    t.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {{ t.hidden = true; }}, 2600);
  }};

  const copyTextSyncSafe = (txt) => {{
    let ok = false;
    try {{
      const ta = document.createElement("textarea");
      ta.value = txt;
      ta.setAttribute("readonly", "readonly");
      ta.style.cssText = "position:fixed;top:-999px;left:-999px;opacity:0;";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, txt.length);
      ok = document.execCommand("copy");
      document.body.removeChild(ta);
    }} catch (_) {{}}
    if (!ok && navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(txt).catch(() => {{}});
    }}
    return ok;
  }};

  // Proportional [Aa] Font Scale (`std` 100% / `lg` 112% / `xl` 124%)
  const applyFontScale = (sc) => {{
    document.documentElement.classList.remove("font-scale-lg", "font-scale-xl");
    if (sc === "lg" || sc === "xl") document.documentElement.classList.add("font-scale-" + sc);
    const fb = document.getElementById("pFontScaleBtn");
    if (fb) fb.textContent = sc === "xl" ? "Aa+" : sc === "lg" ? "Aa·大" : "Aa";
  }};
  applyFontScale(localStorage.getItem(LS_FONT) || "std");
  document.getElementById("pFontScaleBtn")?.addEventListener("click", () => {{
    const cur = localStorage.getItem(LS_FONT) || "std";
    const next = cur === "std" ? "lg" : cur === "lg" ? "xl" : "std";
    localStorage.setItem(LS_FONT, next);
    applyFontScale(next);
    showToast(next === "xl" ? "已切换：特大字号（关键信息放大，导航锁死不折行）" : next === "lg" ? "已切换：大字模式（关键信息放大）" : "已恢复：标准字号");
  }});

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

  // Exclusive Accordion: Gate (#1) open by default; clicking a folded card opens it & folds others
  const allFoldCards = Array.from(document.querySelectorAll(".fold-card[data-fold-id]"));
  allFoldCards.forEach((secEl) => {{
    const headEl = secEl.querySelector("[data-fold-toggle]");
    headEl?.setAttribute("aria-expanded", secEl.classList.contains("is-folded") ? "false" : "true");
    headEl?.addEventListener("click", (ev) => {{
      if (ev.target.closest("button")) return;
      const wasFolded = secEl.classList.contains("is-folded");
      allFoldCards.forEach((other) => {{
        const shouldFold = other === secEl ? !wasFolded : true;
        other.classList.toggle("is-folded", shouldFold);
        other.querySelector("[data-fold-toggle]")?.setAttribute("aria-expanded", shouldFold ? "false" : "true");
      }});
      if (wasFolded && secEl.getAttribute("data-fold-id") === "roster") {{
        loadPatrolRosterUnitsAndList();
      }}
    }});
  }});

  document.getElementById("pSharePortalBtn").addEventListener("click", async () => {{
    const comm = (document.getElementById("pCommTitle").textContent || "本小区").split(/[·.．]/)[0].trim();
    const u = new URL(WS !== "default" ? `/w/${{WS}}/` : "/", location.origin);
    const title = `${{comm}} · 实时寻位与访客通行`;
    const txt = `【${{title}}】打开即播离单元门最近空车位，支持业主生成访客码：${{u.toString()}}`;
    const isWeChat = /MicroMessenger/i.test(navigator.userAgent || "");
    if (!isWeChat && navigator.share) {{
      try {{
        await navigator.share({{ title, text: txt, url: u.toString() }});
        return;
      }} catch (err) {{
        if (err && err.name === "AbortError") return;
      }}
    }}
    copyTextSyncSafe(txt);
    showToast(isWeChat ? "已复制链接，可点右上角 ··· 发送给朋友" : "已复制分享卡片，可直接粘贴发送");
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

    // Load role=patrol Today Shift Briefing asynchronously (zero blocking on Gate Verification)
    fetch("/api/today/briefing" + (qsWs ? qsWs + "&" : "?") + "role=patrol", {{ headers: hdrs() }})
      .then((rt) => (rt.ok ? rt.json() : null))
      .then((tb) => {{
        const tc = document.getElementById("pTodayCard");
        if (!tc || !tb || !tb.ok) return;
        tc.hidden = false;
        document.getElementById("pTodayDateLbl").textContent = `今日值守 · ${{tb.date_label || ""}}`;
        document.getElementById("pTodayLead").textContent = tb.summary_lead || "";
        const hasNotice = (tb.cards || []).some((c) => c.card_id === "patrol_active_notice");
        const hasTickets = (tb.cards || []).some((c) => c.card_id === "patrol_tickets");
        const clrB = document.getElementById("pTodayClearNoticeBtn");
        const jmpB = document.getElementById("pTodayJumpKanbanBtn");
        if (clrB) clrB.hidden = !hasNotice;
        if (jmpB) jmpB.hidden = !hasTickets;
      }})
      .catch(() => {{}});
  }}

  document.getElementById("pTodayClearNoticeBtn")?.addEventListener("click", async () => {{
    const r = await fetch("/api/patrol/clear-emergency-notice" + qsWs, {{ method: "POST", headers: hdrs(), body: "{{}}" }});
    if (r.ok) {{
      showToast("已撤下全站置顶广播");
      loadPatrol();
    }}
  }});
  document.getElementById("pTodayJumpKanbanBtn")?.addEventListener("click", () => {{
    const kb = document.querySelector('.fold-card[data-fold-id="kanban"]');
    if (kb) {{
      allFoldCards.forEach((other) => {{
        const fold = other !== kb;
        other.classList.toggle("is-folded", fold);
        other.querySelector("[data-fold-toggle]")?.setAttribute("aria-expanded", fold ? "false" : "true");
      }});
      kb.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
    }}
  }});

  async function compressImageToDataUrl(file) {{
    return new Promise((resolve, reject) => {{
      const reader = new FileReader();
      reader.onerror = reject;
      reader.onload = () => {{
        const img = new Image();
        img.onerror = reject;
        img.onload = () => {{
          const maxE = 1440;
          let w = img.width, h = img.height;
          if (Math.max(w, h) > maxE) {{
            const s = maxE / Math.max(w, h);
            w = Math.round(w * s); h = Math.round(h * s);
          }}
          const c = document.createElement("canvas");
          c.width = w; c.height = h;
          c.getContext("2d").drawImage(img, 0, 0, w, h);
          resolve(c.toDataURL("image/jpeg", 0.85));
        }};
        img.src = reader.result;
      }};
      reader.readAsDataURL(file);
    }});
  }}

  // Domestic Plate Poka-Yoke: auto-fix I->1, O->0 & check 7-char oil vs 8-char NEV
  const sanitizePlateInputStr = (raw) => {{
    let s = String(raw || "").replace(/[\\s·•\\-_]+/g, "").toUpperCase();
    if (/^[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼]/.test(s)) {{
      const head = s.slice(0, 2).replace("0", "D").replace("1", "A");
      const tail = s.slice(2).replace(/I/g, "1").replace(/O/g, "0");
      s = (head + tail).slice(0, 8);
    }}
    return s;
  }};
  ["pGateInp", "pVioPlateInp"].forEach((id) => {{
    const elP = document.getElementById(id);
    elP?.addEventListener("blur", () => {{ elP.value = sanitizePlateInputStr(elP.value); }});
  }});

  let pendingBindQuery = "";
  function renderGateResult(d) {{
    const box = document.getElementById("pGateResult");
    const recPlate = d.extracted_plate || (d.ocr && d.ocr.plate) || "";
    if (recPlate && document.getElementById("pGateInp")) {{
      document.getElementById("pGateInp").value = recPlate;
    }}
    const engTag = d.ocr?.engine === "opencv_fast"
      ? ` · OpenCV极速识牌(${{recPlate.length === 8 ? "8位绿牌" : "7位油车"}})`
      : d.ocr?.engine === "vlm_verified"
      ? ` · AI高清核验(${{recPlate.length === 8 ? "8位绿牌" : "7位油车"}})`
      : "";
    if (!d.ok) {{
      box.innerHTML = `<div style="color:#dc2626;font-weight:700;">❌ ${{esc(d.error || "核验未通过")}}${{esc(engTag)}}</div>`;
      return;
    }}
    if (!d.matched || !d.pass) {{
      box.innerHTML = `<div style="color:var(--amber);font-weight:700;">⚠️ ${{esc(d.message || "未找到有效预约单")}}${{esc(engTag)}}</div>`;
      return;
    }}
    const p = d.pass;
    const hostBadge = p.host_verified
      ? `<span style="font-size:11.5px;color:#059669;font-weight:700;">[已核验：${{esc(p.host_display_name || "在册业主")}}]</span>`
      : `<span style="font-size:11.5px;color:#d97706;font-weight:700;">[${{esc(p.host_display_name ? "自填：" + p.host_display_name : "未核名册")}}]</span>`;
    const guideTxt = d.parking_guide?.primary ? `推荐停：${{d.parking_guide.primary.zone_name}}（余${{d.parking_guide.primary.effective_free}}位）` : "";
    if (d.admitted) {{
      const usageNote = p.multi_entry === false
        ? " · 一次性码已核销（防转发二次使用）"
        : ` · 有效期内可多次进出(第${{p.entry_count || 1}}次)`;
      box.innerHTML = `<div style="padding:11px;border-radius:11px;background:rgba(5,150,105,0.12);color:var(--green);font-weight:700;">
        ✅ 已核验放行：${{esc(p.pass_kind_label)}} · 访问 ${{esc(p.unit_name)}} ${{hostBadge}} ${{p.plate_number ? "· 车牌 " + esc(p.plate_number) : ""}}${{esc(usageNote)}}<br/>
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
    const maxE = 1440;
    let w = vid.videoWidth, h = vid.videoHeight;
    if (Math.max(w, h) > maxE) {{ const s = maxE / Math.max(w, h); w = Math.round(w * s); h = Math.round(h * s); }}
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    c.getContext("2d").drawImage(vid, 0, 0, w, h);
    const b64 = c.toDataURL("image/jpeg", 0.85);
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
  // Workspace-Global Editable Dropdowns (`location` & `notice`)
  let globalPresets = {{ locations: [], notices: [] }};
  const renderComboMenu = (kind, menuEl, inpEl) => {{
    const items = kind === "location" ? (globalPresets.locations || []) : (globalPresets.notices || []);
    if (!items.length) {{
      menuEl.innerHTML = '<div class="muted" style="padding:8px 10px;">暂无常用项，输入内容点右侧「＋存」即可全区共享</div>';
      return;
    }}
    menuEl.innerHTML = items.map((v) => `<div class="combo-opt" data-pick-val="${{esc(v)}}">
      <span class="combo-opt-txt">${{esc(v)}}</span>
      <button type="button" class="combo-del" data-del-val="${{esc(v)}}" title="从全区常用列表中删除">✕</button>
    </div>`).join("");
    menuEl.onclick = async (ev) => {{
      const delBtn = ev.target.closest("[data-del-val]");
      if (delBtn) {{
        ev.stopPropagation();
        const val = delBtn.getAttribute("data-del-val");
        const r = await fetch("/api/patrol/global-presets" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ kind, action: "delete", value: val }}) }});
        if (r.ok) {{
          globalPresets = await r.json();
          renderComboMenu(kind, menuEl, inpEl);
          showToast("已从全区常用项移除");
        }}
        return;
      }}
      const opt = ev.target.closest("[data-pick-val]");
      if (opt) {{
        inpEl.value = opt.getAttribute("data-pick-val") || "";
        menuEl.hidden = true;
      }}
    }};
  }};

  const loadGlobalPresets = async () => {{
    try {{
      const r = await fetch("/api/patrol/global-presets" + qsWs);
      if (r.ok) globalPresets = await r.json();
    }} catch (_) {{}}
  }};
  loadGlobalPresets();

  const bindEditableCombo = (kind, btnId, menuId, inpId, saveBtnId) => {{
    const trig = document.getElementById(btnId);
    const menu = document.getElementById(menuId);
    const inp = document.getElementById(inpId);
    const saveB = document.getElementById(saveBtnId);
    trig?.addEventListener("click", (ev) => {{
      ev.stopPropagation();
      const openNow = menu.hidden;
      document.querySelectorAll(".combo-menu").forEach((m) => {{ m.hidden = true; }});
      if (openNow) {{
        renderComboMenu(kind, menu, inp);
        menu.hidden = false;
      }}
    }});
    saveB?.addEventListener("click", async () => {{
      const v = inp.value.trim();
      if (!v) {{ showToast("请先输入内容再点「＋存」"); inp.focus(); return; }}
      const r = await fetch("/api/patrol/global-presets" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ kind, action: "add", value: v }}) }});
      const d = await r.json().catch(() => ({{}}));
      if (r.ok) {{
        globalPresets = d;
        renderComboMenu(kind, menu, inp);
        showToast("已存入全区共享常用下拉");
      }} else {{
        showToast(d.error || "保存需先解锁物业口令");
      }}
    }});
  }};
  bindEditableCombo("location", "pLocDropBtn", "pLocDropMenu", "pVioLocInp", "pLocSavePresetBtn");
  bindEditableCombo("notice", "pNoticeDropBtn", "pNoticeDropMenu", "pNoticeInp", "pNoticeSavePresetBtn");
  document.addEventListener("click", (ev) => {{
    if (!ev.target.closest(".combo-wrap")) {{
      document.querySelectorAll(".combo-menu").forEach((m) => {{ m.hidden = true; }});
    }}
  }});

  document.getElementById("pPubNoticeBtn").addEventListener("click", async (e) => {{
    const btn = e.currentTarget;
    const title = document.getElementById("pNoticeInp").value.trim();
    const msg = document.getElementById("pNoticeMsg");
    if (!title) {{ msg.textContent = "⚠️ 请先点选常用语或输入提示内容"; return; }}
    btn.disabled = true;
    try {{
      const r = await fetch("/api/patrol/emergency-notice" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ title }}) }});
      const d = await r.json();
      msg.style.color = r.ok ? "var(--green)" : "#dc2626";
      msg.textContent = r.ok ? "✅ 已置顶同步至全体业主端！" : ("❌ " + (d.error || "发布失败"));
      if (r.ok) document.getElementById("pNoticeInp").value = "";
    }} finally {{ btn.disabled = false; }}
  }});

  // Mobile Household Co-Owner Roster Management (`#5` folded card)
  async function refreshPatrolRosterEntries() {{
    const uid = document.getElementById("pRosterUnitSel")?.value || "";
    const rmFilter = (document.getElementById("pRosterRoomInp")?.value || "").trim();
    const box = document.getElementById("pRosterRoomList");
    const pill = document.getElementById("pRosterFoldPill");
    if (!box) return;
    try {{
      const u = "/api/admin/owner-roster" + (qsWs ? qsWs + "&" : "?") + "unit_id=" + encodeURIComponent(uid);
      const r = await fetch(u, {{ headers: hdrs() }});
      if (!r.ok) return;
      const d = await r.json();
      if (pill) {{
        pill.hidden = !(d.total > 0);
        pill.textContent = d.total > 0 ? `在册 ${{d.total}} 人` : "";
      }}
      let list = d.entries || [];
      if (rmFilter) list = list.filter((x) => !x.room_no || x.room_no === rmFilter);
      box.innerHTML = list.length
        ? list.slice(0, 24).map((it) => `<span style="display:inline-flex;align-items:center;gap:4px;margin:2px 4px 2px 0;padding:3px 8px;border-radius:999px;background:var(--sub);border:0.5px solid var(--line);font-size:12px;">
            <strong>${{esc(it.unit_id)}}${{it.room_no ? "·" + esc(it.room_no) + "室" : ""}}</strong> ${{esc(it.owner_name_masked)}}${{it.has_phone_last4 ? "·尾号" : ""}}
            <button type="button" data-del-rid="${{esc(it.roster_id)}}" style="border:none;background:none;color:var(--muted);cursor:pointer;padding:0 2px;">✕</button>
          </span>`).join("")
        : "当前单元/房号暂无在册记录，输入上方姓名点「＋添加」即可登记配偶或新业主";
    }} catch (_) {{}}
  }}

  async function loadPatrolRosterUnitsAndList() {{
    const sel = document.getElementById("pRosterUnitSel");
    if (sel && !sel.options.length) {{
      try {{
        const r = await fetch("/api/visitor/presets" + qsWs);
        const d = await r.json();
        sel.innerHTML = (d.units || []).map((u) => `<option value="${{esc(u.unit_id)}}">${{esc(u.name || u.unit_id)}}</option>`).join("");
      }} catch (_) {{}}
    }}
    await refreshPatrolRosterEntries();
  }}
  document.getElementById("pRosterUnitSel")?.addEventListener("change", refreshPatrolRosterEntries);
  document.getElementById("pRosterRoomInp")?.addEventListener("input", refreshPatrolRosterEntries);
  document.getElementById("pRosterRoomList")?.addEventListener("click", async (ev) => {{
    const b = ev.target.closest("[data-del-rid]");
    if (!b) return;
    await fetch("/api/admin/owner-roster/delete" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ roster_id: b.getAttribute("data-del-rid") }}) }});
    refreshPatrolRosterEntries();
  }});
  document.getElementById("pRosterAddBtn")?.addEventListener("click", async () => {{
    const uid = document.getElementById("pRosterUnitSel")?.value || "";
    const rm = document.getElementById("pRosterRoomInp")?.value.trim() || "";
    const nm = document.getElementById("pRosterNameInp")?.value.trim() || "";
    const ph = document.getElementById("pRosterPhoneInp")?.value.trim() || "";
    if (!uid || nm.length < 2) {{ showToast("请选择单元并输入至少2字姓名"); return; }}
    const r = await fetch("/api/admin/owner-roster/import" + qsWs, {{
      method: "POST", headers: hdrs(),
      body: JSON.stringify({{ items: [{{ unit_id: uid, room_no: rm, owner_name: nm, phone_last4: ph }}], replace_all: false }})
    }});
    const d = await r.json().catch(() => ({{}}));
    if (r.ok && d.ok) {{
      document.getElementById("pRosterNameInp").value = "";
      document.getElementById("pRosterPhoneInp").value = "";
      showToast(`已登记同户住户（当前共 ${{d.total_roster}} 人在册）`);
      refreshPatrolRosterEntries();
    }} else {{
      showToast(d.error || "添加失败，请先验证物业口令");
    }}
  }});
  document.getElementById("pRosterAiParseBtn")?.addEventListener("click", async (ev) => {{
    const raw = document.getElementById("pRosterBatchTxt")?.value.trim() || "";
    if (!raw) {{ showToast("请先粘贴需要整理的住户名单文本"); return; }}
    const btn = ev.currentTarget; btn.disabled = true; btn.textContent = "整理中…";
    try {{
      const rp = await fetch("/api/admin/owner-roster/parse-preview" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ raw_text: raw, use_ai: true }}) }});
      const dp = await rp.json();
      if (!rp.ok || !dp.items?.length) {{ showToast(dp.error || "未识别出有效楼栋单元与姓名"); return; }}
      const ri = await fetch("/api/admin/owner-roster/import" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ items: dp.items, replace_all: false }}) }});
      const di = await ri.json();
      if (ri.ok && di.ok) {{
        document.getElementById("pRosterBatchTxt").value = "";
        showToast(`已智能整理并导入 ${{di.imported}} 位业主`);
        refreshPatrolRosterEntries();
      }}
    }} finally {{ btn.disabled = false; btn.textContent = "AI整理导入"; }}
  }});
  document.getElementById("pRosterResetUnitBtn")?.addEventListener("click", async () => {{
    const uid = document.getElementById("pRosterUnitSel")?.value || "";
    if (!uid) return;
    const r = await fetch("/api/admin/owner-roster/reset-unit" + qsWs, {{ method: "POST", headers: hdrs(), body: JSON.stringify({{ unit_id: uid, revoke_tenants: true }}) }});
    if (r.ok) showToast(`已重置 ${{uid}} 单元旧业主与租客设备授权`);
  }});

  loadPatrol();
}})();
</script>
</body>
</html>"""
