(function () {
  "use strict";

  try {
    const rp = new URLSearchParams(window.location.search);
    if (rp.get("reset_local_identity") === "1") {
      Object.keys(localStorage).forEach((k) => {
        if (k.startsWith("cp_voice_") || k.startsWith("cp_vg_")) localStorage.removeItem(k);
      });
      Object.keys(sessionStorage).forEach((k) => {
        if (k.startsWith("cp_voice_") || k.startsWith("cp_vg_")) sessionStorage.removeItem(k);
      });
      rp.delete("reset_local_identity");
      const qsClean = rp.toString();
      window.history.replaceState(null, "", window.location.pathname + (qsClean ? `?${qsClean}` : "") + window.location.hash);
    }
  } catch (_e) {}

  function detectWorkspaceId() {
    const m = (window.location.pathname || "").match(/^\/w\/([a-zA-Z0-9_-]{1,40})(?:\/|$)/);
    if (m && m[1]) return m[1];
    try {
      const p = new URLSearchParams(window.location.search);
      const qWs = (p.get("ws") || p.get("workspace") || "").trim();
      if (qWs) return qWs;
    } catch (_e) {}
    return "default";
  }

  const WORKSPACE_ID = detectWorkspaceId();
  const WS_KEY_PREFIX = WORKSPACE_ID === "default" ? "" : `${WORKSPACE_ID}_`;

  const LS_UNIT = `cp_voice_${WS_KEY_PREFIX}unit_id`;
  const LS_VEHICLE = `cp_voice_${WS_KEY_PREFIX}vehicle`;
  const LS_REPEAT = `cp_voice_${WS_KEY_PREFIX}repeat`;
  const LS_TOKEN = `cp_voice_${WS_KEY_PREFIX}token`;
  const LS_VOICE_LANG = `cp_voice_${WS_KEY_PREFIX}voice_lang`;
  const LS_SC_LANG = `cp_voice_${WS_KEY_PREFIX}sc_voice_lang`;
  const LS_VOICE_URI = `cp_voice_${WS_KEY_PREFIX}tts_uri`;
  const LS_VOICE_URI_MAP = `cp_voice_${WS_KEY_PREFIX}tts_uri_map`;
  const LS_SC_NAME = `cp_voice_${WS_KEY_PREFIX}sc_name`;
  const LS_SC_UNIT_MODE = `cp_voice_${WS_KEY_PREFIX}sc_unit_mode_v2`;
  const LS_SC_ACTION = `cp_voice_${WS_KEY_PREFIX}sc_action`;
  const LS_SC_SHOW_MAP_LEGACY = `cp_voice_${WS_KEY_PREFIX}sc_show_map`;
  const LS_SC_POPUP_MODE = `cp_voice_${WS_KEY_PREFIX}sc_popup_mode`;
  const LS_SC_ARRIVAL_ON = `cp_voice_${WS_KEY_PREFIX}sc_arrival_on`;
  const LS_SC_ARRIVAL_PLACE = `cp_voice_${WS_KEY_PREFIX}sc_arrival_place`;
  const LS_SC_ARRIVAL_COORDS = `cp_voice_${WS_KEY_PREFIX}sc_arrival_coords`;
  const LS_SC_ARRIVAL_RADIUS = `cp_voice_${WS_KEY_PREFIX}sc_arrival_radius`;
  const LS_MAP_APP = `cp_voice_${WS_KEY_PREFIX}map_app`;
  const LS_DEVICE_UID = `cp_voice_${WS_KEY_PREFIX}device_uid`;
  const LS_CUSTOM_CHIPS = `cp_voice_${WS_KEY_PREFIX}custom_chips`;
  const LS_TAG_FILTER = `cp_voice_${WS_KEY_PREFIX}tag_filter`;
  const LS_FONT_SCALE = `cp_voice_${WS_KEY_PREFIX}font_scale`;
  const LS_ASR_MODE = `cp_voice_${WS_KEY_PREFIX}asr_mode`;
  const LS_AUTO_BCAST = `cp_voice_${WS_KEY_PREFIX}auto_bcast`;
  const LS_MY_PASSES = `cp_voice_${WS_KEY_PREFIX}my_passes_v1`;
  const LS_PATROL_TOK = `cp_patrol_tok_${WORKSPACE_ID}`;

  const MANUAL_OPT_VAL = "__manual__";

  function mintFreshShortcutBindUid() {
    return "sc_" + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
  }

  function ensureDeviceUid() {
    return mintFreshShortcutBindUid();
  }

  function loadSavedPopupMode() {
    const saved = localStorage.getItem(LS_SC_POPUP_MODE) || "";
    if (saved === "text" || saved === "map" || saved === "both" || saved === "silent") {
      return saved;
    }
    return localStorage.getItem(LS_SC_SHOW_MAP_LEGACY) === "1" ? "both" : "text";
  }

  function loadSavedCustomChips() {
    try {
      const raw = JSON.parse(localStorage.getItem(LS_CUSTOM_CHIPS) || "[]");
      if (Array.isArray(raw)) {
        return raw.map((x) => String(x || "").trim()).filter(Boolean).slice(0, 12);
      }
    } catch (_e) {}
    return [];
  }

  function isValidGeoCoord(lat, lon) {
    return (
      typeof lat === "number" &&
      typeof lon === "number" &&
      Number.isFinite(lat) &&
      Number.isFinite(lon) &&
      (Math.abs(lat) > 0.1 || Math.abs(lon) > 0.1) &&
      lat >= -90 &&
      lat <= 90 &&
      lon >= -180 &&
      lon <= 180
    );
  }

  function loadSavedArrivalCoords() {
    try {
      const raw = JSON.parse(localStorage.getItem(LS_SC_ARRIVAL_COORDS) || "null");
      if (raw && isValidGeoCoord(raw.lat, raw.lon)) {
        return raw;
      }
    } catch (_e) {}
    return null;
  }

  function loadSavedVoiceUriMap() {
    try {
      const raw = JSON.parse(localStorage.getItem(LS_VOICE_URI_MAP) || "{}");
      if (raw && typeof raw === "object") return raw;
    } catch (_e) {}
    return {};
  }

  const savedUnitMode = localStorage.getItem(LS_SC_UNIT_MODE) || "";
  const savedMapApp = localStorage.getItem(LS_MAP_APP) || "";
  const state = {
    workspaceId: WORKSPACE_ID,
    deviceUid: ensureDeviceUid(),
    preferredVoiceLang: "",
    voiceLanguages: [],
    voiceLang: localStorage.getItem(LS_VOICE_LANG) || "",
    shortcutLang: localStorage.getItem(LS_SC_LANG) || "",
    voiceUriByLang: loadSavedVoiceUriMap(),
    activePage: "live", // "live" | "ai" | "shortcut"
    generatingShortcut: false,
    token: "",
    units: [],
    unitId: localStorage.getItem(LS_UNIT) || "",
    vehicle: localStorage.getItem(LS_VEHICLE) || "sedan",
    tagFilter: "",
    tagAvailability: [],
    repeat: parseInt(localStorage.getItem(LS_REPEAT) || "2", 10) === 1 ? 1 : 2,
    voiceUri: localStorage.getItem(LS_VOICE_URI) || "",
    shortcutName: localStorage.getItem(LS_SC_NAME) || "",
    unitMode: savedUnitMode === "menu" || savedUnitMode === "setup_once" || savedUnitMode === "fixed" ? savedUnitMode : "fixed",
    shortcutAction: localStorage.getItem(LS_SC_ACTION) || "brief",
    popupMode: loadSavedPopupMode(),
    arrivalEnabled: localStorage.getItem(LS_SC_ARRIVAL_ON) === "1",
    arrivalCity: "",
    arrivalPlace: localStorage.getItem(LS_SC_ARRIVAL_PLACE) || "",
    arrivalCoords: loadSavedArrivalCoords(),
    arrivalRadius: localStorage.getItem(LS_SC_ARRIVAL_RADIUS) || "200",
    mapApp: ["amap", "apple", "baidu", "tencent"].includes(savedMapApp) ? savedMapApp : "amap",
    customChips: loadSavedCustomChips(),
    lastAskedQuestion: "",
    latestSingleText: "",
    latestRepeatText: "",
    latestSpeech: "",
    latestAnswer: "",
    speaking: false,
    activeAudio: null,
    speechSessionId: 0,
    speechPollTimer: null,
    speechWatchdogTimer: null,
    speechPassTimer: null,
    onlineFallbackTimer: null,
    placeSearchTimer: null,
    mapOverview: null,
    mapBackdropUrl: null,
    mapBackdropLoading: false,
    mapShowBackdrop: true,
    mapBackdropTouched: false,
    mapZoom: 1.0,
    mapPanX: 0,
    mapPanY: 0,
    mapWorldW: 145,
    mapWorldH: 100,
    mapToastTimer: null,
    recognition: null,
    recording: false,
    mobileUrl: "",
    icloudShortcutUrl: "",
    shortcutSignedReady: true,
    currentShortcutUrl: "",
    autostartRequested: false,
  };

  // Retain active SpeechSynthesisUtterance objects so WebKit/Safari GC never drops `onend`!
  const activeUtterancePool = new Set();

  const urlParams = new URLSearchParams(window.location.search);
  const queryTok = urlParams.get("token") || urlParams.get("k") || "";
  if (queryTok) {
    state.token = queryTok.trim();
    localStorage.setItem(LS_TOKEN, state.token);
  } else {
    state.token = localStorage.getItem(LS_TOKEN) || "";
  }
  if (urlParams.get("unit")) {
    state.unitId = urlParams.get("unit").trim();
    localStorage.setItem(LS_UNIT, state.unitId);
  }
  if (urlParams.get("lang") || urlParams.get("voice_lang")) {
    state.voiceLang = (urlParams.get("lang") || urlParams.get("voice_lang") || "").trim();
    if (state.voiceLang) localStorage.setItem(LS_VOICE_LANG, state.voiceLang);
  }
  if (urlParams.get("vehicle_type") || urlParams.get("vehicle")) {
    state.vehicle = (urlParams.get("vehicle_type") || urlParams.get("vehicle") || "").trim() === "ev" ? "ev" : "sedan";
    localStorage.setItem(LS_VEHICLE, state.vehicle);
  }
  const qTagInit = (urlParams.get("tag") || urlParams.get("tag_filter") || "").trim();
  state.tagFilter = qTagInit || (localStorage.getItem(LS_TAG_FILTER) || "").trim();
  const savedFontScale = (localStorage.getItem(LS_FONT_SCALE) || "").trim();
  if (savedFontScale === "lg" || savedFontScale === "xl") {
    state.fontScale = savedFontScale;
    document.documentElement.classList.add(`font-scale-${savedFontScale}`);
  } else {
    state.fontScale = "md";
  }
  if (urlParams.get("autostart") === "1") {
    state.autostartRequested = true;
  }

  const el = (id) => document.getElementById(id);

  function showToast(msg) {
    const t = el("vgToast");
    if (!t) return;
    t.textContent = msg;
    t.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => t.classList.add("hidden"), 2600);
  }

  const LS_HOST_VERIFY_MAP = `cp_host_verify_${state.workspaceId || "default"}`;
  const SS_LOCKED_VISIT = `cp_locked_visit_${state.workspaceId || "default"}`;
  state.visitToken = (urlParams.get("visit") || urlParams.get("invite_token") || "").trim();
  state.tenantToken = (urlParams.get("tenant") || urlParams.get("tenant_token") || "").trim();
  state.rosterActive = false;
  state.hostVerifyMap = (() => {
    try {
      return JSON.parse(localStorage.getItem(LS_HOST_VERIFY_MAP) || "{}") || {};
    } catch (_) {
      return {};
    }
  })();

  // Restore session-locked `?visit=` credential if visitor/courier manually stripped URL parameters!
  if (!state.visitToken && !state.tenantToken && urlParams.get("role") !== "guard") {
    try {
      const savedLock = JSON.parse(sessionStorage.getItem(SS_LOCKED_VISIT) || "null");
      if (savedLock && savedLock.token && Date.now() - Number(savedLock.ts || 0) < 12 * 3600 * 1000) {
        state.visitToken = String(savedLock.token);
      }
    } catch (_) {}
  }

  const isWeChatBrowser = () => /MicroMessenger/i.test(navigator.userAgent || "");

  function setBrandSceneLogo(presetId) {
    const pid = String(presetId || "sonic-carplay-wave").trim();
    const url = `/brand/${encodeURIComponent(pid)}.svg`;
    const imgEl = el("vgBrandLogoImg");
    const favEl = el("vgFaviconSvg");
    if (imgEl && imgEl.getAttribute("src") !== url) imgEl.setAttribute("src", url);
    if (favEl && favEl.getAttribute("href") !== url) favEl.setAttribute("href", url);
  }

  function fetchWithTimeout(urlStr, opts, timeoutMs = 4800, parentSignal = null) {
    if (typeof AbortController === "undefined") return fetch(urlStr, opts);
    const ctrl = new AbortController();
    const onParentAbort = () => {
      try {
        ctrl.abort();
      } catch (_) {}
    };
    if (parentSignal) {
      if (parentSignal.aborted) {
        onParentAbort();
      } else {
        parentSignal.addEventListener("abort", onParentAbort, { once: true });
      }
    }
    const tid = setTimeout(onParentAbort, timeoutMs);
    return fetch(urlStr, Object.assign({}, opts || {}, { signal: ctrl.signal })).finally(() => {
      clearTimeout(tid);
      if (parentSignal) parentSignal.removeEventListener("abort", onParentAbort);
    });
  }

  async function shareOrCopyText(shareTitle, shareText, shareUrl, toastCopiedMsg, fallbackPassObj = null) {
    const fullCopy = shareUrl && !String(shareText || "").includes(shareUrl) ? `${shareText}\n${shareUrl}`.trim() : String(shareText || "").trim();
    // 1) Always copy to clipboard silently first so pasting into WeChat is guaranteed ready!
    try {
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(fullCopy).catch(() => {});
      } else {
        const ta = document.createElement("textarea");
        ta.value = fullCopy;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try {
          document.execCommand("copy");
        } catch (_) {}
        document.body.removeChild(ta);
      }
    } catch (_) {}

    // 2) Invoke native OS / browser share sheet on ALL platforms that support `navigator.share` (iOS, Android, macOS, iPadOS, Windows)!
    if (typeof navigator.share === "function" && !isWeChatBrowser()) {
      try {
        const payload = shareUrl ? { title: shareTitle, text: shareText, url: shareUrl } : { title: shareTitle, text: fullCopy };
        if (typeof navigator.canShare !== "function" || navigator.canShare(payload)) {
          await navigator.share(payload);
          return;
        }
      } catch (err) {
        if (err && err.name === "AbortError") return;
      }
    }

    // 3) Fallback when browser lacks `navigator.share` (e.g. desktop HTTP Chrome): open QR + Open-WeChat forward sheet if pass provided!
    if (fallbackPassObj && typeof state.openShareQrSheetFn === "function") {
      state.openShareQrSheetFn(fallbackPassObj, fullCopy);
      showToast("✅ 已复制文案，可直接打开微信粘贴或手机扫码转发");
      return;
    }
    copyToClipboard(fullCopy, toastCopiedMsg || "已复制卡片链接，可直接粘贴到微信");
  }

  function getHostVerifyTokenForUnit(unitId) {
    const uid = String(unitId || state.unitId || "").trim();
    const rec = state.hostVerifyMap && uid ? state.hostVerifyMap[uid] : null;
    if (rec && rec.token) return rec.token;
    const anyRec = Object.values(state.hostVerifyMap || {})[0];
    return anyRec && anyRec.token ? anyRec.token : "";
  }

  function authHeaders(extra) {
    const h = Object.assign({}, extra || {});
    if (state.workspaceId && state.workspaceId !== "default") {
      h["X-Parking-Workspace"] = state.workspaceId;
    }
    if (state.token) {
      h["X-Parking-Token"] = state.token;
    }
    if (state.visitToken) {
      h["X-Visit-Token"] = state.visitToken;
    }
    if (state.tenantToken) {
      h["X-Tenant-Token"] = state.tenantToken;
    }
    const hvTok = getHostVerifyTokenForUnit(state.unitId);
    if (hvTok) {
      h["X-Host-Verify-Token"] = hvTok;
    }
    return h;
  }

  function applyWsParam(urlObj) {
    if (state.workspaceId && state.workspaceId !== "default") {
      urlObj.searchParams.set("ws", state.workspaceId);
    }
    return urlObj;
  }

  function isPrivateOrLoopbackHost(hostname) {
    const h = String(hostname || "").trim().toLowerCase().replace(/^\[|\]$/g, "");
    if (!h) return true;
    if (h === "localhost" || h === "0.0.0.0" || h === "::1" || h.endsWith(".local") || h.endsWith(".localhost")) {
      return true;
    }
    if (/^127\.\d+\.\d+\.\d+$/.test(h) || /^10\.\d+\.\d+\.\d+$/.test(h) || /^192\.168\.\d+\.\d+$/.test(h)) {
      return true;
    }
    if (/^172\.(1[6-9]|2\d|3[01])\.\d+\.\d+$/.test(h) || /^169\.254\.\d+\.\d+$/.test(h)) {
      return true;
    }
    return false;
  }

  function resolveMobileViewerUrl(configuredUrl) {
    const locHost = window.location.hostname || "127.0.0.1";
    const locProto = window.location.protocol || "http:";
    const locPort = window.location.port || "";
    const curIsPublic = !isPrivateOrLoopbackHost(locHost);
    if (configuredUrl && configuredUrl.trim()) {
      const raw = configuredUrl.trim().replace(/\/+$/, "");
      try {
        const u = new URL(raw, window.location.origin);
        if (!(curIsPublic && isPrivateOrLoopbackHost(u.hostname))) {
          if (locProto === "https:" && u.protocol === "http:" && !isPrivateOrLoopbackHost(u.hostname)) {
            u.protocol = "https:";
          }
          return u.toString().replace(/\/+$/, "");
        }
      } catch (_) {
        if (!curIsPublic) return raw;
      }
    }
    const subMatch = locHost.match(/^(?:voice|admin|console|manage|ops)\.(.+)$/i);
    if (subMatch && subMatch[1]) {
      const pSuffix = locPort && !["80", "443"].includes(locPort) ? `:${locPort}` : "";
      return `${locProto}//parking.${subMatch[1]}${pSuffix}`;
    }
    return `${locProto}//${locHost}:18790`;
  }

  function sanitizeShortcutName(raw) {
    // Strip dots (`.` / `．`) so `<name>.shortcut` NEVER creates a double-extension filename on iOS/macOS!
    const cleaned = String(raw || "")
      .replace(/[\\/:*?"<>|.\r\n\t．]+/g, "")
      .trim();
    return (cleaned.slice(0, 32) || "小区车位").trim();
  }

  // ---------------------------------------------------------------------------
  // Instant Browser Built-in TTS (Default) + Optional Voice Timbre Selector
  // ---------------------------------------------------------------------------

  function classifyVoiceDialect(v) {
    const lang = String(v.lang || "").toLowerCase();
    const name = String(v.name || "");
    if (lang.startsWith("en") || /samantha|ava|allison|alex|daniel|karen/i.test(name)) {
      return { group: "english", tag: "English" };
    }
    if (
      lang.includes("hk") ||
      lang.includes("mo") ||
      lang.includes("yue") ||
      /sin[-_ ]?ji|善怡|hiumaan|hiugaai|wanlung|晓曼|曉曼|晓佳|曉佳|云龙|雲龍|粤|粵|cantonese/i.test(name)
    ) {
      return { group: "cantonese", tag: "粤语" };
    }
    if (/cnsc|sichuan|fangfang|盼盼|四川|川渝/i.test(`${lang} ${name}`)) {
      return { group: "dialect", tag: "四川话" };
    }
    if (/cnln|liaoning|dongmei|冬梅|晓北|东北/i.test(`${lang} ${name}`)) {
      return { group: "dialect", tag: "东北话" };
    }
    if (/cnsn|shaanxi|haohao|浩浩|晓妮|陕西/i.test(`${lang} ${name}`)) {
      return { group: "dialect", tag: "陕西话" };
    }
    if (lang.includes("tw") || /mei[-_ ]?jia|美佳|美嘉|hsiaochen|hsiaoyu|yunjhe|曉臻|曉雨|雲哲/i.test(name)) {
      return { group: "dialect", tag: "台湾腔" };
    }
    return { group: "mandarin", tag: "普通话" };
  }

  function voiceLangToBcp47Fallback(code) {
    const c = String(code || "zh-CN").trim();
    if (c === "zh-HK") return "zh-HK";
    if (c === "en-US") return "en-US";
    if (c === "zh-NE") return "zh-CN";
    if (c === "zh-SC") return "zh-CN";
    if (c === "zh-TW") return "zh-TW";
    return "zh-CN";
  }

  function isCloudOnlineVoice(v) {
    if (!v) return false;
    return /online|cloud|natural/i.test(`${v.name || ""} ${v.voiceURI || ""}`);
  }

  function normalizeVoiceBcp47Lang(v, fallbackLang) {
    if (v) {
      const info = classifyVoiceDialect(v);
      const raw = String(v.lang || "").trim().replace(/_/g, "-");
      if (info.group === "english") {
        return /^en/i.test(raw) ? raw : "en-US";
      }
      if (info.group === "cantonese") {
        return /^(zh-HK|zh-MO|yue)/i.test(raw) ? raw : "zh-HK";
      }
      if (info.tag === "台湾腔") {
        return /^zh-TW/i.test(raw) ? raw : "zh-TW";
      }
      if (raw) return raw;
    }
    return String(fallbackLang || "zh-CN").trim().replace(/_/g, "-") || "zh-CN";
  }

  function doesVoiceMatchLangCode(v, langCode) {
    if (!v) return false;
    const info = classifyVoiceDialect(v);
    const code = String(langCode || "zh-CN").trim();
    if (code === "zh-HK") return info.group === "cantonese";
    if (code === "en-US") return info.group === "english";
    if (code === "zh-SC") return info.tag === "四川话";
    if (code === "zh-NE") return info.tag === "东北话";
    if (code === "zh-SN") return info.tag === "陕西话";
    if (code === "zh-TW") return info.tag === "台湾腔";
    return info.group === "mandarin";
  }

  function isCloudTtsReadyForLang(langCode) {
    const code = String(langCode || "").trim();
    const found = (state.voiceLanguages || []).find((x) => x.code === code);
    if (found && typeof found.cloud_tts_ready === "boolean") {
      return found.cloud_tts_ready;
    }
    return code === "zh-NE" || code === "zh-SN";
  }

  function hasLocalAppleDialectPack(langCode) {
    const code = String(langCode || "zh-CN").trim();
    if (!("speechSynthesis" in window)) return false;
    const voices = window.speechSynthesis.getVoices() || [];
    if (!voices.length) return false;
    return voices.some(
      (v) =>
        !isCloudOnlineVoice(v) &&
        !/microsoft/i.test(`${v.name || ""} ${v.voiceURI || ""}`) &&
        doesVoiceMatchLangCode(v, code)
    );
  }

  function hasBrowserVoiceForLang(langCode) {
    const code = String(langCode || "zh-CN").trim();
    if (!code || code === "zh-CN") return true;
    if (isCloudTtsReadyForLang(code)) return true;
    if (!("speechSynthesis" in window)) return false;
    const voices = window.speechSynthesis.getVoices() || [];
    if (!voices.length) return null; // still loading asynchronously
    return voices.some((v) => doesVoiceMatchLangCode(v, code));
  }

  function hasAppleOfflineShortcutVoiceForLang(langCode, popupModeOverride) {
    const code = String(langCode || "zh-CN").trim();
    const pmode = String(popupModeOverride || state.popupMode || "text").trim();
    if (code === "ask_once") return true;
    // Mandarin, Cantonese (Sinji), English (Samantha), and Taiwan Mandarin (Meijia) are pre-installed
    // and launch simultaneously (`0ms`) with `文字 + 平面图同屏`!
    if (!code || code === "zh-CN" || code === "zh-HK" || code === "en-US" || code === "zh-TW") {
      return true;
    }
    // In `silent` (pure voice, no popup) mode, `zh-NE` / `zh-SN` can play Cloud Neural `晓北`/`晓妮` without blocking any UI!
    if (pmode === "silent" && isCloudTtsReadyForLang(code)) {
      return true;
    }
    return hasLocalAppleDialectPack(code);
  }

  function getLangDisplayShortName(code) {
    const map = {
      "zh-CN": "普通话",
      "zh-HK": "粤语",
      "en-US": "English",
      "zh-SC": "四川话",
      "zh-NE": "东北话",
      "zh-SN": "陕西话",
      "zh-TW": "闽台国语",
    };
    return map[code] || code;
  }

  function formatVoiceLabel(v) {
    const info = classifyVoiceDialect(v);
    const rawName = String(v.name || v.voiceURI || "语音")
      .replace(/^Microsoft\s+/i, "")
      .replace(/\s*Online\s*\(Natural\)\s*-\s*(Chinese|English).*$/i, "")
      .replace(/\s*-\s*(Chinese|English).*$/i, "")
      .trim();
    const isOnline = isCloudOnlineVoice(v);
    return `${isOnline ? "✨" : "⚡"} ${rawName} (${isOnline ? "联网" : "本地"})`;
  }

  function getPinnedVoiceUriForLang(langCode) {
    const code = String(langCode || state.voiceLang || "zh-CN").trim();
    return String((state.voiceUriByLang && state.voiceUriByLang[code]) || "").trim();
  }

  function setPinnedVoiceUriForLang(langCode, uri) {
    const code = String(langCode || state.voiceLang || "zh-CN").trim();
    if (!state.voiceUriByLang) state.voiceUriByLang = {};
    if (uri) {
      state.voiceUriByLang[code] = uri;
    } else {
      delete state.voiceUriByLang[code];
    }
    try {
      localStorage.setItem(LS_VOICE_URI_MAP, JSON.stringify(state.voiceUriByLang));
    } catch (_e) {}
  }

  function populateVoiceOptions() {
    const sel = el("vgVoiceSelect");
    if (!sel || !("speechSynthesis" in window)) return;
    const activeLang = String(state.voiceLang || state.preferredVoiceLang || "zh-CN").trim();
    const allVoices = window.speechSynthesis.getVoices() || [];
    // Strictly filter timbres to ONLY the currently selected language (`activeLang`) — ZERO cross-language conflict!
    const matchingVoices = allVoices.filter((v) => doesVoiceMatchLangCode(v, activeLang));
    matchingVoices.sort((a, b) => {
      const aCloud = isCloudOnlineVoice(a) ? 1 : 0;
      const bCloud = isCloudOnlineVoice(b) ? 1 : 0;
      if (aCloud !== bCloud) return aCloud - bCloud;
      const aLocal = a.localService !== false ? 0 : 1;
      const bLocal = b.localService !== false ? 0 : 1;
      if (aLocal !== bLocal) return aLocal - bLocal;
      return String(a.name || "").localeCompare(String(b.name || ""), "zh-CN");
    });

    const cur = getPinnedVoiceUriForLang(activeLang);
    sel.innerHTML = "";
    const langTag = getLangDisplayShortName(activeLang);
    const defOpt = document.createElement("option");
    defOpt.value = "";
    if (activeLang === "en-US") {
      defOpt.textContent = "🔊 Auto (English)";
    } else if (activeLang === "zh-NE" && !matchingVoices.length && isCloudTtsReadyForLang("zh-NE")) {
      defOpt.textContent = "✨ 晓北 · 东北原声";
    } else {
      defOpt.textContent = `🔊 自动优选 (${langTag})`;
    }
    sel.appendChild(defOpt);

    const seen = new Set();
    const seenLabels = new Set();
    matchingVoices.forEach((v) => {
      const uri = String(v.voiceURI || v.name || "").trim();
      if (!uri || seen.has(uri)) return;
      const lbl = formatVoiceLabel(v);
      if (seenLabels.has(lbl) && uri !== cur) return;
      seen.add(uri);
      seenLabels.add(lbl);
      const opt = document.createElement("option");
      opt.value = uri;
      opt.textContent = lbl;
      sel.appendChild(opt);
    });

    if (cur && seen.has(cur)) {
      sel.value = cur;
    } else {
      sel.value = "";
      if (cur && allVoices.length > 0) {
        setPinnedVoiceUriForLang(activeLang, "");
      }
    }
  }

  function resolveSelectedVoice(preferLocalFallbackForLang) {
    if (!("speechSynthesis" in window)) return null;
    const voices = window.speechSynthesis.getVoices() || [];
    const activeLang = String(state.voiceLang || state.preferredVoiceLang || "zh-CN").trim();
    if (preferLocalFallbackForLang) {
      return (
        voices.find(
          (v) => !isCloudOnlineVoice(v) && doesVoiceMatchLangCode(v, activeLang)
        ) || null
      );
    }
    const pinnedUri = getPinnedVoiceUriForLang(activeLang);
    if (pinnedUri) {
      const matches = voices.filter(
        (v) =>
          (v.voiceURI === pinnedUri || v.name === pinnedUri) &&
          doesVoiceMatchLangCode(v, activeLang)
      );
      if (matches.length) {
        return matches.find((v) => v.localService !== false) || matches[0];
      }
    }
    if (activeLang === "en-US") {
      return (
        voices.find((v) => !isCloudOnlineVoice(v) && /samantha/i.test(String(v.name || ""))) ||
        voices.find((v) => !isCloudOnlineVoice(v) && doesVoiceMatchLangCode(v, "en-US")) ||
        voices.find((v) => doesVoiceMatchLangCode(v, "en-US")) ||
        null
      );
    }
    if (activeLang === "zh-HK") {
      return (
        voices.find((v) => !isCloudOnlineVoice(v) && doesVoiceMatchLangCode(v, "zh-HK")) ||
        voices.find((v) => doesVoiceMatchLangCode(v, "zh-HK")) ||
        null
      );
    }
    if (activeLang === "zh-SC" || activeLang === "zh-NE" || activeLang === "zh-SN" || activeLang === "zh-TW") {
      return (
        voices.find((v) => !isCloudOnlineVoice(v) && doesVoiceMatchLangCode(v, activeLang)) ||
        voices.find((v) => doesVoiceMatchLangCode(v, activeLang)) ||
        null
      );
    }
    const localZh = voices.find(
      (v) => !isCloudOnlineVoice(v) && doesVoiceMatchLangCode(v, "zh-CN")
    );
    return localZh || voices.find((v) => doesVoiceMatchLangCode(v, "zh-CN")) || null;
  }

  function clearSpeechTimers() {
    if (state.onlineFallbackTimer) {
      clearTimeout(state.onlineFallbackTimer);
      state.onlineFallbackTimer = null;
    }
    if (state.speechPollTimer) {
      clearInterval(state.speechPollTimer);
      state.speechPollTimer = null;
    }
    if (state.speechWatchdogTimer) {
      clearTimeout(state.speechWatchdogTimer);
      state.speechWatchdogTimer = null;
    }
    if (state.speechPassTimer) {
      clearTimeout(state.speechPassTimer);
      state.speechPassTimer = null;
    }
  }

  function stopSpeaking() {
    state.speechSessionId += 1;
    clearSpeechTimers();
    activeUtterancePool.clear();
    if (state.activeAudio) {
      try {
        state.activeAudio.pause();
        state.activeAudio.src = "";
      } catch (_ea) {}
      state.activeAudio = null;
    }
    if ("speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch (_e) {}
    }
    state.speaking = false;
    updateSpeakBtnUI();
  }

  function speakPassList(passStrings, onDone) {
    const queue = (Array.isArray(passStrings) ? passStrings : [passStrings])
      .map((s) => String(s || "").trim())
      .filter(Boolean);
    if (!queue.length) {
      stopSpeaking();
      if (onDone) onDone();
      return;
    }

    const activeLangCode = String(state.voiceLang || state.preferredVoiceLang || "zh-CN").trim();
    const browserVoicesNow = "speechSynthesis" in window ? window.speechSynthesis.getVoices() || [] : [];
    const hasLocalDialectVoice = browserVoicesNow.some((v) => doesVoiceMatchLangCode(v, activeLangCode));

    // When user chooses `zh-NE`/`zh-SN` without local dialect voice, OR inside WeChat WebView where
    // `window.speechSynthesis` is frequently muted/broken, stream `/api/voice/tts.mp3` via HTML5 Audio!
    if (
      (((activeLangCode === "zh-NE" || activeLangCode === "zh-SN") &&
        !hasLocalDialectVoice &&
        isCloudTtsReadyForLang(activeLangCode)) ||
        (isWeChatBrowser() && (!("speechSynthesis" in window) || browserVoicesNow.length === 0))) &&
      typeof Audio !== "undefined"
    ) {
      stopSpeaking();
      const sessionId = state.speechSessionId;
      state.speaking = true;
      updateSpeakBtnUI();

      const playAudioIdx = (idx) => {
        if (sessionId !== state.speechSessionId) return;
        if (idx >= queue.length) {
          state.activeAudio = null;
          state.speaking = false;
          updateSpeakBtnUI();
          if (onDone) onDone();
          return;
        }
        const u = applyWsParam(new URL("/api/voice/tts.mp3", window.location.origin));
        u.searchParams.set("lang", activeLangCode);
        u.searchParams.set("text", queue[idx]);
        if (state.token) u.searchParams.set("token", state.token);
        const audio = new Audio(u.toString());
        state.activeAudio = audio;
        const nextSeg = () => {
          if (sessionId !== state.speechSessionId) return;
          if (idx + 1 < queue.length) {
            state.speechPassTimer = setTimeout(() => playAudioIdx(idx + 1), 220);
          } else {
            state.activeAudio = null;
            state.speaking = false;
            updateSpeakBtnUI();
            if (onDone) onDone();
          }
        };
        audio.onended = nextSeg;
        audio.onerror = () => {
          // Graceful fallback to local Web Speech synthesis when cloud TTS returns 503 / network error
          if ("speechSynthesis" in window) {
            try {
              const utt = new SpeechSynthesisUtterance(queue[idx]);
              utt.lang = "zh-CN";
              utt.onend = nextSeg;
              utt.onerror = nextSeg;
              window.speechSynthesis.speak(utt);
              return;
            } catch (_e) {}
          }
          nextSeg();
        };
        audio.play().catch(() => nextSeg());
      };
      playAudioIdx(0);
      return;
    }

    if (!("speechSynthesis" in window) || typeof SpeechSynthesisUtterance === "undefined") {
      showToast("当前浏览器不支持语音合成朗读");
      state.speaking = false;
      updateSpeakBtnUI();
      if (onDone) onDone();
      return;
    }

    // Cancel any existing queue & advance session ID synchronously inside user gesture!
    state.speechSessionId += 1;
    const sessionId = state.speechSessionId;
    clearSpeechTimers();
    activeUtterancePool.clear();
    try {
      if (
        window.speechSynthesis.speaking ||
        window.speechSynthesis.pending ||
        window.speechSynthesis.paused
      ) {
        window.speechSynthesis.cancel();
      }
      if (window.speechSynthesis.paused) {
        window.speechSynthesis.resume();
      }
    } catch (_e) {}

    state.speaking = true;
    updateSpeakBtnUI();

    const runIdx = (idx, forceLocalVoice) => {
      if (sessionId !== state.speechSessionId) return;
      if (idx >= queue.length) {
        clearSpeechTimers();
        activeUtterancePool.clear();
        state.speaking = false;
        updateSpeakBtnUI();
        if (onDone) onDone();
        return;
      }

      const segText = queue[idx];
      let started = false;
      let finished = false;
      let startIssuedAt = Date.now();

      const utter = new SpeechSynthesisUtterance(segText);
      activeUtterancePool.add(utter);

      const finishSegment = () => {
        if (finished || sessionId !== state.speechSessionId) return;
        finished = true;
        clearSpeechTimers();
        activeUtterancePool.delete(utter);
        if (idx + 1 < queue.length) {
          state.speechPassTimer = setTimeout(() => {
            runIdx(idx + 1, forceLocalVoice);
          }, 260);
        } else {
          state.speaking = false;
          updateSpeakBtnUI();
          if (onDone) onDone();
        }
      };

      utter.rate = 1.04;
      utter.pitch = 1.0;
      const primaryPick = resolveSelectedVoice(null);
      const fallbackBcp = voiceLangToBcp47Fallback(state.voiceLang || state.preferredVoiceLang || "zh-CN");
      const targetLang = normalizeVoiceBcp47Lang(primaryPick, fallbackBcp);
      const chosen = forceLocalVoice ? resolveSelectedVoice(targetLang) : primaryPick;
      if (chosen) {
        utter.voice = chosen;
        utter.lang = normalizeVoiceBcp47Lang(chosen, targetLang);
      } else {
        utter.lang = targetLang;
      }
      const isOnline = isCloudOnlineVoice(chosen);

      utter.onstart = () => {
        if (sessionId !== state.speechSessionId) return;
        started = true;
        if (state.onlineFallbackTimer) {
          clearTimeout(state.onlineFallbackTimer);
          state.onlineFallbackTimer = null;
        }
      };
      utter.onend = () => finishSegment();
      utter.onerror = (ev) => {
        if (sessionId !== state.speechSessionId) return;
        const code = String((ev && ev.error) || "").toLowerCase();
        if (code.includes("interrupted") || code.includes("canceled")) {
          return;
        }
        if (!started && !forceLocalVoice) {
          finished = true;
          clearSpeechTimers();
          activeUtterancePool.delete(utter);
          runIdx(idx, true);
          return;
        }
        finishSegment();
      };

      try {
        if (window.speechSynthesis.paused) {
          window.speechSynthesis.resume();
        }
        // Synchronous speak() preserves iOS Safari user-gesture audio permission!
        window.speechSynthesis.speak(utter);
      } catch (_err) {
        finishSegment();
        return;
      }

      // Layer 2: 220ms state poller — guarantees `⏹ 停止` auto-resets to `🔊 播报` even if WebKit drops `onend`!
      state.speechPollTimer = setInterval(() => {
        if (finished || sessionId !== state.speechSessionId) {
          clearInterval(state.speechPollTimer);
          state.speechPollTimer = null;
          return;
        }
        const synthBusy = Boolean(
          window.speechSynthesis.speaking || window.speechSynthesis.pending
        );
        if (window.speechSynthesis.speaking && !started) {
          started = true;
        }
        if (started && !synthBusy && Date.now() - startIssuedAt > 350) {
          finishSegment();
        } else if (!started && !synthBusy && Date.now() - startIssuedAt > 1800) {
          // Synthesizer failed to start (e.g. wedged WebKit queue or iOS silent autoplay block)
          if (!forceLocalVoice && chosen) {
            finished = true;
            clearSpeechTimers();
            activeUtterancePool.delete(utter);
            try {
              window.speechSynthesis.cancel();
            } catch (_e) {}
            runIdx(idx, true);
          } else {
            finishSegment();
          }
        }
      }, 220);

      // Layer 3: Cloud neural stall fallback
      if (isOnline && !forceLocalVoice) {
        state.onlineFallbackTimer = setTimeout(() => {
          if (
            !finished &&
            sessionId === state.speechSessionId &&
            !started &&
            !window.speechSynthesis.speaking
          ) {
            finished = true;
            clearSpeechTimers();
            activeUtterancePool.delete(utter);
            try {
              window.speechSynthesis.cancel();
            } catch (_e) {}
            runIdx(idx, true);
          }
        }, 2800);
      }

      // Layer 4: Hard max-duration safety watchdog so `⏹ 停止` can NEVER stick permanently
      const maxMs = Math.max(7500, segText.length * 360);
      state.speechWatchdogTimer = setTimeout(() => {
        if (!finished && sessionId === state.speechSessionId) {
          finishSegment();
        }
      }, maxMs);
    };

    runIdx(0, false);
  }

  function speakText(text, onDone) {
    speakPassList([text], onDone);
  }

  function speakCurrentBrief() {
    if (state.latestSingleText) {
      const combined =
        state.repeat >= 2 && state.latestRepeatText
          ? `${state.latestSingleText} 再为您重复播报一遍：${state.latestRepeatText}`
          : state.latestSingleText;
      // Single synchronous speak() at t=0ms preserves iOS Safari user-activation across both passes!
      speakPassList([combined]);
    } else if (state.latestSpeech) {
      speakPassList([state.latestSpeech]);
    }
  }

  function updateSpeakBtnUI() {
    const btn = el("vgSpeakBriefBtn");
    if (!btn) return;
    btn.classList.toggle("is-speaking", state.speaking);
    const lbl = el("vgSpeakBriefLabel") || btn.querySelector("span");
    if (lbl) lbl.textContent = state.speaking ? "停止" : "播报";
    else btn.textContent = state.speaking ? "停止" : "播报";
  }

  function syncRepeatButtonsUI() {
    document.querySelectorAll("#vgRepeatSeg .vg-seg-btn").forEach((btn) => {
      const val = parseInt(btn.getAttribute("data-repeat") || "2", 10);
      const active = val === state.repeat;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-checked", active ? "true" : "false");
    });
  }

  function switchPage(page) {
    if (page === "today") {
      el("vgPageToday")?.classList.remove("hidden");
      if (typeof state.refreshTodayFn === "function") state.refreshTodayFn(false, false);
      return;
    }
    const target = page === "ai" || page === "visitor" ? page : "live";
    state.activePage = target;
    document.querySelectorAll("#vgPageTabs .vg-page-tab").forEach((btn) => {
      const active = btn.getAttribute("data-page") === target;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    el("vgPageLive")?.classList.toggle("hidden", target !== "live");
    el("vgPageAi")?.classList.toggle("hidden", target !== "ai");
    el("vgPageVisitor")?.classList.toggle("hidden", target !== "visitor");
    // Avoid duplicate voice entry when already inside the dedicated Voice (`ai`) tab!
    el("vgCopilotOrbBtn")?.classList.toggle("hidden", target === "ai");
    if (target === "live" && state.mapOverview) {
      renderVoiceMapSvg();
    }
    if (target === "visitor" && typeof state.syncMyPassesFn === "function") {
      state.syncMyPassesFn();
    }
  }

  // ---------------------------------------------------------------------------
  // Native In-DOM 18790-Parity Floor-Plan SVG Renderer & Page-Scrollable Gestures
  // ---------------------------------------------------------------------------

  function escapeSvgHtml(val) {
    return String(val == null ? "" : val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showMapSpotToast(msg) {
    const t = el("vgMapSpotToast");
    if (!t || !msg) return;
    t.textContent = msg;
    t.classList.remove("hidden");
    if (state.mapToastTimer) clearTimeout(state.mapToastTimer);
    state.mapToastTimer = setTimeout(() => t.classList.add("hidden"), 2600);
  }

  function getMapMetrics(smap) {
    const aspect = Math.max(0.45, Math.min(2.6, Number((smap && smap.aspect_ratio) || 1.45)));
    const worldW = aspect >= 1 ? +(100 * aspect).toFixed(3) : 100;
    const worldH = aspect >= 1 ? 100 : +(100 / aspect).toFixed(3);
    return {
      worldW,
      worldH,
      px: (v) => +((Number(v || 0) / 100) * worldW).toFixed(3),
      py: (v) => +((Number(v || 0) / 100) * worldH).toFixed(3),
    };
  }

  function applyVoiceMapViewBox() {
    const svg = el("vgMapSvg");
    const stage = el("vgMapStage");
    if (!svg) return;
    const z = Math.max(0.55, Math.min(4.5, Number(state.mapZoom || 1)));
    const vw = state.mapWorldW / z;
    const vh = state.mapWorldH / z;
    if (z < 0.999) {
      state.mapPanX = (state.mapWorldW - vw) / 2;
      state.mapPanY = (state.mapWorldH - vh) / 2;
    } else {
      const maxX = Math.max(0, state.mapWorldW - vw);
      const maxY = Math.max(0, state.mapWorldH - vh);
      state.mapPanX = Math.max(0, Math.min(maxX, state.mapPanX));
      state.mapPanY = Math.max(0, Math.min(maxY, state.mapPanY));
    }
    svg.setAttribute(
      "viewBox",
      `${state.mapPanX.toFixed(2)} ${state.mapPanY.toFixed(2)} ${vw.toFixed(2)} ${vh.toFixed(2)}`
    );
    el("vgZoomResetBtn")?.classList.toggle("hidden", Math.abs(z - 1.0) <= 0.02);
    // At <=1x zoom, let single-finger vertical swipes natively scroll the page (`pan-y pinch-zoom`)!
    const ta = z > 1.01 ? "none" : "pan-y pinch-zoom";
    svg.style.touchAction = ta;
    if (stage) stage.style.touchAction = ta;
  }

  function zoomVoiceMapAround(newZoom, anchorRatioX = 0.5, anchorRatioY = 0.5) {
    const oldZ = Math.max(0.55, Math.min(4.5, Number(state.mapZoom || 1)));
    const targetZ = Math.max(0.55, Math.min(4.5, Number(newZoom || 1)));
    const oldVw = state.mapWorldW / oldZ;
    const oldVh = state.mapWorldH / oldZ;
    const focusX = state.mapPanX + oldVw * anchorRatioX;
    const focusY = state.mapPanY + oldVh * anchorRatioY;

    const newVw = state.mapWorldW / targetZ;
    const newVh = state.mapWorldH / targetZ;
    state.mapZoom = targetZ;
    if (Math.abs(targetZ - 1.0) <= 0.015) {
      state.mapZoom = 1.0;
      state.mapPanX = 0;
      state.mapPanY = 0;
    } else if (targetZ < 1.0) {
      state.mapPanX = (state.mapWorldW - newVw) / 2;
      state.mapPanY = (state.mapWorldH - newVh) / 2;
    } else {
      state.mapPanX = focusX - newVw * anchorRatioX;
      state.mapPanY = focusY - newVh * anchorRatioY;
    }
    applyVoiceMapViewBox();
    renderVoiceMapSvg();
  }

  function formatUnitBadgeShort(u, allUnits) {
    const uid = String((u && u.unit_id) || "").trim();
    const m = uid.match(/^([A-Za-z0-9]+)[-_#](\d+)$/);
    if (!m) return `${uid}栋`;
    const bldg = m[1];
    const unitNo = Number(m[2]);
    const siblings = (allUnits || []).filter((x) => {
      const xm = String((x && x.unit_id) || "").match(/^([A-Za-z0-9]+)[-_#](\d+)$/);
      return xm && xm[1].toUpperCase() === bldg.toUpperCase();
    }).length;
    return siblings >= 2 || unitNo >= 2 ? `${bldg}栋${unitNo}单元` : `${bldg}栋`;
  }

  async function ensureMapBackdropLoaded() {
    if (!state.mapShowBackdrop || state.mapBackdropUrl || state.mapBackdropLoading) return;
    state.mapBackdropLoading = true;
    try {
      const u = applyWsParam(new URL("/api/voice/map-backdrop", window.location.origin));
      const res = await fetch(u.toString(), { headers: authHeaders(), cache: "no-store" });
      if (res.ok) {
        const d = await res.json();
        const raw = (d && d.backdrop_jpeg_b64) || "";
        if (d && d.has_backdrop && raw) {
          state.mapBackdropUrl = raw.startsWith("data:") ? raw : `data:image/jpeg;base64,${raw}`;
          renderVoiceMapSvg();
        }
      }
    } catch (_e) {
    } finally {
      state.mapBackdropLoading = false;
    }
  }

  function renderVoiceMapSvg() {
    const svg = el("vgMapSvg");
    const ov = state.mapOverview;
    if (!svg || !ov) return;
    const smap = ov.site_map || {};
    const { worldW, worldH, px, py } = getMapMetrics(smap);
    state.mapWorldW = worldW;
    state.mapWorldH = worldH;
    applyVoiceMapViewBox();

    const invScale = Math.pow(Math.max(1, state.mapZoom || 1), -0.52);
    const topo = smap.topology || {};
    const roads =
      topo.roads && topo.roads.length
        ? topo.roads
        : [{ road_id: "R_MAIN", points: [[8, 83], [88, 83], [88, 22], [12, 22]], width: 5.2 }];
    const walkways = topo.walkways || [];
    const gates =
      topo.gates && topo.gates.length
        ? topo.gates
        : [{ gate_id: "south", name: "南门入口", x: 47, y: 96.5 }];
    const greens = topo.greens || [];
    const unitsToDraw = Array.isArray(ov.units) ? ov.units : [];
    const rec = ov.recommendation || null;
    const recPrimary = rec && rec.has_recommendation ? rec.primary : null;
    const recZoneId = recPrimary ? recPrimary.zone_id : "";
    const recGroupCode = recPrimary ? recPrimary.group_code || "" : "";

    const spotsToDraw = [];
    (ov.zones || []).forEach((z) => {
      (z.spots || []).forEach((sp) => {
        if (sp.map_placed === false || sp.map_x == null || sp.map_y == null) return;
        spotsToDraw.push({
          ...sp,
          zone_id: sp.zone_id || z.zone_id,
          zone_name: sp.zone_name || z.name,
        });
      });
    });

    let html = `<rect x="0.25" y="0.25" width="${(worldW - 0.5).toFixed(2)}" height="${(
      worldH - 0.5
    ).toFixed(2)}" rx="2.6" fill="var(--map-canvas, #F8FAFC)" stroke="var(--map-stroke, #E2E8F0)" stroke-width="0.4"/>`;

    if (state.mapShowBackdrop && state.mapBackdropUrl) {
      const bgAlpha = Number((smap.meta && smap.meta.backdrop_alpha) || 0.58).toFixed(2);
      html += `<image href="${state.mapBackdropUrl}" x="0.25" y="0.25" width="${(
        worldW - 0.5
      ).toFixed(2)}" height="${(worldH - 0.5).toFixed(2)}" preserveAspectRatio="none" opacity="${bgAlpha}"/>`;
    } else {
      greens.forEach((gr) => {
        html += `<rect x="${px(gr.x)}" y="${py(gr.y)}" width="${px(gr.w)}" height="${py(
          gr.h
        )}" rx="2.2" fill="rgba(52, 199, 89, 0.09)" stroke="rgba(52, 199, 89, 0.20)" stroke-width="0.3"/>`;
      });
    }

    const renderChevrons = (ptsArr, color, scaleMul = 1.0, twoWay = false) => {
      let cHtml = "";
      const stepWorld = 10.5;
      let nextAt = 4.5;
      let accum = 0;
      for (let i = 0; i < ptsArr.length - 1; i++) {
        const [x1, y1] = ptsArr[i];
        const [x2, y2] = ptsArr[i + 1];
        const dx = x2 - x1;
        const dy = y2 - y1;
        const segLen = Math.hypot(dx, dy);
        if (segLen < 0.05) continue;
        const ang = (Math.atan2(dy, dx) * 180) / Math.PI;
        while (nextAt <= accum + segLen) {
          const t = Math.max(0.08, Math.min(0.92, (nextAt - accum) / segLen));
          const cx = x1 + dx * t;
          const cy = y1 + dy * t;
          const s = 0.72 * scaleMul;
          cHtml += `<g transform="translate(${cx.toFixed(2)} ${cy.toFixed(2)}) rotate(${ang.toFixed(1)})">
            <polygon points="${(1.25 * s).toFixed(2)},0 ${(-0.85 * s).toFixed(2)},${(-0.85 * s).toFixed(
              2
            )} ${(-0.38 * s).toFixed(2)},0 ${(-0.85 * s).toFixed(2)},${(0.85 * s).toFixed(2)}" fill="${color}"/>
          </g>`;
          if (twoWay && segLen > 7.5) {
            const cx2 = x1 + dx * Math.min(0.86, t + 0.16);
            const cy2 = y1 + dy * Math.min(0.86, t + 0.16);
            cHtml += `<g transform="translate(${cx2.toFixed(2)} ${cy2.toFixed(2)}) rotate(${(
              ang + 180
            ).toFixed(1)})">
              <polygon points="${(1.05 * s).toFixed(2)},0 ${(-0.75 * s).toFixed(2)},${(
                -0.75 * s
              ).toFixed(2)} ${(-0.32 * s).toFixed(2)},0 ${(-0.75 * s).toFixed(2)},${(
                0.75 * s
              ).toFixed(2)}" fill="${color}" opacity="0.82"/>
            </g>`;
          }
          nextAt += stepWorld;
        }
        accum += segLen;
      }
      return cHtml;
    };

    roads.forEach((r) => {
      const ptsArr = (r.points || []).map(([rx, ry]) => [px(rx), py(ry)]);
      if (ptsArr.length < 2) return;
      const ptsStr = ptsArr.map(([x, y]) => `${x},${y}`).join(" ");
      const rw = Math.max(1.8, Number(r.width || 4.4));
      const isTwoWay = r.one_way === false || r.direction === "twoway";
      const roadStroke = state.mapShowBackdrop ? "rgba(248, 250, 252, 0.76)" : "#E2E8F0";
      html += `<g pointer-events="none">
        <polyline points="${ptsStr}" fill="none" stroke="rgba(30, 41, 59, 0.22)" stroke-width="${(rw + 0.5).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>
        <polyline points="${ptsStr}" fill="none" stroke="${roadStroke}" stroke-width="${rw.toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>
        ${isTwoWay ? `<polyline points="${ptsStr}" fill="none" stroke="rgba(100, 116, 139, 0.36)" stroke-width="0.28" stroke-dasharray="1.4,1.4"/>` : ""}
        ${renderChevrons(ptsArr, "rgba(3, 105, 161, 0.72)", 0.88, isTwoWay)}
      </g>`;
    });

    walkways.forEach((wk) => {
      const ptsArr = (wk.points || []).map(([wx, wy]) => [px(wx), py(wy)]);
      if (ptsArr.length < 2) return;
      const ptsStr = ptsArr.map(([x, y]) => `${x},${y}`).join(" ");
      html += `<g pointer-events="none">
        <polyline points="${ptsStr}" fill="none" stroke="rgba(255, 255, 255, 0.88)" stroke-width="1.24" stroke-linecap="round" stroke-linejoin="round"/>
        <polyline points="${ptsStr}" fill="none" stroke="#0D9488" stroke-width="0.58" stroke-dasharray="0.22,1.06" stroke-linecap="round" stroke-linejoin="round"/>
      </g>`;
    });

    const hasFreeRecommendation = Boolean(rec && rec.has_recommendation !== false && rec.primary);
    const recRoute = hasFreeRecommendation ? rec.recommended_route : null;
    if (recRoute && Array.isArray(recRoute.points) && recRoute.points.length >= 2) {
      const recPts = recRoute.points.map(([rx, ry]) => [px(rx), py(ry)]);
      const recStr = recPts.map(([x, y]) => `${x.toFixed(2)},${y.toFixed(2)}`).join(" ");
      const [sx0, sy0] = recPts[0];
      const gateLabel = recRoute.entry_gate_name ? `🚗 ${recRoute.entry_gate_name}行车引导` : "🚗 进场行车引导";
      const gPillW = Math.max(7.2, gateLabel.length * 1.12 + 1.6) * invScale;
      const gPillH = 1.92 * invScale;
      const gLblY = Math.max(gPillH * 0.7, sy0 - 1.55 * invScale);
      html += `<g pointer-events="none">
        <polyline points="${recStr}" fill="none" stroke="rgba(0, 113, 227, 0.22)" stroke-width="${(1.85 * invScale).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>
        <polyline points="${recStr}" fill="none" stroke="#0071E3" stroke-width="${(0.68 * invScale).toFixed(2)}" stroke-dasharray="${(1.35 * invScale).toFixed(2)},${(0.75 * invScale).toFixed(2)}" class="active-guidance-route" stroke-linecap="round" stroke-linejoin="round"/>
        ${renderChevrons(recPts, "#1D4ED8", 1.05 * invScale, false)}
        <circle cx="${sx0.toFixed(2)}" cy="${sy0.toFixed(2)}" r="${(0.78 * invScale).toFixed(2)}" fill="#0071E3" stroke="#FFFFFF" stroke-width="${(0.28 * invScale).toFixed(2)}"/>
        <rect x="${(sx0 - gPillW / 2).toFixed(2)}" y="${(gLblY - gPillH / 2).toFixed(2)}" width="${gPillW.toFixed(2)}" height="${gPillH.toFixed(2)}" rx="${(gPillH / 2).toFixed(2)}" fill="rgba(0, 113, 227, 0.92)" stroke="#FFFFFF" stroke-width="${(0.22 * invScale).toFixed(2)}"/>
        <text x="${sx0.toFixed(2)}" y="${(gLblY + 0.36 * invScale).toFixed(2)}" font-size="${(0.98 * invScale).toFixed(2)}" fill="#FFFFFF" font-weight="700" text-anchor="middle">${escapeSvgHtml(gateLabel)}</text>
      </g>`;
    }

    spotsToDraw.forEach((sp, idx) => {
      const sx = px(sp.map_x ?? 50);
      const sy = py(sp.map_y ?? 50);
      const w = Math.max(0.85, Number(sp.map_w || (sp.spot_type === "elastic_strip" ? 7.8 : 1.75)));
      const h = Math.max(0.85, Number(sp.map_h || (sp.spot_type === "elastic_strip" ? 2.05 : 3.25)));
      const angle = Number(sp.map_angle || 0);
      const effSt = sp.effective_status || sp.status || "FREE";
      const obsType = String(sp.obstacle_type || "none").toLowerCase();
      let fill = "#059669";
      if (effSt === "FREE" && obsType === "movable") fill = "#0D9488";
      else if (effSt === "FREE" && obsType === "pedestrian") fill = "#0284C7";
      else if (effSt === "OCCUPIED") fill = "#64748B";
      else if (effSt === "BLOCKED") fill = "#D97706";
      else if (effSt === "UNKNOWN") fill = "#475569";
      const isUnassigned = !sp.camera_id || sp.camera_id === "UNASSIGNED";
      if (isUnassigned) fill = "#475569";

      const isRecZone =
        (recGroupCode ? sp.group_code === recGroupCode : Boolean(recZoneId && sp.zone_id === recZoneId)) &&
        effSt === "FREE" &&
        !isUnassigned;

      const spTags = Array.isArray(sp.tags) ? sp.tags : [];
      const spMeta = sp.tag_meta || {};
      const isEvSpot = Boolean(sp.is_ev || spTags.includes("ev_charging"));
      const isRentSpot = Boolean(sp.is_rentable || spTags.includes("rentable"));
      const isPrivSpot = Boolean(sp.is_private_reserved || spTags.includes("private"));
      const isAccSpot = spTags.includes("accessible");
      const isWideSpot = spTags.includes("large_friendly");
      const activeTag = state.tagFilter || "";
      const tagMatched =
        !activeTag || spTags.includes(activeTag) || (activeTag === "ev_charging" && isEvSpot);

      const statusCn = isUnassigned
        ? "待接入摄像头"
        : effSt === "FREE"
        ? "空闲可停"
        : effSt === "OCCUPIED"
        ? "已停车辆"
        : effSt === "BLOCKED"
        ? "占道禁停"
        : "待识别";
      const evToast = isEvSpot ? ` · ⚡新能源${spMeta.charger_power ? `(${spMeta.charger_power})` : ""}` : "";
      const rentToast = isRentSpot ? ` · 🤝招租${spMeta.rental_price ? `(${spMeta.rental_price})` : ""}` : "";
      const spotToast = `${sp.group_name || sp.zone_name || sp.zone_id} · ${sp.label || ""}号位：${statusCn}${evToast}${rentToast}`;
      const outerStroke = isUnassigned ? "#F59E0B" : isEvSpot ? "#059669" : "rgba(15, 23, 42, 0.36)";
      const outerDash = isUnassigned ? 'stroke-dasharray="0.65,0.4"' : "";
      const dimAttr = !tagMatched ? 'opacity="0.24"' : "";

      html += `<g transform="translate(${sx.toFixed(2)} ${sy.toFixed(2)}) rotate(${angle.toFixed(1)})" ${dimAttr} data-spot-toast="${escapeSvgHtml(spotToast)}">`;
      if ((activeTag && tagMatched && effSt === "FREE" && !isUnassigned) || isRecZone) {
        html += `<rect x="${(-w / 2 - 0.45).toFixed(2)}" y="${(-h / 2 - 0.45).toFixed(2)}" width="${(w + 0.9).toFixed(2)}" height="${(h + 0.9).toFixed(2)}" rx="0.65" fill="rgba(40, 205, 65, 0.28)" stroke="#28CD41" stroke-width="0.30"/>`;
      }
      html += `<rect x="${(-w / 2).toFixed(2)}" y="${(-h / 2).toFixed(2)}" width="${w.toFixed(2)}" height="${h.toFixed(2)}" rx="0.36" fill="${fill}" stroke="${outerStroke}" stroke-width="${isEvSpot ? "0.28" : "0.2"}" ${outerDash}/>
        <rect x="${(-w / 2 + 0.14).toFixed(2)}" y="${(-h / 2 + 0.14).toFixed(2)}" width="${Math.max(0.2, w - 0.28).toFixed(2)}" height="${Math.max(0.2, h - 0.28).toFixed(2)}" rx="0.26" fill="none" stroke="rgba(255,255,255,0.72)" stroke-width="0.14"/>`;

      const minDim = Math.min(w, h);
      if (sp.spot_type === "elastic_strip") {
        const capN = Math.max(1, Number(sp.capacity || 1));
        const lblTxt = isUnassigned ? `顺停·约${capN}辆` : `顺停 余${sp.free_units ?? 0}/${capN}`;
        const flipRot = Math.abs(angle) > 90 ? 180 : 0;
        html += `<g transform="rotate(${flipRot})" pointer-events="none"><text x="0" y="0.38" font-size="0.96" fill="#FFFFFF" font-weight="700" text-anchor="middle">${escapeSvgHtml(lblTxt)}</text></g>`;
      } else if (minDim >= 1.1 && sp.spot_type !== "elastic_strip") {
        const mNum = String(sp.label || "").trim().match(/(\d{1,3})$/);
        const shortLbl = mNum ? mNum[1].padStart(2, "0") : String(idx + 1).padStart(2, "0");
        const fontSz = Math.min(1.18, Math.max(0.82, minDim * 0.56)).toFixed(2);
        html += `<g transform="rotate(${(-angle).toFixed(1)})"><text x="0" y="${(Number(fontSz) * 0.35).toFixed(2)}" font-size="${fontSz}" fill="#FFFFFF" font-weight="700" text-anchor="middle">${escapeSvgHtml(shortLbl)}</text></g>`;
      }
      const badgeR = Math.max(0.56, Math.min(0.82, minDim * 0.38));
      if (isEvSpot) {
        const bx = +(w * 0.38).toFixed(2);
        const by = +(-h * 0.38).toFixed(2);
        const bs = (badgeR / 0.68).toFixed(2);
        html += `<g transform="translate(${bx} ${by}) rotate(${(-angle).toFixed(1)}) scale(${bs})" pointer-events="none">
          <circle cx="0" cy="0" r="0.68" fill="#064E3B" stroke="#FACC15" stroke-width="0.16"/>
          <polygon points="0.08,-0.44 -0.32,0.05 -0.02,0.05 -0.10,0.44 0.32,-0.05 0.02,-0.05" fill="#FACC15"/>
        </g>`;
      }
      const secBadge = isRentSpot
        ? { txt: "租", bg: "#0071E3" }
        : isPrivSpot
        ? { txt: "专", bg: "#4F46E5" }
        : isAccSpot
        ? { txt: "♿", bg: "#7C3AED" }
        : isWideSpot
        ? { txt: "宽", bg: "#0284C7" }
        : null;
      if (secBadge) {
        const sbx = +(-w * 0.38).toFixed(2);
        const sby = +(-h * 0.38).toFixed(2);
        html += `<g transform="translate(${sbx} ${sby}) rotate(${(-angle).toFixed(1)})" pointer-events="none">
          <circle cx="0" cy="0" r="${badgeR.toFixed(2)}" fill="${secBadge.bg}" stroke="#FFFFFF" stroke-width="0.15"/>
          <text x="0" y="${(badgeR * 0.38).toFixed(2)}" font-size="${(badgeR * 1.08).toFixed(2)}" fill="#FFFFFF" font-weight="800" text-anchor="middle">${secBadge.txt}</text>
        </g>`;
      }
      html += `</g>`;
    });

    let walkObj =
      hasFreeRecommendation && rec.door_walk_path && rec.door_walk_path.unit_id === state.unitId
        ? rec.door_walk_path
        : null;
    if (!walkObj && hasFreeRecommendation && state.unitId && Array.isArray(ov.spot_groups)) {
      const pref = ov.spot_groups
        .filter(
          (g) =>
            g.map_placed !== false &&
            Number(g.effective_free || 0) > 0 &&
            g.selected_door_walk &&
            Array.isArray(g.selected_door_walk.path_points) &&
            g.selected_door_walk.path_points.length >= 2
        )
        .sort(
          (a, b) =>
            Number(a.selected_door_walk.walk_meters ?? 9999) - Number(b.selected_door_walk.walk_meters ?? 9999)
        )[0];
      if (pref) {
        walkObj = {
          unit_id: state.unitId,
          path_points: pref.selected_door_walk.path_points,
          walk_meters: pref.selected_door_walk.walk_meters,
        };
      }
    }

    if (walkObj && Array.isArray(walkObj.path_points) && walkObj.path_points.length >= 2) {
      const wPts = walkObj.path_points.map(([wx, wy]) => [px(wx), py(wy)]);
      const wStr = wPts.map(([x, y]) => `${x.toFixed(2)},${y.toFixed(2)}`).join(" ");
      let mxLbl = (wPts[0][0] + wPts[wPts.length - 1][0]) / 2;
      let myLbl = (wPts[0][1] + wPts[wPts.length - 1][1]) / 2 - 1.25 * invScale;
      const walkText = `${walkObj.walk_meters}m`;
      const pillW = Math.max(5.2, walkText.length * 1.12 + 1.6) * invScale;
      const pillH = 1.9 * invScale;
      html += `<g pointer-events="none">
        <polyline points="${wStr}" fill="none" stroke="rgba(13, 148, 136, 0.22)" stroke-width="${(1.45 * invScale).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>
        <polyline points="${wStr}" fill="none" stroke="#0D9488" stroke-width="${(0.52 * invScale).toFixed(2)}" stroke-dasharray="${(0.95 * invScale).toFixed(2)},${(0.65 * invScale).toFixed(2)}" class="active-walk-route" stroke-linecap="round" stroke-linejoin="round"/>
        ${renderChevrons(wPts, "#0F766E", 0.85 * invScale, false)}
        <rect x="${(mxLbl - pillW / 2).toFixed(2)}" y="${(myLbl - pillH / 2).toFixed(2)}" width="${pillW.toFixed(2)}" height="${pillH.toFixed(2)}" rx="${(pillH / 2).toFixed(2)}" fill="rgba(15, 118, 110, 0.94)" stroke="#FFFFFF" stroke-width="${(0.24 * invScale).toFixed(2)}"/>
        <text x="${mxLbl.toFixed(2)}" y="${(myLbl + 0.38 * invScale).toFixed(2)}" font-size="${(1.06 * invScale).toFixed(2)}" fill="#FFFFFF" font-weight="700" text-anchor="middle">${escapeSvgHtml(walkText)}</text>
      </g>`;
    }

    const occupiedBoxes = unitsToDraw.map((u) => {
      const ux = px(u.map_x);
      const uy = py(u.map_y);
      const shortText = `${u.unit_id === state.unitId ? "★ " : ""}${formatUnitBadgeShort(u, unitsToDraw)}`;
      return { cx: ux, cy: uy, w: Math.max(5.6, shortText.length * 1.28 + 1.8) * invScale + 0.6, h: 2.55 * invScale + 0.6 };
    });
    const overlaps = (a, b) => Math.abs(a.cx - b.cx) * 2 < a.w + b.w && Math.abs(a.cy - b.cy) * 2 < a.h + b.h;

    (ov.spot_groups || []).forEach((grp) => {
      if (grp.map_placed === false || !grp.spot_count) return;
      const gSpots = spotsToDraw.filter((s) => (s.group_code || "") === grp.group_code);
      if (!gSpots.length) return;
      const gPts = gSpots.map((s) => [px(s.map_x), py(s.map_y)]);
      const baseCx = gPts.reduce((a, p) => a + p[0], 0) / gPts.length;
      const topY = Math.min(...gPts.map((p) => p[1])) - 2.45 * invScale;
      const botY = Math.max(...gPts.map((p) => p[1])) + 2.55 * invScale;
      const dispName = grp.group_name || grp.group_code;
      const shortDisp = dispName.length > 8 ? `${dispName.slice(0, 7)}…` : dispName;
      const isRecGrp = recGroupCode && grp.group_code === recGroupCode;
      const statusTxt = grp.is_bound ? `余${grp.effective_free}` : "待接入";
      const useCompactGrpChip =
        typeof window !== "undefined" &&
        window.innerWidth <= 767 &&
        (state.mapZoom || 1) <= 1.32;
      const chipTxt = useCompactGrpChip
        ? `${isRecGrp ? "★ " : ""}${statusTxt}`
        : `${isRecGrp ? "★ " : ""}${shortDisp} · ${statusTxt}`;
      const bw = Math.max(useCompactGrpChip ? 4.8 : 7.2, chipTxt.length * 1.05 + 1.5) * invScale;
      const bh = 1.88 * invScale;
      let gcx = baseCx;
      let minGY = topY;
      for (const [cxCand, cyCand] of [[baseCx, topY], [baseCx, topY - 2.15 * invScale], [baseCx, botY]]) {
        const clampedX = Math.max(bw / 2 + 0.6, Math.min(worldW - bw / 2 - 0.6, cxCand));
        const clampedY = Math.max(bh / 2 + 0.6, Math.min(worldH - bh / 2 - 0.6, cyCand));
        const box = { cx: clampedX, cy: clampedY, w: bw + 0.4, h: bh + 0.35 };
        if (!occupiedBoxes.some((ob) => overlaps(box, ob))) {
          gcx = clampedX;
          minGY = clampedY;
          break;
        }
      }
      occupiedBoxes.push({ cx: gcx, cy: minGY, w: bw + 0.4, h: bh + 0.35 });
      const bgFill = isRecGrp ? "#0071E3" : grp.is_bound ? "rgba(15, 23, 42, 0.84)" : "rgba(100, 116, 139, 0.86)";
      const grpToast = `${dispName}：剩余 ${grp.effective_free}/${grp.total_capacity} 个停车位`;
      html += `<g data-spot-toast="${escapeSvgHtml(grpToast)}">
        <rect x="${(gcx - bw / 2).toFixed(2)}" y="${(minGY - bh / 2).toFixed(2)}" width="${bw.toFixed(2)}" height="${bh.toFixed(2)}" rx="${(bh / 2).toFixed(2)}" fill="${bgFill}" stroke="rgba(255,255,255,0.88)" stroke-width="${(0.24 * invScale).toFixed(2)}"/>
        <text x="${gcx.toFixed(2)}" y="${(minGY + 0.36 * invScale).toFixed(2)}" font-size="${(1.02 * invScale).toFixed(2)}" fill="#FFFFFF" font-weight="700" text-anchor="middle">${escapeSvgHtml(chipTxt)}</text>
      </g>`;
    });

    gates.forEach((g) => {
      const gx = px(Number(g.x ?? 50));
      const gy = py(Number(g.y ?? 96));
      const labelStr = g.name || "出入口";
      const gw = Math.max(5.8, Math.min(11.5, labelStr.length * 1.65 + 2.2)) * invScale;
      const gh = 2.45 * invScale;
      html += `<g pointer-events="none">
        <rect x="${(gx - gw / 2).toFixed(2)}" y="${(gy - gh / 2).toFixed(2)}" width="${gw.toFixed(2)}" height="${gh.toFixed(2)}" rx="${(gh / 2).toFixed(2)}" fill="#0071E3" stroke="#FFFFFF" stroke-width="${(0.3 * invScale).toFixed(2)}"/>
        <text x="${gx.toFixed(2)}" y="${(gy + 0.46 * invScale).toFixed(2)}" font-size="${(1.32 * invScale).toFixed(2)}" fill="#FFFFFF" font-weight="600" text-anchor="middle">${escapeSvgHtml(labelStr)}</text>
      </g>`;
    });

    unitsToDraw.forEach((u) => {
      const ux = px(u.map_x);
      const uy = py(u.map_y);
      const dx = px(u.door_x != null ? u.door_x : u.map_x);
      const dy = py(u.door_y != null ? u.door_y : u.map_y);
      const isHome = u.unit_id === state.unitId;
      const shortText = `${isHome ? "★ " : ""}${formatUnitBadgeShort(u, unitsToDraw)}`;
      const uw = Math.max(5.6, shortText.length * 1.28 + 1.8) * invScale;
      const uh = 2.55 * invScale;
      const doorR = (isHome ? 1.12 : 0.88) * invScale;
      html += `<g class="clickable-unit" data-unit-id="${escapeSvgHtml(u.unit_id)}">
        <circle cx="${dx.toFixed(2)}" cy="${dy.toFixed(2)}" r="${doorR.toFixed(2)}" fill="${isHome ? "#0D9488" : "#14B8A6"}" stroke="#FFFFFF" stroke-width="${(0.28 * invScale).toFixed(2)}"/>
        <text x="${dx.toFixed(2)}" y="${(dy + 0.36 * invScale).toFixed(2)}" font-size="${(0.95 * invScale).toFixed(2)}" fill="#FFFFFF" text-anchor="middle" font-weight="800">门</text>
      </g>
      <g class="clickable-unit" data-unit-id="${escapeSvgHtml(u.unit_id)}">
        <rect x="${(ux - uw / 2).toFixed(2)}" y="${(uy - uh / 2).toFixed(2)}" width="${uw.toFixed(2)}" height="${uh.toFixed(2)}" rx="${(0.85 * invScale).toFixed(2)}" fill="${isHome ? "#0071E3" : "rgba(255, 255, 255, 0.95)"}" stroke="${isHome ? "#FFFFFF" : "#475569"}" stroke-width="${((isHome ? 0.48 : 0.34) * invScale).toFixed(2)}"/>
        <text x="${ux.toFixed(2)}" y="${(uy + 0.48 * invScale).toFixed(2)}" font-size="${(1.32 * invScale).toFixed(2)}" fill="${isHome ? "#FFFFFF" : "#0F172A"}" text-anchor="middle" font-weight="700">${escapeSvgHtml(shortText)}</text>
      </g>`;
    });

    if (state.lastMapSvgHtml === html) {
      return;
    }
    state.lastMapSvgHtml = html;
    svg.innerHTML = html;
  }

  function renderVoiceTagAvailBar(tagAvailList, totalFreeAll) {
    const bar = el("vgTagAvailBar");
    if (!bar) return;
    const activeItems = (Array.isArray(tagAvailList) ? tagAvailList : []).filter(
      (t) => Number(t.total_spots || 0) > 0 || (state.tagFilter && t.code === state.tagFilter)
    );
    if (!activeItems.length && !state.tagFilter) {
      bar.classList.add("hidden");
      bar.innerHTML = "";
      return;
    }
    const shortLabelMap = {
      ev_charging: "充电",
      rentable: "招租",
      private: "私享",
      large_friendly: "宽体",
      accessible: "无障碍",
      visitor: "访客",
    };
    let html = `<button type="button" class="vg-tag-pill ${!state.tagFilter ? "is-active" : ""} ${Number(totalFreeAll || 0) > 0 ? "has-free" : ""}" data-tag="">
      <span>全部</span>
      <em>${Number(totalFreeAll || 0)}</em>
    </button>`;
    activeItems.forEach((item) => {
      const code = String(item.code || "");
      const cleanLbl = shortLabelMap[code] || String(item.label || code).replace(/^新能源/, "");
      const freeN = Number(item.effective_free || 0);
      const totN = Number(item.total_spots || 0);
      const isOn = state.tagFilter === code;
      html += `<button type="button" class="vg-tag-pill ${isOn ? "is-active" : ""} ${freeN > 0 ? "has-free" : ""}" data-tag="${escapeSvgHtml(code)}">
        <span>${escapeSvgHtml(cleanLbl)}</span>
        <em>${freeN}/${totN}</em>
      </button>`;
    });
    bar.innerHTML = html;
    bar.classList.remove("hidden");
  }

  async function refreshVoiceMap() {
    try {
      const u = applyWsParam(new URL("/api/voice/map-overview", window.location.origin));
      if (state.unitId) u.searchParams.set("unit", state.unitId);
      u.searchParams.set("vehicle", state.vehicle || "sedan");
      if (state.tagFilter) u.searchParams.set("tag", state.tagFilter);
      const res = await fetch(u.toString(), { headers: authHeaders(), cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      state.mapOverview = data;
      if (Array.isArray(data.tag_availability)) {
        state.tagAvailability = data.tag_availability;
        renderVoiceTagAvailBar(data.tag_availability, data.total_effective_free);
      }
      const hasBackdrop = Boolean(data.site_map && data.site_map.has_backdrop);
      if (hasBackdrop && !state.mapBackdropTouched) {
        state.mapShowBackdrop = true;
      }
      const bdBtn = el("vgBackdropBtn");
      if (bdBtn) {
        bdBtn.classList.toggle("hidden", !hasBackdrop);
        bdBtn.classList.toggle("is-active", hasBackdrop && state.mapShowBackdrop);
      }
      if (hasBackdrop && state.mapShowBackdrop) {
        ensureMapBackdropLoaded();
      }
      renderVoiceMapSvg();
    } catch (_e) {}
  }

  function bindVoiceMapGestures() {
    const svg = el("vgMapSvg");
    if (!svg) return;

    let pinchStartDist = 0;
    let pinchStartZoom = 1;
    let lastTouchPt = null;
    let mouseDragPt = null;

    // Touch gestures:
    // - At 1x zoom: 1-finger vertical swipe is NEVER intercepted -> smooth native page scroll!
    // - 2-finger pinch: zooms map smoothly!
    // - When zoomed (> 1.01x): 1-finger pans map, and still passes vertical scroll through at top/bottom map edges!
    svg.addEventListener(
      "touchstart",
      (ev) => {
        if (ev.touches.length === 2) {
          pinchStartDist = Math.hypot(
            ev.touches[1].clientX - ev.touches[0].clientX,
            ev.touches[1].clientY - ev.touches[0].clientY
          );
          pinchStartZoom = state.mapZoom;
          lastTouchPt = null;
        } else if (ev.touches.length === 1) {
          lastTouchPt = { x: ev.touches[0].clientX, y: ev.touches[0].clientY };
        }
      },
      { passive: true }
    );

    svg.addEventListener(
      "touchmove",
      (ev) => {
        if (ev.touches.length === 2 && pinchStartDist > 12) {
          ev.preventDefault();
          const dist = Math.hypot(
            ev.touches[1].clientX - ev.touches[0].clientX,
            ev.touches[1].clientY - ev.touches[0].clientY
          );
          const midX = (ev.touches[0].clientX + ev.touches[1].clientX) / 2;
          const midY = (ev.touches[0].clientY + ev.touches[1].clientY) / 2;
          const rect = svg.getBoundingClientRect();
          const rx = rect.width > 0 ? Math.max(0, Math.min(1, (midX - rect.left) / rect.width)) : 0.5;
          const ry = rect.height > 0 ? Math.max(0, Math.min(1, (midY - rect.top) / rect.height)) : 0.5;
          zoomVoiceMapAround(pinchStartZoom * (dist / pinchStartDist), rx, ry);
          return;
        }
        if (ev.touches.length === 1 && lastTouchPt && state.mapZoom > 1.01) {
          const curX = ev.touches[0].clientX;
          const curY = ev.touches[0].clientY;
          const dxPx = curX - lastTouchPt.x;
          const dyPx = curY - lastTouchPt.y;
          lastTouchPt = { x: curX, y: curY };

          const vh = state.mapWorldH / state.mapZoom;
          const maxY = Math.max(0, state.mapWorldH - vh);
          const isVerticalSwipe = Math.abs(dyPx) > Math.abs(dxPx) * 1.15;
          const atTopPullingDown = dyPx > 0 && state.mapPanY <= 0.05;
          const atBotPushingUp = dyPx < 0 && state.mapPanY >= maxY - 0.05;
          if (isVerticalSwipe && (atTopPullingDown || atBotPushingUp)) {
            // Let the browser natively scroll the page when user reaches top/bottom edge of zoomed map!
            return;
          }

          ev.preventDefault();
          const rect = svg.getBoundingClientRect();
          if (rect.width > 10 && rect.height > 10) {
            const vw = state.mapWorldW / state.mapZoom;
            state.mapPanX -= (dxPx / rect.width) * vw;
            state.mapPanY -= (dyPx / rect.height) * vh;
            applyVoiceMapViewBox();
          }
        }
      },
      { passive: false }
    );

    svg.addEventListener(
      "touchend",
      (ev) => {
        if (ev.touches.length === 1) {
          lastTouchPt = { x: ev.touches[0].clientX, y: ev.touches[0].clientY };
        } else if (ev.touches.length === 0) {
          lastTouchPt = null;
          pinchStartDist = 0;
        }
      },
      { passive: true }
    );

    // Desktop mouse pan when zoomed in
    svg.addEventListener("mousedown", (ev) => {
      if (state.mapZoom > 1.01) {
        mouseDragPt = { x: ev.clientX, y: ev.clientY };
      }
    });
    window.addEventListener("mousemove", (ev) => {
      if (!mouseDragPt || state.mapZoom <= 1.01) return;
      const dxPx = ev.clientX - mouseDragPt.x;
      const dyPx = ev.clientY - mouseDragPt.y;
      mouseDragPt = { x: ev.clientX, y: ev.clientY };
      const rect = svg.getBoundingClientRect();
      if (rect.width > 10 && rect.height > 10) {
        state.mapPanX -= (dxPx / rect.width) * (state.mapWorldW / state.mapZoom);
        state.mapPanY -= (dyPx / rect.height) * (state.mapWorldH / state.mapZoom);
        applyVoiceMapViewBox();
      }
    });
    window.addEventListener("mouseup", () => {
      mouseDragPt = null;
    });

    // Click / tap on building unit badge or parking stall
    svg.addEventListener("click", (ev) => {
      const unitNode = ev.target.closest && ev.target.closest("[data-unit-id]");
      if (unitNode) {
        const nextUid = unitNode.getAttribute("data-unit-id");
        if (nextUid) {
          state.unitId = nextUid;
          localStorage.setItem(LS_UNIT, state.unitId);
          populateUnitDropdown(state.units, state.unitId);
          syncShortcutBuilderUI();
          refreshBrief(true);
        }
        return;
      }
      const spotNode = ev.target.closest && ev.target.closest("[data-spot-toast]");
      if (spotNode) {
        showMapSpotToast(spotNode.getAttribute("data-spot-toast"));
      }
    });

    svg.addEventListener("dblclick", () => {
      if (state.mapZoom > 1.02) {
        zoomVoiceMapAround(1.0, 0.5, 0.5);
      }
    });

    el("vgZoomInBtn").addEventListener("click", () => {
      zoomVoiceMapAround(state.mapZoom * 1.35, 0.5, 0.5);
    });
    el("vgZoomOutBtn").addEventListener("click", () => {
      zoomVoiceMapAround(state.mapZoom / 1.35, 0.5, 0.5);
    });
    el("vgZoomResetBtn")?.addEventListener("click", () => {
      zoomVoiceMapAround(1.0, 0.5, 0.5);
    });
    el("vgBackdropBtn").addEventListener("click", () => {
      state.mapShowBackdrop = !state.mapShowBackdrop;
      state.mapBackdropTouched = true;
      el("vgBackdropBtn").classList.toggle("is-active", state.mapShowBackdrop);
      if (state.mapShowBackdrop) ensureMapBackdropLoaded();
      renderVoiceMapSvg();
    });
  }

  function syncMobileLinks() {
    const mobLink = el("vgOpenMobileMapLink");
    if (mobLink) {
      const base = state.mobileUrl || resolveMobileViewerUrl("");
      try {
        const u = new URL(base, window.location.origin);
        if (state.workspaceId && state.workspaceId !== "default") u.searchParams.set("ws", state.workspaceId);
        if (state.unitId) u.searchParams.set("unit", state.unitId);
        if (state.vehicle) u.searchParams.set("vehicle_type", state.vehicle);
        if (state.tagFilter) u.searchParams.set("tag", state.tagFilter);
        if (state.token) u.searchParams.set("token", state.token);
        mobLink.href = u.toString();
      } catch (_e) {
        mobLink.href = base;
      }
    }
  }

  function getSelectedUnitDisplayLabel() {
    const uid = state.unitId || "8-1";
    const found = (state.units || []).find((u) => u.unit_id === uid);
    return found ? `${found.name}` : uid;
  }

  function populateLanguageDropdowns(langs, activeWebCode, activeScCode) {
    const list =
      Array.isArray(langs) && langs.length
        ? langs
        : [
            { code: "zh-CN", short_label: "🎙️ 普通话", label: "普通话（标准播报）" },
            { code: "zh-HK", short_label: "🇭🇰 粤语", label: "粤语 · 广东话" },
            { code: "en-US", short_label: "🌐 English", label: "English（英文播报）" },
            { code: "zh-SC", short_label: "🌶️ 四川话", label: "四川话 · 川渝方言" },
            { code: "zh-NE", short_label: "❄️ 东北话", label: "东北话 · 东北方言" },
          ];
    const liveSel = el("vgLangSelect");
    const scSel = el("vgShortcutLangSelect");
    const chosenWeb = activeWebCode || state.voiceLang || "zh-CN";
    const chosenSc = activeScCode || state.shortcutLang || "zh-CN";

    if (liveSel) {
      liveSel.innerHTML = "";
      list.forEach((item) => {
        const opt = document.createElement("option");
        opt.value = item.code;
        const avail = hasBrowserVoiceForLang(item.code);
        const baseLbl = item.short_label || item.label || item.code;
        opt.textContent = avail === false ? `${baseLbl} (无语音包·自动普通话)` : baseLbl;
        liveSel.appendChild(opt);
      });
      if ([...liveSel.options].some((o) => o.value === chosenWeb)) {
        liveSel.value = chosenWeb;
      }
    }
    if (scSel) {
      scSel.disabled = false;
      scSel.innerHTML = "";
      if (state.unitMode === "setup_once") {
        const askOpt = document.createElement("option");
        askOpt.value = "ask_once";
        askOpt.textContent = "✨ 首次运行时弹窗选语言（推荐）";
        scSel.appendChild(askOpt);
      }
      list.forEach((item) => {
        const opt = document.createElement("option");
        opt.value = item.code;
        const scAvail = hasAppleOfflineShortcutVoiceForLang(item.code);
        const iconPrefix = (item.short_label || "").split(/\s+/)[0];
        const prefix = iconPrefix && !String(item.label || "").startsWith(iconPrefix) ? `${iconPrefix} ` : "";
        const baseScLbl = `${prefix}${item.label || item.short_label || item.code}`;
        opt.textContent = scAvail ? baseScLbl : `${baseScLbl}（未装离线包·自动普通话）`;
        scSel.appendChild(opt);
      });
      const targetScVal =
        state.unitMode !== "setup_once" && chosenSc === "ask_once"
          ? state.voiceLang || "zh-CN"
          : chosenSc;
      if ([...scSel.options].some((o) => o.value === targetScVal)) {
        scSel.value = targetScVal;
      } else {
        scSel.value = state.unitMode === "setup_once" ? "ask_once" : "zh-CN";
      }
    }
    if (state.recognition) {
      const matchProf = list.find((x) => x.code === chosenWeb);
      state.recognition.lang = (matchProf && matchProf.sr_lang) || voiceLangToBcp47Fallback(chosenWeb);
    }
  }

  function reconcileInstalledVoicePacks(showToastOnFallback) {
    let changedWeb = false;
    const curWeb = state.voiceLang || "zh-CN";
    const webAvail = hasBrowserVoiceForLang(curWeb);
    if (webAvail === false && curWeb !== "zh-CN") {
      const missingName = getLangDisplayShortName(curWeb);
      state.voiceLang = "zh-CN";
      localStorage.setItem(LS_VOICE_LANG, "zh-CN");
      changedWeb = true;
      if (showToastOnFallback) {
        showToast(`当前设备未安装「${missingName}」语音包，已自动改为标准普通话模式`);
      }
    }

    const curSc =
      state.shortcutLang ||
      (state.unitMode === "setup_once" ? "ask_once" : state.voiceLang || "zh-CN");
    if (curSc !== "ask_once" && !hasAppleOfflineShortcutVoiceForLang(curSc)) {
      state.shortcutLang = state.unitMode === "setup_once" ? "ask_once" : "zh-CN";
      localStorage.setItem(LS_SC_LANG, state.shortcutLang);
    } else if (!state.shortcutLang) {
      state.shortcutLang = curSc;
    }

    populateLanguageDropdowns(state.voiceLanguages, state.voiceLang, state.shortcutLang);
    populateVoiceOptions();
    syncShortcutBuilderUI();
    if (changedWeb) {
      refreshBrief(false);
    }
  }

  function syncShortcutBuilderUI() {
    const hostSel = el("vgHostUnitSelect");
    if (hostSel && Array.isArray(state.units) && state.units.length) {
      const curOpts = Array.from(hostSel.options).map((o) => o.value);
      const nextIds = state.units.map((u) => u.unit_id);
      if (curOpts.join(",") !== nextIds.join(",")) {
        hostSel.innerHTML = state.units
          .map((u) => `<option value="${escapeSvgHtml(u.unit_id)}">${escapeSvgHtml(u.name || u.unit_id)}</option>`)
          .join("");
      }
      if (state.unitId && nextIds.includes(state.unitId)) {
        hostSel.value = state.unitId;
      }
    }
    const openMapBtn = el("vgOpenNativeMapBtn");
    if (openMapBtn) {
      const mapLabels = {
        amap: "🧭 高德导航去大门",
        apple: " 苹果地图导航",
        baidu: "🐾 百度地图导航",
        tencent: "🐧 腾讯地图导航",
      };
      openMapBtn.textContent = mapLabels[state.mapApp] || "🧭 导航去小区大门";
    }
  }

  function populateUnitDropdown(units, currentUnitId) {
    const sel = el("vgUnitSelect");
    const manualRow = el("vgManualUnitRow");
    const manualInput = el("vgManualUnitInput");
    if (state.lockedSingleUnit) {
      sel.innerHTML = `<option value="${escapeSvgHtml(state.lockedSingleUnit.unit_id)}">${escapeSvgHtml(
        state.lockedSingleUnit.label
      )}</option>`;
      sel.disabled = true;
      manualRow.classList.add("hidden");
      return;
    }
    sel.innerHTML = "";

    let matchedInList = false;
    units.forEach((u) => {
      const opt = document.createElement("option");
      opt.value = u.unit_id;
      opt.textContent = `🏠 ${u.name} (${u.unit_id})`;
      if (u.unit_id === currentUnitId) matchedInList = true;
      sel.appendChild(opt);
    });

    if (currentUnitId && !matchedInList) {
      const customOpt = document.createElement("option");
      customOpt.value = currentUnitId;
      customOpt.textContent = `🏠 手动指定：${currentUnitId}`;
      sel.appendChild(customOpt);
    }

    const manualOpt = document.createElement("option");
    manualOpt.value = MANUAL_OPT_VAL;
    manualOpt.textContent = "✏️ 手动输入其他单元…";
    sel.appendChild(manualOpt);

    if (currentUnitId) {
      sel.value = currentUnitId;
    }
    manualRow.classList.add("hidden");
    manualInput.value = matchedInList ? "" : currentUnitId || "";
  }

  async function loadGatewayStatus() {
    const statusUrl = applyWsParam(new URL("/api/voice/status", window.location.origin));
    const res = await fetch(statusUrl.toString(), { headers: authHeaders() });
    const data = await res.json();
    const gw = data.gateway || {};
    state.preferredVoiceLang = data.preferred_voice_lang || gw.preferred_voice_lang || "";
    state.voiceLanguages = data.voice_languages || gw.voice_languages || [];
    if (!state.voiceLang) {
      state.voiceLang =
        data.default_voice_lang ||
        gw.default_voice_lang ||
        state.preferredVoiceLang ||
        "zh-CN";
    }
    if (!state.shortcutLang) {
      state.shortcutLang = hasAppleOfflineShortcutVoiceForLang(state.voiceLang)
        ? state.voiceLang
        : "zh-CN";
    }
    reconcileInstalledVoicePacks(false);

    if (data.community_name) {
      el("vgTitle").textContent = data.community_name;
    }

    const authReq = data.auth_required ?? gw.token_required;
    const isAuth = data.authorized ?? true;
    if (authReq && !isAuth) {
      el("vgAuthBar").classList.remove("hidden");
      return false;
    }
    el("vgAuthBar").classList.add("hidden");

    const srvCity = String(data.arrival_city || data.workspace?.arrival_city || gw.arrival_city || "").trim();
    if (srvCity) {
      state.arrivalCity = srvCity;
    }
    if (!state.arrivalPlace && (data.arrival_place || gw.arrival_place)) {
      state.arrivalPlace = data.arrival_place || gw.arrival_place || "";
    }
    if (isValidGeoCoord(data.arrival_lat, data.arrival_lon)) {
      state.arrivalCoords = { lat: data.arrival_lat, lon: data.arrival_lon, source: "workspace" };
    }
    state.arrivalRadiusM = Number(data.arrival_radius_m || gw.arrival_radius_m || 250);
    const mapSel = el("vgMapAppSelect");
    if (mapSel) mapSel.value = state.mapApp;

    state.units = data.units || [];
    const validUnitIds = new Set(state.units.map((u) => String(u.unit_id)));
    if (state.unitId && validUnitIds.size > 0 && !validUnitIds.has(String(state.unitId))) {
      state.unitId = "";
      localStorage.removeItem(LS_UNIT);
      showToast("原收藏单元已变更，已为您切换至默认单元");
    }
    if (!state.unitId) {
      state.unitId =
        data.default_unit_id ||
        gw.default_unit_id ||
        (state.units[0] && state.units[0].unit_id) ||
        "8-1";
    }
    populateUnitDropdown(state.units, state.unitId);

    if (data.workspace && data.workspace.brand_logo_preset && !state.visitToken) {
      setBrandSceneLogo(data.workspace.brand_logo_preset);
    }
    el("vgVehicleSelect").value = state.vehicle;
    syncRepeatButtonsUI();

    state.mobileUrl = resolveMobileViewerUrl(data.public_mobile_url || gw.public_mobile_url);
    syncMobileLinks();

    const llmBadge = el("vgLlmBadge");
    if ((data.vlm_configured ?? gw.llm_configured) && (data.llm_qa_enabled ?? gw.llm_qa_enabled)) {
      llmBadge.textContent = "✨ 自有大模型在线";
    } else {
      llmBadge.textContent = "⚡ 本地极速引擎";
    }
    state.asrConfigured = Boolean(gw.asr_configured ?? data.vlm_configured);
    state.asrModelName = String(gw.asr_model || "gpt-4o-transcribe");
    if (!state.asrMode) {
      state.asrMode = localStorage.getItem(LS_ASR_MODE) || String(gw.asr_mode || "hybrid");
    }
    syncAsrModeButtonUI();

    syncShortcutBuilderUI();
    return true;
  }

  function syncAsrModeButtonUI() {
    const btn = el("vgAsrModeBtn");
    if (!btn) return;
    btn.classList.remove("is-cloud", "is-hybrid");
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR && state.asrConfigured) {
      btn.classList.add("is-cloud");
      btn.textContent = "☁️ 云端听写";
      return;
    }
    if (state.asrMode === "cloud" && state.asrConfigured) {
      btn.classList.add("is-cloud");
      btn.textContent = "☁️ 云端听写";
    } else if (!state.asrConfigured || state.asrMode === "browser") {
      btn.textContent = "🎙️ 语音听写";
    } else {
      btn.classList.add("is-hybrid");
      btn.textContent = "🎙️ 智能听写";
    }
  }

  async function refreshBrief(speakAfterFetch, isAutoPoll = false) {
    const u = applyWsParam(new URL("/api/voice/brief", window.location.origin));
    u.searchParams.set("unit", state.unitId || "8-1");
    u.searchParams.set("repeat", String(state.repeat || 2));
    u.searchParams.set("vehicle", state.vehicle || "sedan");
    if (state.actorRole && state.actorRole !== "resident") {
      u.searchParams.set("actor_role", state.actorRole);
    }
    if (state.tagFilter) {
      u.searchParams.set("tag", state.tagFilter);
    }
    if (state.voiceLang) {
      u.searchParams.set("lang", state.voiceLang);
    }
    if ((state.excludedGroups || []).length > 0) {
      u.searchParams.set("exclude_groups", state.excludedGroups.join(","));
    }
    if (isAutoPoll) {
      u.searchParams.set("poll", "1");
    }
    u.searchParams.set("include_map", "1");
    u.searchParams.set("format", "json");

    const LS_BRIEF_LKG = `cp_vg_brief_lkg_${state.workspaceId || "default"}`;
    try {
      const reqHeaders = authHeaders();
      if (!speakAfterFetch && state.lastBriefEtag && state.mapOverview) {
        reqHeaders["If-None-Match"] = `"${state.lastBriefEtag}"`;
      }
      let res = null;
      let data = null;
      let isWeakCache = false;
      try {
        res = await fetchWithTimeout(u.toString(), { headers: reqHeaders, cache: "no-store" }, 4600);
      } catch (netErr) {
        try {
          const savedB = JSON.parse(localStorage.getItem(LS_BRIEF_LKG) || "null");
          if (savedB && savedB.payload) {
            data = savedB.payload;
            isWeakCache = true;
            el("vgLiveDot")?.classList.add("is-offline");
          } else {
            throw netErr;
          }
        } catch (_e2) {
          throw netErr;
        }
      }
      if (res) {
        if (res.status === 304 && state.mapOverview) {
          el("vgLiveDot").classList.remove("is-offline");
          return;
        }
        if (res.status === 401) {
          el("vgAuthBar").classList.remove("hidden");
          showToast("请输入站点访问口令");
          return;
        }
        const etagRaw = (res.headers.get("ETag") || "").replace(/"/g, "").trim();
        if (etagRaw) state.lastBriefEtag = etagRaw;
        isWeakCache = res.headers.get("X-Parking-Offline-Snapshot") === "1";
        data = await res.json();
        if (!isWeakCache) {
          el("vgLiveDot").classList.remove("is-offline");
          try {
            localStorage.setItem(LS_BRIEF_LKG, JSON.stringify({ ts: Date.now(), payload: data }));
          } catch (_) {}
        } else {
          el("vgLiveDot").classList.add("is-offline");
        }
      }

      const totFree = Number(data.total_effective_free || 0);
      el("vgFreeNum").textContent = String(totFree);
      el("vgFreeBadge").classList.toggle("is-full", totFree <= 0);
      if (Array.isArray(data.tag_availability)) {
        state.tagAvailability = data.tag_availability;
        renderVoiceTagAvailBar(data.tag_availability, totFree);
      }

      const recTag = el("vgRecTag");
      const rerouteBtn = el("vgRerouteFullBtn");
      const freshEl = el("vgFreshnessPill");
      const transitEl = el("vgInTransitPill");
      const aheadCnt = Number(data.in_transit_ahead ?? (data.primary && data.primary.soft_locked) ?? 0);
      if (data.primary_zone) {
        recTag.textContent = data.tag_label ? `${data.tag_label}` : "推荐";
        recTag.classList.remove("is-empty");
        el("vgBriefSummary").textContent =
          `${data.primary_zone.zone_name} · 余${data.primary_zone.effective_free}`;
        el("vgBriefWalk").textContent = `${Math.round(data.primary_zone.distance_m)}m`;
        if (transitEl) {
          transitEl.classList.toggle("hidden", aheadCnt <= 0);
          if (aheadCnt > 0) transitEl.textContent = `前方 ${aheadCnt} 车`;
        }
        if (rerouteBtn) {
          rerouteBtn.hidden = false;
          rerouteBtn.dataset.groupCode = data.primary_zone.group_code || data.primary_zone.zone_id || "";
        }
        if (freshEl) {
          freshEl.className = isWeakCache ? "cp-fresh-pill is-warn" : "cp-fresh-pill is-fresh";
          freshEl.textContent = isWeakCache ? "弱网缓存" : "实时核验";
        }
      } else {
        if (transitEl) transitEl.classList.add("hidden");
        recTag.textContent = data.tag_label ? `${data.tag_label}满` : "暂满";
        recTag.classList.add("is-empty");
        el("vgBriefSummary").textContent = data.tag_label
          ? `${data.tag_label}空余 0/${data.tag_total_spots || 0}`
          : "地面车位暂满";
        el("vgBriefWalk").textContent = data.unit_name || "";
        if (rerouteBtn) rerouteBtn.hidden = true;
        if (freshEl) {
          freshEl.className = "cp-fresh-pill is-warn";
          freshEl.textContent = "实时巡检";
        }
      }

      const prevSingle = state.latestSingleText || "";
      state.latestSingleText = data.single_text || "";
      state.latestRepeatText = data.repeat_text || "";
      state.latestSpeech = data.speech_text || data.single_text || "";

      const altWrap = el("vgAlternatives");
      const alts = data.alternatives || [];
      altWrap.textContent = alts.length
        ? `备选 ${alts[0].display_name} 余${alts[0].effective_free}`
        : "";

      if (data.ads) {
        renderVoiceAdSurfaces(data.ads);
      }
      if (data.map_overview) {
        state.mapOverview = data.map_overview;
        const hasBackdrop = Boolean(data.map_overview.site_map && data.map_overview.site_map.has_backdrop);
        if (hasBackdrop && !state.mapBackdropTouched) state.mapShowBackdrop = true;
        const bdBtn = el("vgBackdropBtn");
        if (bdBtn) {
          bdBtn.classList.toggle("hidden", !hasBackdrop);
          bdBtn.classList.toggle("is-active", hasBackdrop && state.mapShowBackdrop);
        }
        if (hasBackdrop && state.mapShowBackdrop) ensureMapBackdropLoaded();
        if (state.activePage === "live") {
          renderVoiceMapSvg();
        }
        populateGuardZoneSelects(data.map_overview.zones || []);
      } else if (state.activePage === "live") {
        refreshVoiceMap();
      }
      updateSpeakBtnUI();
      if (speakAfterFetch && (state.latestSingleText || state.latestSpeech)) {
        speakCurrentBrief();
      } else if (
        isAutoPoll &&
        state.autoBroadcast &&
        state.latestSingleText &&
        state.latestSingleText !== prevSingle &&
        !state.speaking
      ) {
        speakCurrentBrief();
      }
    } catch (_err) {
      el("vgLiveDot").classList.add("is-offline");
    }
  }

  const chatTurns = [];

  function escapeChatHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderChatHistoryUI() {
    const box = el("vgChatHistoryList");
    if (!box) return;
    box.innerHTML = chatTurns
      .map(
        (t) => `<div class="vg-chat-user-row"><div class="vg-chat-user-bubble">${escapeChatHtml(t.q)}</div></div>
        <div class="vg-answer-bubble"><p class="vg-answer-body">${escapeChatHtml(t.a)}</p></div>`
      )
      .join("");
  }

  async function askGateway(questionText) {
    const q = String(questionText || "").trim();
    if (!q) {
      showToast("请先说话或输入问题");
      return;
    }
    // Archive previous visible Q&A turn into conversation history before showing the new question!
    const prevQ = el("vgUserQuestionBubble")?.textContent || "";
    const prevA = el("vgAnswerText")?.textContent || "";
    if (prevQ && prevA && !el("vgAnswerCard")?.classList.contains("hidden")) {
      chatTurns.push({ q: prevQ, a: prevA });
      while (chatTurns.length > 5) chatTurns.shift();
      renderChatHistoryUI();
    }

    state.lastAskedQuestion = q;
    el("vgAiEmptyHint")?.classList.add("hidden");
    if (el("vgUserQuestionBubble")) el("vgUserQuestionBubble").textContent = q;
    el("vgUserQuestionRow")?.classList.remove("hidden");
    if (el("vgAskInput")) el("vgAskInput").value = "";

    const sendBtn = el("vgAskSendBtn");
    sendBtn.disabled = true;
    sendBtn.textContent = "思考…";

    try {
      let myInviteToks = [];
      try {
        const rawSaved = JSON.parse(localStorage.getItem(LS_MY_PASSES) || "[]");
        if (Array.isArray(rawSaved)) myInviteToks = rawSaved.map((x) => x && x.invite_token).filter(Boolean);
      } catch (_) {}
      if (Array.isArray(state.myInviteTokensCache) && state.myInviteTokensCache.length) {
        myInviteToks = state.myInviteTokensCache;
      }

      const askUrl = applyWsParam(new URL("/api/voice/ask", window.location.origin));
      const res = await fetchWithTimeout(
        askUrl.toString(),
        {
          method: "POST",
          headers: authHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({
            question: q,
            unit_id: state.unitId,
            vehicle_type: state.vehicle,
            tag_filter: state.tagFilter || undefined,
            voice_lang: state.voiceLang || "zh-CN",
            my_invite_tokens: myInviteToks,
          }),
        },
        6200
      );
      const data = await res.json();
      if (!res.ok) {
        showToast(data.error || "提问失败");
        return;
      }
      if (data.voice_lang && data.voice_lang !== state.voiceLang) {
        if (hasBrowserVoiceForLang(data.voice_lang) === false) {
          state.voiceLang = "zh-CN";
          localStorage.setItem(LS_VOICE_LANG, "zh-CN");
          showToast(
            `当前设备未安装「${getLangDisplayShortName(data.voice_lang)}」语音包，已自动切回标准普通话`
          );
          await refreshBrief(false);
          state.latestAnswer = state.latestSingleText || state.latestAnswer;
          el("vgAnswerText").textContent = state.latestAnswer;
        } else {
          state.voiceLang = data.voice_lang;
          localStorage.setItem(LS_VOICE_LANG, state.voiceLang);
          if (hasAppleOfflineShortcutVoiceForLang(state.voiceLang)) {
            state.shortcutLang = state.voiceLang;
            localStorage.setItem(LS_SC_LANG, state.shortcutLang);
          }
        }
        populateLanguageDropdowns(state.voiceLanguages, state.voiceLang, state.shortcutLang);
        populateVoiceOptions();
        syncShortcutBuilderUI();
      }
      state.latestAnswer = data.answer || data.speech_text || "";
      const emptyHint = el("vgAiEmptyHint");
      if (emptyHint) emptyHint.classList.add("hidden");
      el("vgAnswerCard").classList.remove("hidden");
      el("vgAnswerText").textContent = state.latestAnswer;
      renderAiMatchedAdCard(data.matched_ad || null);

      const navPoiBtn = el("vgAnswerNavPoiBtn");
      if (navPoiBtn) {
        const poiKw = String(data.nav_poi_keyword || "").trim();
        if (poiKw) {
          navPoiBtn.textContent = `🧭 搜${poiKw.slice(0, 4)}`;
          navPoiBtn.classList.remove("hidden");
          el("vgJumpToMapBtn")?.classList.add("hidden");
          navPoiBtn.onclick = () => openNearbyPoiSearch(poiKw);
        } else {
          navPoiBtn.classList.add("hidden");
          el("vgJumpToMapBtn")?.classList.remove("hidden");
        }
      }

      if (data.visitor_intent && typeof state.openCopilotWithIntent === "function") {
        state.openCopilotWithIntent(data.visitor_intent);
      }

      const eng = data.engine || data.source || "";
      const srcLabel =
        eng === "custom_llm"
          ? "✨ AI解答"
          : eng === "fast_bind" || eng === "command_bind"
          ? "📌 已切单元"
          : "⚡ 实时播报";
      el("vgAnswerSource").textContent = srcLabel;
      const stgChat = el("vgAiChatStage");
      if (stgChat) {
        requestAnimationFrame(() => {
          stgChat.scrollTop = stgChat.scrollHeight;
        });
      }

      if (data.unit_id && data.unit_id !== state.unitId) {
        state.unitId = data.unit_id;
        localStorage.setItem(LS_UNIT, state.unitId);
        populateUnitDropdown(state.units, state.unitId);
        syncMobileLinks();
        syncShortcutBuilderUI();
        refreshBrief(false);
      }
      speakText(state.latestAnswer);
    } catch (err) {
      showToast("网络请求异常：" + err.message);
    } finally {
      sendBtn.disabled = false;
      sendBtn.textContent = "发送";
    }
  }

  function setupSpeechRecognition() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    const micBtn = el("vgMicBtn");
    const micLabel = el("vgMicLabel");
    const asrBtn = el("vgAsrModeBtn");
    let mediaRecorder = null;
    let mediaStream = null;
    let audioChunks = [];
    let autoStopTimer = null;

    if (asrBtn) {
      asrBtn.addEventListener("click", () => {
        if (!state.asrConfigured) {
          state.localDictationNote = !state.localDictationNote;
          syncAsrModeButtonUI();
          showToast("当前为浏览器本地零延迟听写（¥0成本）；如需方言与嘈杂环境抗噪，可在管理端配置 gpt-4o-transcribe");
          return;
        }
        const order = ["hybrid", "cloud", "browser"];
        const curIdx = Math.max(0, order.indexOf(state.asrMode || "hybrid"));
        state.asrMode = order[(curIdx + 1) % order.length];
        localStorage.setItem(LS_ASR_MODE, state.asrMode);
        syncAsrModeButtonUI();
        showToast(
          state.asrMode === "cloud"
            ? `☁️ 已切换至云端 ${state.asrModelName || "gpt-4o-transcribe"} 高准识别`
            : state.asrMode === "browser"
            ? "⚡ 已切换至纯浏览器本地语音听写"
            : `🎙️ 已启用混合双擎（本地优先 + ${state.asrModelName || "gpt-4o-transcribe"} 自动兜底）`
        );
      });
    }

    let vadAudioCtx = null;
    let vadRafId = null;
    const cleanupVad = () => {
      if (vadRafId) {
        cancelAnimationFrame(vadRafId);
        vadRafId = null;
      }
      if (vadAudioCtx) {
        try {
          vadAudioCtx.close();
        } catch (_) {}
        vadAudioCtx = null;
      }
    };

    const stopCloudRecorder = () => {
      cleanupVad();
      if (autoStopTimer) {
        clearTimeout(autoStopTimer);
        autoStopTimer = null;
      }
      if (mediaRecorder && mediaRecorder.state !== "inactive") {
        try {
          mediaRecorder.stop();
        } catch (_e) {}
      }
    };

    const startCloudMediaRecorder = async () => {
      if (!state.asrConfigured) {
        el("vgAskInput")?.focus();
        showToast(
          isWeChatBrowser()
            ? "请点键盘右下角「语音」直接说话输入"
            : "当前未配置云端转写密钥，请使用输入法语音输入"
        );
        return;
      }
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {
        el("vgAskInput").focus();
        showToast("请点键盘右下角「语音」直接说话输入");
        return;
      }
      try {
        stopSpeaking();
        mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
          ? "audio/webm;codecs=opus"
          : MediaRecorder.isTypeSupported("audio/mp4")
          ? "audio/mp4"
          : "";
        mediaRecorder = mime ? new MediaRecorder(mediaStream, { mimeType: mime }) : new MediaRecorder(mediaStream);
        audioChunks = [];
        state.recording = true;
        micBtn.classList.add("recording");
        micLabel.textContent = "请说话…";

        // WebAudio RMS Silence Endpoint Detector (1.8s silence after speech auto-submits!)
        const AC = window.AudioContext || window.webkitAudioContext;
        if (AC) {
          try {
            vadAudioCtx = new AC();
            const srcNode = vadAudioCtx.createMediaStreamSource(mediaStream);
            const analyser = vadAudioCtx.createAnalyser();
            analyser.fftSize = 512;
            srcNode.connect(analyser);
            const buf = new Uint8Array(analyser.fftSize);
            let heardSpeech = false;
            let lastVoiceTs = Date.now();
            const pollVad = () => {
              if (!state.recording) return;
              analyser.getByteTimeDomainData(buf);
              let sumSq = 0;
              for (let i = 0; i < buf.length; i++) {
                const v = (buf[i] - 128) / 128;
                sumSq += v * v;
              }
              const rms = Math.sqrt(sumSq / buf.length);
              if (rms > 0.024) {
                heardSpeech = true;
                lastVoiceTs = Date.now();
                micLabel.textContent = "收音中·点完";
              } else if (heardSpeech && Date.now() - lastVoiceTs >= 1850) {
                stopCloudRecorder();
                return;
              }
              vadRafId = requestAnimationFrame(pollVad);
            };
            vadRafId = requestAnimationFrame(pollVad);
          } catch (_) {}
        }

        mediaRecorder.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) audioChunks.push(ev.data);
        };
        mediaRecorder.onstop = async () => {
          cleanupVad();
          state.recording = false;
          micBtn.classList.remove("recording");
          if (mediaStream) {
            mediaStream.getTracks().forEach((t) => t.stop());
            mediaStream = null;
          }
          if (!audioChunks.length) {
            micLabel.textContent = "说话";
            return;
          }
          const actualMime = (mediaRecorder && mediaRecorder.mimeType) || mime || "audio/webm";
          const blob = new Blob(audioChunks, { type: actualMime });
          micLabel.textContent = "转写中…";
          micBtn.disabled = true;
          try {
            const b64 = await new Promise((resolve, reject) => {
              const reader = new FileReader();
              reader.onloadend = () => resolve(String(reader.result || ""));
              reader.onerror = reject;
              reader.readAsDataURL(blob);
            });
            const trUrl = applyWsParam(new URL("/api/voice/transcribe", window.location.origin));
            const resp = await fetch(trUrl.toString(), {
              method: "POST",
              headers: authHeaders({ "Content-Type": "application/json" }),
              body: JSON.stringify({
                audio_base64: b64,
                mime_type: actualMime,
                language: state.voiceLang || "zh-CN",
              }),
            });
            const trData = await resp.json();
            if (resp.ok && trData.ok && trData.text) {
              el("vgAskInput").value = trData.text;
              askGateway(trData.text);
            } else {
              showToast(trData.error || "未听清语音，请重试或直接输入");
            }
          } catch (_err) {
            showToast("云端语音转写网络异常，请重试");
          } finally {
            micBtn.disabled = false;
            micLabel.textContent = "说话";
          }
        };
        mediaRecorder.start();
        autoStopTimer = setTimeout(stopCloudRecorder, 14000);
      } catch (_permErr) {
        state.recording = false;
        micBtn.classList.remove("recording");
        micLabel.textContent = "说话";
        showToast("请允许浏览器麦克风权限，或使用键盘语音输入");
      }
    };

    const rec = SR ? new SR() : null;
    if (rec) {
      rec.lang = "zh-CN";
      rec.continuous = true;
      rec.interimResults = true;
      rec.maxAlternatives = 1;
      let gotResult = false;
      let accTranscript = "";
      let pauseCommitTimer = null;
      const clearPauseTimer = () => {
        if (pauseCommitTimer) {
          clearTimeout(pauseCommitTimer);
          pauseCommitTimer = null;
        }
      };
      const commitRecognizedQuestion = () => {
        clearPauseTimer();
        const finalTxt = String(accTranscript || el("vgAskInput")?.value || "").trim();
        accTranscript = "";
        try {
          rec.stop();
        } catch (_) {}
        if (finalTxt && !gotResult) {
          gotResult = true;
          el("vgAskInput").value = finalTxt;
          askGateway(finalTxt);
        }
      };

      rec.onstart = () => {
        gotResult = false;
        accTranscript = "";
        state.recording = true;
        micBtn.classList.add("recording");
        micLabel.textContent = "聆听中";
      };
      rec.onend = () => {
        clearPauseTimer();
        state.recording = false;
        micBtn.classList.remove("recording");
        micLabel.textContent = "说话";
        if (!gotResult && accTranscript.trim()) {
          const tailTxt = accTranscript.trim();
          accTranscript = "";
          gotResult = true;
          el("vgAskInput").value = tailTxt;
          askGateway(tailTxt);
        }
      };
      rec.onerror = (ev) => {
        clearPauseTimer();
        state.recording = false;
        micBtn.classList.remove("recording");
        micLabel.textContent = "说话";
        const errType = String((ev && ev.error) || "").toLowerCase();
        if (
          state.asrConfigured &&
          state.asrMode !== "browser" &&
          (errType === "network" || errType === "service-not-allowed" || errType === "language-not-supported")
        ) {
          showToast(`本地听写受限，已自动切至云端 ${state.asrModelName || "gpt-4o-transcribe"}…`);
          startCloudMediaRecorder();
          return;
        }
        if (!gotResult && !accTranscript.trim()) {
          showToast("未听清语音，请重试或直接输入");
        }
      };
      rec.onresult = (ev) => {
        let fullStr = "";
        for (let i = 0; i < (ev.results ? ev.results.length : 0); i++) {
          fullStr += ev.results[i][0]?.transcript || "";
        }
        if (fullStr.trim()) {
          accTranscript = fullStr.trim();
          if (el("vgAskInput")) el("vgAskInput").value = accTranscript;
          // 2.2s thinking-pause buffer: user can pause to recall unit/plate without premature cutoff!
          clearPauseTimer();
          pauseCommitTimer = setTimeout(commitRecognizedQuestion, 2200);
        }
      };
      state.recognition = rec;
    }

    // Support BOTH tap-to-toggle AND WeChat-style push-to-talk (hold >340ms -> release to send)
    let pttDownTs = 0;
    let suppressNextClick = false;
    micBtn.addEventListener("pointerdown", () => {
      if (!state.recording) pttDownTs = Date.now();
    });
    micBtn.addEventListener("pointerup", () => {
      if (pttDownTs > 0 && Date.now() - pttDownTs >= 340 && state.recording) {
        suppressNextClick = true;
        pttDownTs = 0;
        if (mediaRecorder && mediaRecorder.state !== "inactive") stopCloudRecorder();
        else if (rec) {
          try {
            rec.stop();
          } catch (_) {}
        }
      } else {
        pttDownTs = 0;
      }
    });

    micBtn.addEventListener("click", () => {
      if (suppressNextClick) {
        suppressNextClick = false;
        return;
      }
      if (state.recording) {
        if (mediaRecorder && mediaRecorder.state !== "inactive") {
          stopCloudRecorder();
        } else if (rec) {
          try {
            rec.stop();
          } catch (_e) {}
        }
        return;
      }
      const preferCloud = (state.asrMode === "cloud" && state.asrConfigured) || !rec;
      if (preferCloud) {
        startCloudMediaRecorder();
      } else {
        stopSpeaking();
        try {
          rec.lang = state.voiceLang === "en-US" ? "en-US" : state.voiceLang === "zh-HK" ? "yue-Hant-HK" : "zh-CN";
          rec.start();
        } catch (_e) {
          if (state.asrConfigured) startCloudMediaRecorder();
        }
      }
    });
  }

  function switchPlatformTab(platform) {
    const isAndroid = platform === "android";
    document.querySelectorAll("#vgPlatformTabs .vg-seg-btn").forEach((btn) => {
      const active = btn.getAttribute("data-platform") === platform;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    el("vgPanelApple")?.classList.toggle("hidden", isAndroid);
    el("vgPanelAndroid")?.classList.toggle("hidden", !isAndroid);
  }

  // ---------------------------------------------------------------------------
  // Custom Reusable Quick Questions (Persisted per Workspace)
  // ---------------------------------------------------------------------------

  function renderCustomChips() {
    const wrap = el("vgCustomChipsList");
    if (!wrap) return;
    wrap.innerHTML = "";
    state.customChips.forEach((qText, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "vg-chip vg-chip-custom";
      btn.setAttribute("data-q", qText);
      btn.title = qText;

      const labelSpan = document.createElement("span");
      labelSpan.textContent = qText.length > 16 ? `${qText.slice(0, 15)}…` : qText;

      const delSpan = document.createElement("span");
      delSpan.className = "vg-chip-del";
      delSpan.textContent = "×";
      delSpan.title = "删除该常用问题";
      delSpan.addEventListener("click", (ev) => {
        ev.stopPropagation();
        state.customChips.splice(idx, 1);
        localStorage.setItem(LS_CUSTOM_CHIPS, JSON.stringify(state.customChips));
        renderCustomChips();
        showToast("已移除自定义问题");
      });

      btn.appendChild(labelSpan);
      btn.appendChild(delSpan);
      btn.addEventListener("click", () => {
        el("vgAskInput").value = qText;
        askGateway(qText);
      });
      wrap.appendChild(btn);
    });
  }

  function addCustomQuestionChip(rawText) {
    const clean = String(rawText || "").trim().slice(0, 120);
    if (!clean) {
      showToast("请输入要保存的常用问题");
      return false;
    }
    if (state.customChips.includes(clean)) {
      showToast("该常用问题已存在");
      return true;
    }
    state.customChips.push(clean);
    if (state.customChips.length > 12) {
      state.customChips = state.customChips.slice(-12);
    }
    localStorage.setItem(LS_CUSTOM_CHIPS, JSON.stringify(state.customChips));
    renderCustomChips();
    showToast("✅ 已添加为常用快捷问题，下次点击即可提问");
    return true;
  }

  // ---------------------------------------------------------------------------
  // Native Apple Maps / Local Map Address Autocomplete & Geolocation Picker
  // ---------------------------------------------------------------------------

  function syncSelectedPlaceMetaUI() {
    const metaEl = el("vgSelectedPlaceMeta");
    if (!metaEl) return;
    if (state.arrivalPlace && state.arrivalCoords) {
      metaEl.textContent = `📍 已锁定本地地图坐标 (${state.arrivalCoords.lat.toFixed(4)}, ${state.arrivalCoords.lon.toFixed(4)})`;
    } else if (state.arrivalPlace) {
      metaEl.textContent = `📍 当前地址：${state.arrivalPlace}`;
    } else {
      metaEl.textContent = "输入关键字即可从  本地地图检索小区大门/停车场入口";
    }
  }

  function hidePlaceDropdown() {
    const dd = el("vgPlaceDropdown");
    if (dd) dd.classList.add("hidden");
  }

  function renderPlaceDropdown(places) {
    const dd = el("vgPlaceDropdown");
    if (!dd) return;
    dd.innerHTML = "";
    if (!places || !places.length) {
      dd.classList.add("hidden");
      return;
    }
    places.forEach((p) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "vg-place-option";
      btn.setAttribute("role", "option");

      const main = document.createElement("div");
      main.className = "vg-place-opt-main";
      const t = document.createElement("span");
      t.className = "vg-place-opt-title";
      t.textContent = `📍 ${p.title || ""}`;
      const sub = document.createElement("span");
      sub.className = "vg-place-opt-sub";
      sub.textContent = p.subtitle || p.full_address || "";
      main.appendChild(t);
      if (sub.textContent) main.appendChild(sub);

      const tag = document.createElement("span");
      tag.className = "vg-place-opt-tag";
      tag.textContent = p.source === "apple_maps" ? " 本地地图" : "地图地址";

      btn.appendChild(main);
      btn.appendChild(tag);
      btn.addEventListener("click", () => {
        const chosenText = p.title || p.full_address || "";
        state.arrivalPlace = chosenText;
        if (el("vgArrivalPlaceInput")) el("vgArrivalPlaceInput").value = chosenText;
        localStorage.setItem(LS_SC_ARRIVAL_PLACE, state.arrivalPlace);
        if (isValidGeoCoord(p.lat, p.lon)) {
          state.arrivalCoords = { lat: p.lat, lon: p.lon, source: p.source || "" };
          localStorage.setItem(LS_SC_ARRIVAL_COORDS, JSON.stringify(state.arrivalCoords));
        } else {
          state.arrivalCoords = null;
          localStorage.removeItem(LS_SC_ARRIVAL_COORDS);
        }
        hidePlaceDropdown();
        syncSelectedPlaceMetaUI();
        syncShortcutBuilderUI();
        copyToClipboard(chosenText, `已选定并复制「${chosenText}」`);
      });
      dd.appendChild(btn);
    });
    dd.classList.remove("hidden");
  }

  async function queryLocalMapPlaces(qStr) {
    const clean = String(qStr || "").trim();
    if (clean.length < 2) {
      hidePlaceDropdown();
      return;
    }
    try {
      const u = applyWsParam(new URL("/api/voice/places", window.location.origin));
      u.searchParams.set("q", clean);
      const res = await fetch(u.toString(), { headers: authHeaders() });
      if (!res.ok) return;
      const data = await res.json();
      renderPlaceDropdown(data.places || []);
    } catch (_e) {}
  }

  function showGeoPermissionGuide(kind) {
    const box = el("vgGeoPermGuide");
    const txt = el("vgGeoPermGuideText");
    if (!box || !txt) return;
    const ua = navigator.userAgent || "";
    const isIOS = /iphone|ipad|ipod/i.test(ua);
    const isChromeIOS = /crios/i.test(ua);
    const isAndroid = /android/i.test(ua);

    if (kind === "insecure_http") {
      txt.innerHTML =
        "<strong>🔒 局域网 HTTP 网页定位受浏览器安全保护限制：</strong><br>" +
        "苹果/谷歌规定仅 <code>HTTPS</code> 域名网页可直接读取手机 GPS（绑定 Cloudflare 域名后即可自动定位）。<br>" +
        "👉 <strong>当前最快方式：</strong>直接在上方输入框打字搜索小区名，或点下方按钮打开您手机上的<strong>高德/苹果/百度地图</strong>选点复制！";
    } else if (isIOS && isChromeIOS) {
      txt.innerHTML =
        "<strong>📍 开启 iPhone Chrome 位置权限步骤：</strong><br>" +
        "打开 iPhone 系统<strong>「设置 → App → Chrome → 位置」</strong>，勾选<strong>「使用 App 期间」</strong>并打开「精确位置」，返回本页再点定位即可。";
    } else if (isIOS) {
      txt.innerHTML =
        "<strong>📍 开启 iPhone Safari 位置权限步骤：</strong><br>" +
        "打开 iPhone 系统<strong>「设置 → 隐私与安全性 → 定位服务 → Safari 网站」</strong>，勾选<strong>「使用 App 期间」</strong>（或在地址栏点「大小/设置」图标 → 位置 → 允许）。";
    } else if (isAndroid) {
      txt.innerHTML =
        "<strong>📍 开启安卓浏览器位置权限步骤：</strong><br>" +
        "点击浏览器地址栏左侧<strong>「🔒 锁图标 / 站点设置」→「权限」→ 开启「位置信息」</strong>（同时确认系统下拉控制中心已开启 GPS 定位）。";
    } else {
      txt.innerHTML =
        "<strong>📍 开启浏览器位置权限步骤：</strong><br>" +
        "请在系统「设置 → 隐私与安全性 → 定位服务」中允许当前浏览器访问位置，或直接输入小区名称检索标准地址。";
    }
    box.classList.remove("hidden");
  }

  function locateCurrentAddress() {
    if (!window.isSecureContext && !/^(localhost|127\.0\.0\.1)$/i.test(window.location.hostname)) {
      showGeoPermissionGuide("insecure_http");
      return;
    }
    if (!navigator.geolocation) {
      showGeoPermissionGuide("unsupported");
      return;
    }
    const btn = el("vgLocateMeBtn");
    btn.disabled = true;
    btn.textContent = "定位中…";
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          el("vgGeoPermGuide")?.classList.add("hidden");
          const lat = pos.coords.latitude;
          const lon = pos.coords.longitude;
          const u = applyWsParam(new URL("/api/voice/places", window.location.origin));
          u.searchParams.set("lat", String(lat));
          u.searchParams.set("lon", String(lon));
          const res = await fetch(u.toString(), { headers: authHeaders() });
          const data = await res.json();
          const places = data.places || [];
          if (places.length) {
            const p0 = places[0];
            state.arrivalPlace = p0.title || p0.full_address || "";
            state.arrivalCoords = { lat, lon, source: p0.source || "" };
            if (el("vgArrivalPlaceInput")) el("vgArrivalPlaceInput").value = state.arrivalPlace;
            localStorage.setItem(LS_SC_ARRIVAL_PLACE, state.arrivalPlace);
            localStorage.setItem(LS_SC_ARRIVAL_COORDS, JSON.stringify(state.arrivalCoords));
            syncSelectedPlaceMetaUI();
            syncShortcutBuilderUI();
            if (places.length > 1) renderPlaceDropdown(places);
            showToast(`📍 已定位：${state.arrivalPlace}`);
          } else {
            showToast("已获取坐标，请输入小区名称选择精确大门");
          }
        } catch (_e) {
          showToast("逆地理编码失败，请直接输入小区名称检索");
        } finally {
          btn.disabled = false;
          btn.textContent = "📍 定位";
        }
      },
      (err) => {
        btn.disabled = false;
        btn.textContent = "📍 定位";
        if (err && err.code === 1) {
          showGeoPermissionGuide("denied");
        } else {
          showToast("定位超时，可直接输入小区名称搜索或打开手机地图");
        }
      },
      { enableHighAccuracy: true, timeout: 6500 }
    );
  }

  // WGS-84 -> GCJ-02 conversion for Amap / Tencent / Baidu accuracy in Mainland China
  function wgs84ToGcj02(lat, lon) {
    if (lon < 72.004 || lon > 137.8347 || lat < 0.8293 || lat > 55.8271) {
      return { lat, lon };
    }
    const a = 6378245.0;
    const ee = 0.00669342162296594323;
    const transformLat = (x, y) => {
      let ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * Math.sqrt(Math.abs(x));
      ret += ((20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0) / 3.0;
      ret += ((20.0 * Math.sin(y * Math.PI) + 40.0 * Math.sin((y / 3.0) * Math.PI)) * 2.0) / 3.0;
      ret += ((160.0 * Math.sin((y / 12.0) * Math.PI) + 320 * Math.sin((y * Math.PI) / 30.0)) * 2.0) / 3.0;
      return ret;
    };
    const transformLon = (x, y) => {
      let ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * Math.sqrt(Math.abs(x));
      ret += ((20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0) / 3.0;
      ret += ((20.0 * Math.sin(x * Math.PI) + 40.0 * Math.sin((x / 3.0) * Math.PI)) * 2.0) / 3.0;
      ret += ((150.0 * Math.sin((x / 12.0) * Math.PI) + 300.0 * Math.sin((x / 30.0) * Math.PI)) * 2.0) / 3.0;
      return ret;
    };
    let dLat = transformLat(lon - 105.0, lat - 35.0);
    let dLon = transformLon(lon - 105.0, lat - 35.0);
    const radLat = (lat / 180.0) * Math.PI;
    let magic = Math.sin(radLat);
    magic = 1 - ee * magic * magic;
    const sqrtMagic = Math.sqrt(magic);
    dLat = (dLat * 180.0) / (((a * (1 - ee)) / (magic * sqrtMagic)) * Math.PI);
    dLon = (dLon * 180.0) / ((a / sqrtMagic) * Math.cos(radLat) * Math.PI);
    return { lat: lat + dLat, lon: lon + dLon };
  }

  function launchExternalMapUrl(destName, coordsObj, appChoice, cityHint) {
    const cleanName = String(destName || "停车场").trim() || "停车场";
    const rawCity = String(
      cityHint ||
        state.arrivalCity ||
        state.mapOverview?.arrival_city ||
        state.mapOverview?.workspace?.arrival_city ||
        ""
    )
      .trim()
      .replace(/市$/, "");
    const regionVal = rawCity && rawCity !== "全国" ? rawCity : "全国";
    const qualifiedName =
      rawCity && rawCity !== "全国" && !cleanName.includes(rawCity) ? `${rawCity}${cleanName}` : cleanName;
    const encQ = encodeURIComponent(qualifiedName);
    const encRegion = encodeURIComponent(regionVal);
    const ua = navigator.userAgent || "";
    const isWeChat = isWeChatBrowser();
    const isIOS = /iphone|ipad|ipod/i.test(ua);
    const isAndroid = /android/i.test(ua);
    const isMac = /macintosh|mac os/i.test(ua) && !isIOS;
    const isMobile = isIOS || isAndroid || isWeChat;
    const app = appChoice || state.mapApp || "amap";

    let gcj = null;
    if (coordsObj && isValidGeoCoord(coordsObj.lat, coordsObj.lon)) {
      gcj =
        coordsObj.source === "osm_map"
          ? wgs84ToGcj02(coordsObj.lat, coordsObj.lon)
          : { lat: coordsObj.lat, lon: coordsObj.lon };
    }

    const openUrlReliably = (targetUrl) => {
      if (isMobile) {
        // Synchronous navigation inside user gesture: 100% immune to WeChat & iOS/Android popup blockers,
        // triggers Universal Links / App Links when the map app is installed, and opens H5 web map if not!
        window.location.href = targetUrl;
        return;
      }
      const win = window.open(targetUrl, "_blank", "noopener");
      if (!win) {
        window.location.href = targetUrl;
      }
    };

    if (app === "apple") {
      const llPart = gcj ? `&ll=${gcj.lat},${gcj.lon}` : "";
      if ((isIOS || isMac) && !isWeChat) {
        window.location.href = `maps://?q=${encQ}${llPart}`;
      } else {
        openUrlReliably(`https://maps.apple.com/?q=${encQ}${llPart}`);
      }
      return;
    }

    if (app === "baidu") {
      const baiduWeb = gcj
        ? `https://api.map.baidu.com/marker?location=${gcj.lat},${gcj.lon}&title=${encQ}&content=${encQ}&coord_type=gcj02&output=html&src=webapp.community.parking`
        : `https://api.map.baidu.com/place/search?query=${encQ}&region=${encRegion}&output=html&src=webapp.community.parking`;
      openUrlReliably(baiduWeb);
      return;
    }

    if (app === "tencent") {
      const qqWeb = gcj
        ? `https://apis.map.qq.com/uri/v1/marker?marker=coord:${gcj.lat},${gcj.lon};title:${encQ}&referer=CommunityParking`
        : `https://apis.map.qq.com/uri/v1/search?keyword=${encQ}&region=${encRegion}&referer=CommunityParking`;
      openUrlReliably(qqWeb);
      return;
    }

    // Default: Amap (`amap`) — official Universal Link + H5 Web Map (`callnative=1` auto-wakes Amap App!)
    const amapCityParam = rawCity && rawCity !== "全国" ? `&city=${encodeURIComponent(rawCity)}` : "";
    const amapWeb = gcj
      ? `https://uri.amap.com/marker?position=${gcj.lon},${gcj.lat}&name=${encQ}&coordinate=gaode&src=CommunityParking&callnative=1`
      : `https://uri.amap.com/search?keyword=${encQ}${amapCityParam}&view=map&src=CommunityParking&callnative=1`;
    openUrlReliably(amapWeb);
  }

  function openSelectedMapApp() {
    const rawSite = String(el("vgTitle")?.textContent || "").split(/[·.．｜|\-—\s]/)[0].trim();
    const gatesPool =
      (Array.isArray(state.wayfindingGates) && state.wayfindingGates.length ? state.wayfindingGates : null) ||
      (state.mapOverview && state.mapOverview.topology && state.mapOverview.topology.gates) ||
      [];
    const nearGate = gatesPool.find((g) => g && g.is_nearest) || gatesPool[0] || null;
    const gateName = nearGate && nearGate.name ? String(nearGate.name).trim() : "";
    const siteWithGate =
      rawSite && gateName && !rawSite.includes(gateName) ? `${rawSite}${gateName}` : rawSite || gateName;
    const manualInpVal = el("vgArrivalPlaceInput")?.value || "";
    const q = (state.arrivalPlace || manualInpVal || siteWithGate || "停车场").trim();

    let effCoords =
      state.arrivalCoords && isValidGeoCoord(state.arrivalCoords.lat, state.arrivalCoords.lon)
        ? state.arrivalCoords
        : null;
    if (!effCoords && nearGate && isValidGeoCoord(nearGate.lat, nearGate.lon)) {
      effCoords = { lat: nearGate.lat, lon: nearGate.lon, source: "gate_gps" };
    }
    launchExternalMapUrl(q, effCoords, state.mapApp || "amap", state.arrivalCity);
  }

  // Universal Clipboard Copy — works on BOTH HTTPS and LAN HTTP (`http://192.168.x.x`) across Android & iOS!
  async function copyToClipboard(text, okMsg, fallbackInputEl) {
    const clean = String(text || "").trim();
    if (!clean) return;

    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(clean);
        showToast(okMsg);
        return;
      } catch (_e) {}
    }

    // Synchronous textarea fallback for LAN HTTP (`http://192.168.x.x`) on Android Chrome / Vivo / Xiaomi / iOS
    let copied = false;
    const ta = document.createElement("textarea");
    ta.value = clean;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.top = "0";
    ta.style.left = "-9999px";
    ta.style.fontSize = "16px";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    try {
      ta.focus();
      ta.select();
      ta.setSelectionRange(0, clean.length);
      copied = Boolean(document.execCommand("copy"));
    } catch (_err) {
      copied = false;
    }
    document.body.removeChild(ta);

    if (copied) {
      showToast(okMsg);
      return;
    }

    if (fallbackInputEl && fallbackInputEl.select) {
      fallbackInputEl.focus();
      fallbackInputEl.select();
      try {
        if (document.execCommand("copy")) {
          showToast(okMsg);
          return;
        }
      } catch (_e2) {}
      showToast("已全选链接，点击弹出菜单「复制」即可");
    } else {
      showToast("复制受限，可点击「当面扫码/亮码」直接展示二维码");
    }
  }

  function bindEvents() {
    const fontBtn = el("vgFontScaleBtn");
    if (fontBtn) {
      const syncVgAa = () => {
        fontBtn.textContent = state.fontScale === "xl" ? "Aa+" : state.fontScale === "lg" ? "Aa·" : "Aa";
      };
      syncVgAa();
      fontBtn.addEventListener("click", () => {
        const order = ["md", "lg", "xl"];
        const next = order[(order.indexOf(state.fontScale || "md") + 1) % order.length];
        state.fontScale = next;
        document.documentElement.classList.remove("font-scale-lg", "font-scale-xl");
        if (next === "lg" || next === "xl") document.documentElement.classList.add(`font-scale-${next}`);
        localStorage.setItem(LS_FONT_SCALE, next);
        syncVgAa();
        showToast(
          next === "xl"
            ? "已切换：特大字号（关键阅读放大 · 导航锁死）"
            : next === "lg"
            ? "已切换：大字模式（关键阅读放大）"
            : "已恢复：标准字号"
        );
      });
    }

    el("vgSharePortalBtn")?.addEventListener("click", async () => {
      const comm = (el("vgTitle")?.textContent || "本小区").split("·")[0].trim();
      const shareU = applyWsParam(new URL(window.location.pathname || "/", window.location.origin));
      if (state.unitId) shareU.searchParams.set("unit", state.unitId);
      const cardText = [
        `【${comm} · 车载语音寻位与来访通行】`,
        `🔊 打开即播离单元门最近空车位（支持新能源寻桩、车载免唤醒伴航与业主 3 秒生成访客码）：`,
        shareU.toString(),
      ].join("\n");
      if (!isWeChatBrowser() && navigator.share) {
        try {
          await navigator.share({ title: `${comm} · 实时寻位与来访通行`, text: cardText, url: shareU.toString() });
          return;
        } catch (err) {
          if (err && err.name === "AbortError") return;
        }
      }
      copyToClipboard(
        cardText,
        isWeChatBrowser()
          ? "已复制分享卡片！可点右上角 ··· 发送给朋友"
          : "已复制小区专属分享卡片，可直接粘贴发送"
      );
    });

    // PWA "Add to Home Screen" Native App Icon Installer & WeChat/iOS/Android Guide
    let deferredInstallPrompt = null;
    window.addEventListener("beforeinstallprompt", (e) => {
      e.preventDefault();
      deferredInstallPrompt = e;
      el("vgPwaNativeInstallBtn")?.classList.remove("hidden");
    });
    const closeAddHomeModal = () => el("vgAddHomeModal")?.classList.add("hidden");
    el("vgCloseAddHomeBtn")?.addEventListener("click", closeAddHomeModal);
    el("vgAddHomeBackdrop")?.addEventListener("click", closeAddHomeModal);
    el("vgAddHomeAppBtn")?.addEventListener("click", () => {
      const commShort = (el("vgTitle")?.textContent || "邻里寻位").split(/[·.．\s]+/)[0].trim() || "邻里寻位";
      if (el("vgPwaAppNamePreview")) el("vgPwaAppNamePreview").textContent = `${commShort} · 寻位通行`;
      const ua = navigator.userAgent || "";
      const isIOS = /iphone|ipad|ipod/i.test(ua);
      const stepBox = el("vgPwaStepGuide");
      if (stepBox) {
        if (isWeChatBrowser()) {
          stepBox.innerHTML = [
            `<div class="vg-pwa-step"><strong>第 1 步：</strong>轻触微信右上角 <strong>···</strong>，选择<strong>「在默认浏览器打开」</strong>（Safari 或系统浏览器）。</div>`,
            `<div class="vg-pwa-step"><strong>第 2 步：</strong>在浏览器中点${isIOS ? "底部 <strong>分享图标 ⬆️ → 添加到主屏幕</strong>" : "菜单 <strong>添加到桌面 / 安装应用</strong>"}，桌面即生成独立圆角图标，并自动解锁完整本地音色与系统分享！</div>`,
          ].join("");
        } else if (isIOS) {
          stepBox.innerHTML = [
            `<div class="vg-pwa-step"><strong>iPhone 装到桌面两步即成：</strong><br/>1. 轻触 Safari 底部工具栏中间的<strong>「分享图标 ⬆️」</strong>；<br/>2. 向上轻滑菜单，点选<strong>「添加到主屏幕」</strong>即可生成独立圆角 App 图标。</div>`,
          ].join("");
        } else if (deferredInstallPrompt) {
          stepBox.innerHTML = `<div class="vg-pwa-step">当前浏览器支持原生桌面安装，点击下方<strong>「一键安装到手机桌面」</strong>即可生成独立图标。</div>`;
        } else {
          stepBox.innerHTML = `<div class="vg-pwa-step">轻触浏览器右上角或底部菜单 <strong>⋮ / ≡</strong>，选择<strong>「添加到主屏幕 / 安装应用」</strong>即可在桌面生成独立圆角 App 图标。</div>`;
        }
      }
      el("vgPwaNativeInstallBtn")?.classList.toggle("hidden", !deferredInstallPrompt);
      el("vgAddHomeModal")?.classList.remove("hidden");
    });
    el("vgPwaNativeInstallBtn")?.addEventListener("click", async () => {
      if (!deferredInstallPrompt) return;
      deferredInstallPrompt.prompt();
      try { await deferredInstallPrompt.userChoice; } catch (_) {}
      deferredInstallPrompt = null;
      closeAddHomeModal();
    });
    el("vgPwaCopyBrowserUrlBtn")?.addEventListener("click", () => {
      const u = applyWsParam(new URL(window.location.pathname || "/", window.location.origin));
      if (state.unitId) u.searchParams.set("unit", state.unitId);
      copyToClipboard(u.toString(), "已复制本小区网址，可打开 Safari / 系统浏览器粘贴访问并添加到主屏幕");
    });

    el("vgPageTabs").addEventListener("click", (ev) => {
      const btn = ev.target.closest(".vg-page-tab");
      if (!btn) return;
      switchPage(btn.getAttribute("data-page") || "live");
    });

    el("vgSaveTokenBtn").addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      const origTxt = btn.textContent;
      btn.disabled = true;
      btn.textContent = "验证中…";
      state.token = el("vgTokenInput").value.trim();
      localStorage.setItem(LS_TOKEN, state.token);
      try {
        const ok = await loadGatewayStatus();
        if (ok) {
          showToast("✅ 口令验证通过");
          await refreshBrief(false);
        } else {
          showToast("❌ 口令不正确，请重新核对");
        }
      } catch (_err) {
        showToast("⚠️ 网络异常，请稍后重试");
      } finally {
        btn.disabled = false;
        btn.textContent = origTxt;
      }
    });

    el("vgUnitSelect").addEventListener("change", (e) => {
      const val = e.target.value;
      if (val === MANUAL_OPT_VAL) {
        el("vgManualUnitRow").classList.remove("hidden");
        el("vgManualUnitInput").focus();
        return;
      }
      el("vgManualUnitRow").classList.add("hidden");
      state.unitId = val;
      state.excludedGroups = [];
      localStorage.setItem(LS_UNIT, state.unitId);
      syncMobileLinks();
      syncShortcutBuilderUI();
      refreshBrief(true);
      if (typeof state.refreshTodayFn === "function") state.refreshTodayFn(false, false);
    });

    const prefsBtn = el("vgPrefsToggleBtn");
    const subRow = el("vgSubControlsRow");
    if (prefsBtn && subRow) {
      prefsBtn.addEventListener("click", () => {
        const isClosed = subRow.classList.toggle("is-collapsed");
        prefsBtn.classList.toggle("is-open", !isClosed);
        prefsBtn.setAttribute("aria-expanded", !isClosed ? "true" : "false");
      });
    }

    const rerouteBtn = el("vgRerouteFullBtn");
    if (rerouteBtn) {
      rerouteBtn.addEventListener("click", async () => {
        const gc = rerouteBtn.dataset.groupCode || "";
        if (!gc) return;
        rerouteBtn.disabled = true;
        const lblSpan = rerouteBtn.querySelector("span");
        const orig = lblSpan ? lblSpan.textContent : rerouteBtn.textContent;
        if (lblSpan) lblSpan.textContent = "切换中…";
        try {
          if (!Array.isArray(state.excludedGroups)) state.excludedGroups = [];
          if (!state.excludedGroups.includes(gc)) state.excludedGroups.push(gc);
          await refreshBrief(true);
          showToast("已切换备选推荐车位");
        } finally {
          rerouteBtn.disabled = false;
          if (lblSpan) lblSpan.textContent = orig;
        }
      });
    }

    const applyManualUnit = () => {
      const manualVal = el("vgManualUnitInput").value.trim();
      if (!manualVal) {
        showToast("请输入单元号，例如 8-1 或 3-1");
        return;
      }
      state.unitId = manualVal;
      localStorage.setItem(LS_UNIT, state.unitId);
      populateUnitDropdown(state.units, state.unitId);
      syncMobileLinks();
      syncShortcutBuilderUI();
      refreshBrief(true);
      showToast(`已切换至单元 ${manualVal}`);
    };
    el("vgApplyManualUnitBtn").addEventListener("click", applyManualUnit);
    el("vgManualUnitInput").addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        applyManualUnit();
      }
    });

    el("vgRepeatSeg").addEventListener("click", (ev) => {
      const btn = ev.target.closest(".vg-seg-btn");
      if (!btn) return;
      state.repeat = parseInt(btn.getAttribute("data-repeat") || "2", 10) === 1 ? 1 : 2;
      localStorage.setItem(LS_REPEAT, String(state.repeat));
      syncRepeatButtonsUI();
      syncShortcutBuilderUI();
      refreshBrief(true);
    });

    el("vgVehicleSelect").addEventListener("change", (e) => {
      state.vehicle = e.target.value;
      localStorage.setItem(LS_VEHICLE, state.vehicle);
      if (state.vehicle === "ev" && !state.tagFilter) {
        state.tagFilter = "ev_charging";
      } else if (state.vehicle !== "ev" && state.tagFilter === "ev_charging") {
        state.tagFilter = "";
      }
      localStorage.setItem(LS_TAG_FILTER, state.tagFilter || "");
      syncShortcutBuilderUI();
      refreshBrief(true);
    });

    const tagBar = el("vgTagAvailBar");
    if (tagBar) {
      tagBar.addEventListener("click", (ev) => {
        const pill = ev.target.closest(".vg-tag-pill");
        if (!pill) return;
        const nextTag = pill.getAttribute("data-tag") || "";
        state.tagFilter = state.tagFilter === nextTag && nextTag ? "" : nextTag;
        localStorage.setItem(LS_TAG_FILTER, state.tagFilter || "");
        if (state.tagFilter === "ev_charging" && state.vehicle === "sedan") {
          state.vehicle = "ev";
          el("vgVehicleSelect").value = "ev";
          localStorage.setItem(LS_VEHICLE, "ev");
        } else if (!state.tagFilter && state.vehicle === "ev") {
          state.vehicle = "sedan";
          el("vgVehicleSelect").value = "sedan";
          localStorage.setItem(LS_VEHICLE, "sedan");
        }
        refreshBrief(true);
      });
    }

    const handleWebVoiceLangChange = (requestedLang) => {
      const target = requestedLang || "zh-CN";
      const avail = hasBrowserVoiceForLang(target);
      if (avail === false && target !== "zh-CN") {
        const missingName = getLangDisplayShortName(target);
        state.voiceLang = "zh-CN";
        localStorage.setItem(LS_VOICE_LANG, "zh-CN");
        populateLanguageDropdowns(state.voiceLanguages, state.voiceLang, state.shortcutLang);
        populateVoiceOptions();
        syncShortcutBuilderUI();
        showToast(
          `当前设备未预装「${missingName}」语音包，已自动改为普通话模式（避免普通话强读方言）`
        );
        refreshBrief(true);
        return;
      }
      state.voiceLang = target;
      localStorage.setItem(LS_VOICE_LANG, state.voiceLang);
      if (state.shortcutLang !== "ask_once" && hasAppleOfflineShortcutVoiceForLang(target)) {
        state.shortcutLang = target;
        localStorage.setItem(LS_SC_LANG, state.shortcutLang);
      }
      populateLanguageDropdowns(state.voiceLanguages, state.voiceLang, state.shortcutLang);
      populateVoiceOptions();
      syncShortcutBuilderUI();
      refreshBrief(true);
    };

    const handleShortcutLangChange = (requestedLang) => {
      const target = requestedLang || "zh-CN";
      if (target === "ask_once") {
        state.shortcutLang = "ask_once";
        localStorage.setItem(LS_SC_LANG, "ask_once");
        populateLanguageDropdowns(state.voiceLanguages, state.voiceLang, state.shortcutLang);
        syncShortcutBuilderUI();
        return;
      }
      if (!hasAppleOfflineShortcutVoiceForLang(target) && target !== "zh-CN") {
        const missingName = getLangDisplayShortName(target);
        state.shortcutLang = "zh-CN";
        localStorage.setItem(LS_SC_LANG, "zh-CN");
        populateLanguageDropdowns(state.voiceLanguages, state.voiceLang, state.shortcutLang);
        syncShortcutBuilderUI();
        if (isCloudTtsReadyForLang(target) && state.popupMode !== "silent") {
          showToast(
            `系统未装「${missingName}」离线包，为确保文字与平面图同时一并弹出已改为普通话（纯语音模式可播晓北原声）`
          );
        } else {
          showToast(
            `系统未预装「${missingName}」语音包，快捷指令已自动改为标准普通话模式（避免普通话强读方言）`
          );
        }
        return;
      }
      state.shortcutLang = target;
      localStorage.setItem(LS_SC_LANG, state.shortcutLang);
      if (hasBrowserVoiceForLang(target) !== false) {
        state.voiceLang = target;
        localStorage.setItem(LS_VOICE_LANG, state.voiceLang);
        populateVoiceOptions();
        refreshBrief(false);
      }
      populateLanguageDropdowns(state.voiceLanguages, state.voiceLang, state.shortcutLang);
      syncShortcutBuilderUI();
    };

    const liveLangEl = el("vgLangSelect");
    if (liveLangEl) {
      liveLangEl.addEventListener("change", (e) => {
        handleWebVoiceLangChange(e.target.value);
      });
    }

    const scLangEl = el("vgShortcutLangSelect");
    if (scLangEl) {
      scLangEl.addEventListener("change", (e) => {
        handleShortcutLangChange(e.target.value);
      });
    }

    el("vgVoiceSelect").addEventListener("change", (e) => {
      const activeLang = String(state.voiceLang || state.preferredVoiceLang || "zh-CN").trim();
      setPinnedVoiceUriForLang(activeLang, e.target.value || "");
      if (state.latestSingleText || state.latestSpeech) {
        speakCurrentBrief();
      }
    });

    el("vgSpeakBriefBtn").addEventListener("click", () => {
      if (state.speaking) {
        stopSpeaking();
        return;
      }
      if (state.latestSingleText || state.latestSpeech) {
        speakCurrentBrief();
        refreshBrief(false);
      } else {
        refreshBrief(true);
      }
    });

    // Silence immediately when tab/panel hides or unloads (prevents ghost speech in closed/background WebViews!)
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        stopSpeaking();
      }
    });
    window.addEventListener("pagehide", () => stopSpeaking());
    window.addEventListener("beforeunload", () => stopSpeaking());

    bindVoiceMapGestures();

    // Autopilot Broadcast + Car-Mount Screen WakeLock + Zero-Knob 250m Arrival Geofence (per-trip opt-in, never auto-on at boot!)
    state.autoBroadcast = false;
    localStorage.setItem(LS_AUTO_BCAST, "0");
    let geoWatchId = null;
    let arrivalTriggeredInTrip = false;

    const haversineMeters = (lat1, lon1, lat2, lon2) => {
      const toRad = (d) => (d * Math.PI) / 180.0;
      const R = 6371000.0;
      const dLat = toRad(lat2 - lat1);
      const dLon = toRad(lon2 - lon1);
      const a =
        Math.sin(dLat / 2) ** 2 +
        Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
      return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    };

    const stopArrivalGeofence = () => {
      if (geoWatchId != null && navigator.geolocation) {
        try {
          navigator.geolocation.clearWatch(geoWatchId);
        } catch (_e) {}
        geoWatchId = null;
      }
      arrivalTriggeredInTrip = false;
    };

    const startArrivalGeofenceIfReady = () => {
      stopArrivalGeofence();
      if (!state.autoBroadcast || !navigator.geolocation) return;
      if (!state.arrivalCoords || typeof state.arrivalCoords.lat !== "number") return;
      const radiusM = Math.max(80, Number(state.arrivalRadiusM || 250));
      const abBtn = el("vgAutoBroadcastBtn");
      try {
        geoWatchId = navigator.geolocation.watchPosition(
          (pos) => {
            if (!state.autoBroadcast || !state.arrivalCoords) return;
            const distM = haversineMeters(
              pos.coords.latitude,
              pos.coords.longitude,
              state.arrivalCoords.lat,
              state.arrivalCoords.lon
            );
            if (!arrivalTriggeredInTrip && distM <= radiusM) {
              arrivalTriggeredInTrip = true;
              if (abBtn) abBtn.textContent = `🟢 已驶入大门 ${Math.round(distM)}m · 正在播报`;
              refreshBrief(true);
              showToast(`📍 已驶近小区入口（约 ${Math.round(distM)}m），自动为您播报实时空车位`);
            } else if (arrivalTriggeredInTrip && distM > radiusM + 110) {
              arrivalTriggeredInTrip = false;
            } else if (!arrivalTriggeredInTrip && abBtn) {
              abBtn.textContent = `🟢 伴航待命 · 距小区 ${
                distM >= 1000 ? (distM / 1000).toFixed(1) + "km" : Math.round(distM) + "m"
              }（近门自动播）`;
            }
          },
          () => {},
          { enableHighAccuracy: true, maximumAge: 5000, timeout: 10000 }
        );
      } catch (_e) {}
    };

    const syncAutoBcastUI = async () => {
      const abBtn = el("vgAutoBroadcastBtn");
      if (abBtn) {
        abBtn.classList.toggle("vg-auto-bcast-on", state.autoBroadcast);
        abBtn.setAttribute("aria-pressed", state.autoBroadcast ? "true" : "false");
        abBtn.textContent = state.autoBroadcast
          ? "🟢 Autopilot 伴航中 · 近门/变位自动播"
          : "🚘 开启 Autopilot 进场自动伴航（屏幕常亮）";
      }
      if ("wakeLock" in navigator) {
        if (state.autoBroadcast && !state.vgWakeLock) {
          try {
            state.vgWakeLock = await navigator.wakeLock.request("screen");
            state.vgWakeLock.addEventListener("release", () => {
              state.vgWakeLock = null;
            });
          } catch (_e) {}
        } else if (!state.autoBroadcast && state.vgWakeLock) {
          try {
            await state.vgWakeLock.release();
          } catch (_e) {}
          state.vgWakeLock = null;
        }
      }
      if (state.autoBroadcast) {
        startArrivalGeofenceIfReady();
      } else {
        stopArrivalGeofence();
      }
    };
    syncAutoBcastUI();
    el("vgAutoBroadcastBtn")?.addEventListener("click", () => {
      state.autoBroadcast = !state.autoBroadcast;
      localStorage.setItem(LS_AUTO_BCAST, state.autoBroadcast ? "1" : "0");
      // Unlock WebSpeech on user gesture so arrival geofence can speak hands-free on iOS/Android!
      if (state.autoBroadcast && "speechSynthesis" in window) {
        try {
          const uWarm = new SpeechSynthesisUtterance("");
          uWarm.volume = 0;
          window.speechSynthesis.speak(uWarm);
        } catch (_e) {}
      }
      syncAutoBcastUI();
      if (state.autoBroadcast && (state.latestSingleText || state.latestSpeech)) {
        speakCurrentBrief();
      }
      showToast(state.autoBroadcast ? "🟢 已开启 Autopilot 伴航（近门250m与余位变化自动播报）" : "已切换为按需手动播报");
    });

    // Local WebAudio RMS Voice-Activity Gate (`¥0` silence filtering — wakes speech recognition only when speaking!)
    let vadCtx = null;
    let vadStream = null;
    let vadTimer = null;
    const stopHandsFreeVad = () => {
      state.handsFreeVadOn = false;
      if (vadTimer) {
        clearInterval(vadTimer);
        vadTimer = null;
      }
      if (vadStream) {
        vadStream.getTracks().forEach((t) => t.stop());
        vadStream = null;
      }
      if (vadCtx) {
        vadCtx.close().catch(() => {});
        vadCtx = null;
      }
      const lBtn = el("vgAutopilotListenBtn");
      if (lBtn) {
        lBtn.classList.remove("is-listening");
        lBtn.setAttribute("aria-pressed", "false");
        lBtn.textContent = "🎙️ 免手问答";
      }
    };
    el("vgAutopilotListenBtn")?.addEventListener("click", async () => {
      if (state.handsFreeVadOn) {
        stopHandsFreeVad();
        showToast("已关闭车载免手语音监听");
        return;
      }
      if (!navigator.mediaDevices?.getUserMedia || !(window.AudioContext || window.webkitAudioContext)) {
        switchPage("ai");
        el("vgMicBtn")?.click();
        return;
      }
      try {
        vadStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const AC = window.AudioContext || window.webkitAudioContext;
        vadCtx = new AC();
        const src = vadCtx.createMediaStreamSource(vadStream);
        const analyser = vadCtx.createAnalyser();
        analyser.fftSize = 512;
        src.connect(analyser);
        const buf = new Uint8Array(analyser.fftSize);
        state.handsFreeVadOn = true;
        const lBtn = el("vgAutopilotListenBtn");
        if (lBtn) {
          lBtn.classList.add("is-listening");
          lBtn.setAttribute("aria-pressed", "true");
          lBtn.textContent = "🟢 聆听待命";
        }
        showToast("🟢 已开启本地声纹待命（静音零流量，开口说话自动识别解答）");
        let streak = 0;
        vadTimer = setInterval(() => {
          if (!state.handsFreeVadOn || state.speaking || state.recording) {
            streak = 0;
            return;
          }
          analyser.getByteTimeDomainData(buf);
          let sumSq = 0;
          for (let i = 0; i < buf.length; i++) {
            const norm = (buf[i] - 128) / 128;
            sumSq += norm * norm;
          }
          const rms = Math.sqrt(sumSq / buf.length);
          if (rms > 0.065) {
            streak += 1;
            if (streak >= 2) {
              streak = 0;
              switchPage("ai");
              el("vgMicBtn")?.click();
            }
          } else {
            streak = 0;
          }
        }, 220);
      } catch (_err) {
        stopHandsFreeVad();
        showToast("请允许浏览器麦克风权限以启用车载免手问答");
      }
    });

    el("vgTryDemoVoiceBtn")?.addEventListener("click", () => {
      if (state.latestSingleText || state.latestSpeech) {
        speakCurrentBrief();
        showToast("🔊 正在为您试听当前目的单元实时语音播报");
      } else {
        refreshBrief(true);
      }
    });

    document.querySelectorAll("#vgQuickChipsRow > .vg-chip[data-go-visitor]").forEach((chip) => {
      chip.addEventListener("click", () => {
        switchPage("visitor");
        el("vgHostVoiceFillBtn")?.focus();
      });
    });

    el("vgJumpToMapBtn")?.addEventListener("click", () => {
      switchPage("live");
      renderVoiceMapSvg();
    });

    el("vgMapAppSelect")?.addEventListener("change", (e) => {
      state.mapApp = e.target.value || "amap";
      localStorage.setItem(LS_MAP_APP, state.mapApp);
      syncShortcutBuilderUI();
      openSelectedMapApp();
    });
    el("vgOpenNativeMapBtn")?.addEventListener("click", openSelectedMapApp);

    bindVisitorAndGuardConsole();

    // Custom Reusable Quick Questions UI
    renderCustomChips();

    el("vgToggleAddChipBtn").addEventListener("click", () => {
      const ed = el("vgCustomChipEditor");
      const inp = el("vgCustomChipInput");
      const opening = ed.classList.contains("hidden");
      ed.classList.toggle("hidden", !opening);
      if (opening) {
        if (!inp.value && el("vgAskInput").value.trim()) {
          inp.value = el("vgAskInput").value.trim();
        }
        inp.focus();
      }
    });

    const saveChipFromInput = () => {
      const inp = el("vgCustomChipInput");
      if (addCustomQuestionChip(inp.value)) {
        inp.value = "";
        el("vgCustomChipEditor").classList.add("hidden");
      }
    };
    el("vgSaveCustomChipBtn").addEventListener("click", saveChipFromInput);
    el("vgCustomChipInput").addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        saveChipFromInput();
      }
    });
    el("vgCancelCustomChipBtn").addEventListener("click", () => {
      el("vgCustomChipEditor").classList.add("hidden");
    });
    el("vgPinQuestionBtn").addEventListener("click", () => {
      const q = state.lastAskedQuestion || el("vgAskInput").value.trim();
      addCustomQuestionChip(q);
    });

    // Custom LLM Q&A
    el("vgAskSendBtn").addEventListener("click", () => {
      askGateway(el("vgAskInput").value);
    });
    el("vgAskInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        askGateway(el("vgAskInput").value);
      }
    });
    el("vgReplayAnswerBtn").addEventListener("click", () => {
      if (state.latestAnswer) speakText(state.latestAnswer);
    });
    document.querySelectorAll("#vgQuickChipsRow > .vg-chip[data-q]").forEach((chip) => {
      chip.addEventListener("click", () => {
        const q = chip.getAttribute("data-q") || "";
        el("vgAskInput").value = q;
        askGateway(q);
      });
    });

    if ("speechSynthesis" in window) {
      reconcileInstalledVoicePacks(false);
      if ("onvoiceschanged" in window.speechSynthesis) {
        window.speechSynthesis.onvoiceschanged = () => {
          reconcileInstalledVoicePacks(false);
        };
      }
    }

    setupSpeechRecognition();
    bindVoiceAdSurfaces();
  }

  // ==================== :18791 Car-Owner Life Showcase, Contextual AI Card & Wallet Sheet ====================
  const vgAdState = {
    byId: {},
    impressedIds: new Set(),
    videoViewedIds: new Set(),
    issuedCoupons: {},
    activeCid: "",
    visitorFp: (() => {
      try {
        const k = "cp_vg_vfp_v1";
        let v = localStorage.getItem(k);
        if (!v) {
          v = "v_" + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
          localStorage.setItem(k, v);
        }
        return v;
      } catch (_e) {
        return "v_anon";
      }
    })(),
  };

  function escHtmlAd(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function postVoiceAdEvent(campaignId, eventType, surface = "18791_web", extra = {}) {
    if (!campaignId) return null;
    const adObj = vgAdState.byId[campaignId];
    try {
      const u = applyWsParam(new URL("/api/public/ad-event", window.location.origin));
      const res = await fetch(u.toString(), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          campaign_id: campaignId,
          ad_tok: (adObj && adObj.ad_tok) || "",
          event_type: eventType,
          surface,
          visitor_fp: vgAdState.visitorFp,
          unit_id: state.unitId || "",
          vehicle_type: state.vehicle || "sedan",
          ...extra,
        }),
      });
      return await res.json();
    } catch (_e) {
      return null;
    }
  }

  function trackVoiceImpressionOnce(campaignId, surface) {
    const key = `${campaignId}|${surface}`;
    if (!campaignId || vgAdState.impressedIds.has(key)) return;
    vgAdState.impressedIds.add(key);
    setTimeout(() => {
      if (!document.hidden) {
        postVoiceAdEvent(campaignId, "impression", surface);
      }
    }, 1000);
  }

  function isMeaningfulVoiceOffer(val) {
    const s = String(val == null ? "" : val).trim();
    return Boolean(s && !/^0+(\.0+)?$/.test(s));
  }

  function renderVoiceAdSurfaces(ads) {
    const capEl = el("vgLiveAdCapsule");
    const showEl = el("vgLifeShowcaseCard");
    const gridEl = el("vgLifeShowcaseGrid");
    if (!ads || !ads.enabled) {
      if (capEl) capEl.classList.add("hidden");
      if (showEl) showEl.classList.add("hidden");
      return;
    }

    const liveCap = ads.live_capsule;
    if (capEl) {
      if (liveCap) {
        vgAdState.byId[liveCap.campaign_id] = liveCap;
        const accent = liveCap.accent_color || "#0071e3";
        capEl.innerHTML = `
          <div style="display:flex;align-items:center;gap:6px;min-width:0;">
            <span class="vg-ad-badge" style="background:${escHtmlAd(accent)}1A;color:${escHtmlAd(accent)}">${escHtmlAd(liveCap.badge_text || "礼遇")}</span>
            ${isMeaningfulVoiceOffer(liveCap.offer_value) ? `<span class="vg-ad-offer">${escHtmlAd(liveCap.offer_value)}</span>` : ""}
            <span style="font-size:12.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escHtmlAd(liveCap.title)}</span>
          </div>
          <span style="font-size:12px;font-weight:700;color:${escHtmlAd(accent)};flex-shrink:0;">${escHtmlAd(liveCap.cta_text || "详情")} ›</span>`;
        capEl.dataset.cid = liveCap.campaign_id;
        capEl.classList.remove("hidden");
        trackVoiceImpressionOnce(liveCap.campaign_id, "18791_live_capsule");
      } else {
        capEl.classList.add("hidden");
      }
    }

    const items = Array.isArray(ads.portal_items) ? ads.portal_items : [];
    if (showEl && gridEl) {
      if (!items.length) {
        showEl.classList.add("hidden");
      } else {
        const cntTag = el("vgShowcaseCountTag");
        if (cntTag) {
          cntTag.textContent = showEl.classList.contains("is-mobile-folded")
            ? `${items.length} 项礼遇 ›`
            : "收起 ▴";
        }
        items.forEach((it) => {
          vgAdState.byId[it.campaign_id] = it;
        });
        gridEl.innerHTML = items
          .map((it) => {
            const accent = it.accent_color || "#0071e3";
            let mediaHtml = "";
            if (it.layout === "video" && it.video_url) {
              mediaHtml = `<div class="vg-life-media"><video src="${escHtmlAd(it.video_url)}" muted playsinline webkit-playsinline preload="none" data-vg-vid="${escHtmlAd(it.campaign_id)}"></video></div>`;
            } else if (it.image_url || it.hud_thumb_url || it.image_data_url || it.hud_thumb_data_url) {
              const imgSrc = it.image_url || it.hud_thumb_url || it.image_data_url || it.hud_thumb_data_url;
              mediaHtml = `<div class="vg-life-media"><img src="${escHtmlAd(imgSrc)}" alt="" loading="lazy" /></div>`;
            }
            return `<article class="vg-life-item" data-vg-ad="${escHtmlAd(it.campaign_id)}">
              ${mediaHtml}
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                <span class="vg-ad-badge" style="background:${escHtmlAd(accent)}1A;color:${escHtmlAd(accent)}">${escHtmlAd(it.badge_text || it.category_label)}</span>
                ${isMeaningfulVoiceOffer(it.offer_value) ? `<span class="vg-ad-offer">${escHtmlAd(it.offer_value)}</span>` : ""}
                ${it.distance_hint ? `<span style="font-size:11px;color:#6e6e73;margin-left:auto;">${escHtmlAd(it.distance_hint)}</span>` : ""}
              </div>
              <strong style="font-size:13.5px;line-height:1.35;">${escHtmlAd(it.title)}</strong>
              ${it.subtitle ? `<span style="font-size:12px;color:#6e6e73;line-height:1.4;">${escHtmlAd(it.subtitle)}</span>` : ""}
              <div style="display:flex;justify-content:space-between;align-items:center;margin-top:auto;padding-top:4px;">
                <span style="font-size:11px;color:#6e6e73;">${escHtmlAd(it.advertiser_name)}</span>
                <span style="font-size:12px;font-weight:700;color:${escHtmlAd(accent)}">${escHtmlAd(it.cta_text || "立即领取")} ›</span>
              </div>
            </article>`;
          })
          .join("");
        showEl.classList.remove("hidden");
        gridEl.querySelectorAll("video[data-vg-vid]").forEach((v) => {
          v.addEventListener("timeupdate", () => {
            const cid = v.getAttribute("data-vg-vid");
            if (v.currentTime >= 2.0 && cid && !vgAdState.videoViewedIds.has(cid)) {
              vgAdState.videoViewedIds.add(cid);
              postVoiceAdEvent(cid, "video_view", "18791_showcase");
            }
          });
        });
      }
    }
  }

  function renderAiMatchedAdCard(ad) {
    const box = el("vgAiPartnerCard");
    if (!box) return;
    if (!ad) {
      box.classList.add("hidden");
      box.innerHTML = "";
      return;
    }
    vgAdState.byId[ad.campaign_id] = ad;
    const accent = ad.accent_color || "#0071e3";
    box.innerHTML = `
      <div style="min-width:0;">
        <div style="display:flex;align-items:center;gap:6px;">
          <span class="vg-ad-badge" style="background:${escHtmlAd(accent)}1A;color:${escHtmlAd(accent)}">${escHtmlAd(ad.badge_text || "关联合作服务")}</span>
          ${isMeaningfulVoiceOffer(ad.offer_value) ? `<span class="vg-ad-offer">${escHtmlAd(ad.offer_value)}</span>` : ""}
        </div>
        <div style="font-size:13px;font-weight:700;margin-top:4px;">${escHtmlAd(ad.title)}</div>
        <div style="font-size:11.5px;color:#6e6e73;">${escHtmlAd(ad.distance_hint || ad.advertiser_name || "")}</div>
      </div>
      <span class="vg-btn vg-btn-primary vg-btn-sm">${escHtmlAd(ad.cta_text || "领券/导航")}</span>`;
    box.dataset.cid = ad.campaign_id;
    box.classList.remove("hidden");
  }

  function openVoiceMerchantNav(ad) {
    const dest = String(ad.nav_name || ad.advertiser_name || ad.title || "").trim();
    const hasCoords = typeof ad.nav_lat === "number" && typeof ad.nav_lon === "number";
    if (ad.campaign_id) {
      postVoiceAdEvent(ad.campaign_id, "navigate", "18791_modal");
    }
    const coords = hasCoords ? { lat: ad.nav_lat, lon: ad.nav_lon, source: "gcj02" } : null;
    launchExternalMapUrl(dest || "周边商户", coords, state.mapApp || "amap");
  }

  function openNearbyPoiSearch(poiKeyword) {
    const comm = String(el("vgTitle")?.textContent || "").split(/[·.．｜|\-—\s]/)[0].trim();
    const q = comm ? `${comm}附近${poiKeyword}` : `附近${poiKeyword}`;
    openVoiceMerchantNav({
      nav_name: q,
      nav_address: q,
      nav_lat: state.arrivalCoords?.lat ?? null,
      nav_lon: state.arrivalCoords?.lon ?? null,
    });
  }

  async function openVoiceAdModal(ad, surface = "18791_web") {
    const modal = el("vgAdModal");
    if (!modal || !ad) return;
    if (ad.campaign_id) {
      vgAdState.byId[ad.campaign_id] = ad;
    }
    vgAdState.activeCid = ad.campaign_id;
    postVoiceAdEvent(ad.campaign_id, "click", surface);

    el("vgAdModalAdv").textContent =
      (ad.advertiser_name || "社区合作商户") + (ad.distance_hint ? ` · ${ad.distance_hint}` : "");
    el("vgAdModalTitle").textContent = ad.title || "";
    const offerEl = el("vgAdModalOffer");
    const validOffer = isMeaningfulVoiceOffer(ad.offer_value);
    offerEl.textContent = validOffer ? ad.offer_value : "";
    offerEl.classList.toggle("hidden", !validOffer);
    el("vgAdModalSub").textContent = ad.subtitle || ad.terms_note || "";

    const body = el("vgAdModalBody");
    const btns = [];
    if (ad.nav_name || ad.nav_address || ad.action_type === "map_nav") {
      btns.push(`<button type="button" class="vg-btn vg-btn-primary vg-btn-sm" data-vg-act="nav">🧭 地图导航前往</button>`);
    }
    if (ad.phone) {
      btns.push(`<a class="vg-btn vg-btn-soft vg-btn-sm" href="tel:${escHtmlAd(ad.phone)}" data-vg-act="call">📞 拨号咨询</a>`);
    }
    if (ad.wechat_id) {
      btns.push(`<button type="button" class="vg-btn vg-btn-soft vg-btn-sm" data-vg-act="copy-wx" data-wx="${escHtmlAd(ad.wechat_id)}">💬 复制微信</button>`);
    }
    if (ad.action_type === "url" && ad.redirect_path) {
      const rUrl = applyWsParam(new URL(ad.redirect_path, window.location.origin));
      rUrl.searchParams.set("surface", surface);
      btns.push(`<a class="vg-btn vg-btn-primary vg-btn-sm" href="${escHtmlAd(rUrl.toString())}" target="_blank" rel="noopener">🔗 ${escHtmlAd(ad.cta_text || "打开活动")}</a>`);
    }

    let primaryHtml = "";
    if (ad.action_type === "coupon") {
      const cCode = vgAdState.issuedCoupons[ad.campaign_id] || "生成专属券码中…";
      primaryHtml = `<div class="vg-wallet-box">
        <div>
          <div style="font-size:11px;color:#92400e;font-weight:600;">到店出示核销码即享业主价</div>
          <code id="vgCouponCodeTxt">${escHtmlAd(cCode)}</code>
        </div>
        <button type="button" class="vg-btn vg-btn-primary vg-btn-sm" data-vg-act="copy-code">复制券码</button>
      </div>`;
    } else if (ad.action_type === "lead_form") {
      primaryHtml = `<div style="display:flex;gap:8px;">
        <input type="tel" id="vgLeadPhoneInp" class="vg-input vg-input-sm" placeholder="输入手机号享专属优惠报价" maxlength="18" />
        <button type="button" class="vg-btn vg-btn-primary vg-btn-sm" data-vg-act="submit-lead">${escHtmlAd(ad.cta_text || "预约")}</button>
      </div>
      <div id="vgLeadFeedback" style="font-size:12px;font-weight:600;"></div>`;
    }

    body.innerHTML = `${primaryHtml}${btns.length ? `<div style="display:flex;gap:8px;flex-wrap:wrap;">${btns.join("")}</div>` : ""}`;
    modal.classList.remove("hidden");

    if (ad.action_type === "coupon" && !vgAdState.issuedCoupons[ad.campaign_id]) {
      const res = await postVoiceAdEvent(ad.campaign_id, "issue_coupon", surface);
      const codeNode = el("vgCouponCodeTxt");
      if (res?.coupon?.coupon_code) {
        vgAdState.issuedCoupons[ad.campaign_id] = res.coupon.coupon_code;
        if (codeNode) codeNode.textContent = res.coupon.coupon_code;
      } else if (codeNode) {
        codeNode.textContent = "⚠️ 领券失败，请稍后重试";
        codeNode.style.color = "#dc2626";
      }
    }
  }

  function bindVoiceAdSurfaces() {
    el("vgLiveAdCapsule")?.addEventListener("click", (ev) => {
      const cid = ev.currentTarget.dataset.cid;
      if (cid && vgAdState.byId[cid]) openVoiceAdModal(vgAdState.byId[cid], "18791_live_capsule");
    });
    el("vgAiPartnerCard")?.addEventListener("click", (ev) => {
      const cid = ev.currentTarget.dataset.cid;
      if (cid && vgAdState.byId[cid]) openVoiceAdModal(vgAdState.byId[cid], "18791_ai_ask");
    });
    el("vgLifeShowcaseGrid")?.addEventListener("click", (ev) => {
      const card = ev.target.closest("[data-vg-ad]");
      if (!card) return;
      const cid = card.getAttribute("data-vg-ad");
      if (cid && vgAdState.byId[cid]) openVoiceAdModal(vgAdState.byId[cid], "18791_showcase");
    });
    const closeAd = () => el("vgAdModal")?.classList.add("hidden");
    el("vgCloseAdModalBtn")?.addEventListener("click", closeAd);
    el("vgAdModalBackdrop")?.addEventListener("click", closeAd);

    el("vgAdModalBody")?.addEventListener("click", async (ev) => {
      const btn = ev.target.closest("[data-vg-act]");
      if (!btn) return;
      const act = btn.getAttribute("data-vg-act");
      const ad = vgAdState.byId[vgAdState.activeCid];
      if (!ad) return;

      if (act === "nav") {
        openVoiceMerchantNav(ad);
      } else if (act === "call") {
        postVoiceAdEvent(ad.campaign_id, "call", "18791_modal");
      } else if (act === "copy-wx") {
        copyToClipboard(btn.getAttribute("data-wx") || "", "✅ 已复制商户微信号");
        postVoiceAdEvent(ad.campaign_id, "copy", "18791_modal");
      } else if (act === "copy-code") {
        copyToClipboard(el("vgCouponCodeTxt")?.textContent || "", "✅ 已复制专属核销码");
      } else if (act === "submit-lead") {
        const phone = String(el("vgLeadPhoneInp")?.value || "").trim();
        const fb = el("vgLeadFeedback");
        const res = await postVoiceAdEvent(ad.campaign_id, "submit_lead", "18791_modal", {
          lead: { phone, unit_id: state.unitId || "", vehicle_type: state.vehicle || "sedan" },
        });
        if (fb) {
          fb.style.color = res?.ok ? "#047857" : "#c81e1e";
          fb.textContent = res?.ok ? "✅ 已提交预约，专属顾问将尽快致电" : (res?.error || "请输入有效手机号");
        }
      }
    });
  }

  // ==================== Visitor Pass, Courier Wayfinding, Tenant Delegation, Live Shutter & Siri Voice Pills ====================
  const VP_PRESET_DURATIONS = {
    short_visit: [
      { key: "4h", label: "4 小时（聚餐/串门，发码起算）", hint: "自签发时刻起算 4 小时可多次进出；未绑车牌也可凭 4 位码放行" },
      { key: "8h", label: "8 小时（半天做客，发码起算）", hint: "适合亲友半天相聚或周末长聚，有效期内可多次进出" },
      { key: "12h", label: "12 小时（全天来访，发码起算）", hint: "适合白天至夜间跨零点聚会，不受 23:59 截断限制" },
      { key: "2h", label: "2 小时（短时接送，发码起算）", hint: "适合短时接送、取送物品" },
    ],
    overnight: [
      { key: "24h", label: "24 小时（留宿 1 晚，发码起算）", hint: "自签发时刻起算满 24 小时可多次进出，建议绑定车牌方便挪车", actualKind: "overnight" },
      { key: "48h", label: "48 小时（2 天小住 / 次日来访）", hint: "适合提前一晚预约次日访客或两日留宿", actualKind: "overnight" },
      { key: "72h", label: "72 小时（3 天周末小住）", hint: "适合周末或小长假亲友小住", actualKind: "overnight" },
    ],
    service: [
      { key: "2h", label: "2 小时（送货/搬家即装即走）", hint: "自签发时刻起算 2 小时，适合大件配送、搬家车辆临停", actualKind: "service" },
      { key: "6h", label: "6 小时（装修/安装/保洁）", hint: "自签发时刻起算 6 小时，适合家电安装、维修或家政服务", actualKind: "service" },
    ],
    family_long: [
      { key: "7d", label: "7 天短期探亲", hint: "⚠️ 长期亲情卡需绑定车牌，门岗拍车牌免报码放行" },
      { key: "30d", label: "30 天月度常住", hint: "⚠️ 需绑定车牌，每单元限同时激活 2 张长期卡" },
      { key: "90d", label: "90 天季度亲情卡", hint: "⚠️ 需绑定车牌，父母/子女长住免报码" },
    ],
    courier: [
      { key: "60m", label: "60 分钟外卖/快递单次寻楼", hint: "🛵 纯步导脱敏寻楼卡：骑手核销即失效，转发他人无效" },
      { key: "45m", label: "45 分钟闪送寻楼", hint: "🛵 骑手免填车牌，打开即看面朝大门左右拐指引" },
      { key: "30m", label: "30 分钟极速达", hint: "🛵 短时极速配送单次有效" },
    ],
  };

  function formatLocalPassCountdown(validUntilSec, createdAtSec) {
    const vSec = Number(validUntilSec || 0);
    if (!vSec) return { label: "有效中", urgent: false, expired: false };
    const nowSec = Date.now() / 1000;
    const diff = vSec - nowSec;
    if (diff <= 0) return { label: "已到期失效", urgent: true, expired: true };

    const dt = new Date(vSec * 1000);
    const nowDt = new Date(nowSec * 1000);
    const hm = `${String(dt.getHours()).padStart(2, "0")}:${String(dt.getMinutes()).padStart(2, "0")}`;
    const startOfToday = new Date(nowDt.getFullYear(), nowDt.getMonth(), nowDt.getDate()).getTime();
    const startOfTarget = new Date(dt.getFullYear(), dt.getMonth(), dt.getDate()).getTime();
    const dayDelta = Math.round((startOfTarget - startOfToday) / 86400000);
    const dayLbl =
      dayDelta === 0
        ? "今日"
        : dayDelta === 1
        ? "明日"
        : dayDelta === 2
        ? "后日"
        : `${dt.getMonth() + 1}月${dt.getDate()}日`;

    const cSec = Number(createdAtSec || 0);
    const spanSec = cSec > 0 ? Math.max(diff, vSec - cSec) : diff;
    const isUrg =
      spanSec <= 14 * 3600
        ? diff <= 2700
        : spanSec <= 4 * 86400
        ? diff <= 3 * 3600
        : diff <= 48 * 3600;

    const totalMins = Math.max(1, Math.round(diff / 60));
    if (totalMins < 60) {
      return { label: `${dayLbl} ${hm} 到期 · 剩 ${totalMins} 分钟`, urgent: isUrg, expired: false };
    }
    if (totalMins < 1440) {
      const hPart = Math.floor(totalMins / 60);
      const mPart = totalMins % 60;
      const remTxt = mPart === 0 ? `剩 ${hPart} 小时` : `剩 ${hPart}小时${String(mPart).padStart(2, "0")}分`;
      return { label: `${dayLbl} ${hm} 到期 · ${remTxt}`, urgent: isUrg, expired: false };
    }
    const dPart = Math.floor(totalMins / 1440);
    const remH = Math.floor((totalMins % 1440) / 60);
    if (dPart < 3) {
      const remTxt = remH > 0 ? `剩 ${dPart}天${remH}小时` : `剩 ${dPart} 天`;
      return { label: `${dayLbl} ${hm} 到期 · ${remTxt}`, urgent: isUrg, expired: false };
    }
    const daysRound = Math.max(1, Math.round(diff / 86400));
    return { label: `${dt.getMonth() + 1}月${dt.getDate()}日 到期 · 剩 ${daysRound} 天`, urgent: isUrg, expired: false };
  }

  function cleanSpokenVerifyInput(raw) {
    return String(raw || "")
      .replace(/[\s·•\-_.,，。！？、!?:：;；"'“”‘’]+/g, "")
      .trim()
      .toUpperCase();
  }

  // Reusable Apple Siri 4-State Recording Pill (`Idle -> Listening [2.2s pause-tolerant + WeChat Cloud VAD] -> Processing -> Done`)
  let activeVoiceSessionStop = null;
  function bindSiriVoicePill(btnEl, idleHtml, onResultAsync, fallbackInputElOrId) {
    if (!btnEl) return;
    const isCompactOrb = btnEl.classList.contains("vg-copilot-mic-orb");
    const orbStopSvg = `<svg viewBox="0 0 16 16" width="13" height="13" fill="currentColor" aria-hidden="true"><rect x="3.5" y="3.5" width="9" height="9" rx="2"/></svg>`;
    let srInst = null;
    let cloudRec = null;
    let cloudStream = null;
    let cloudAudioCtx = null;
    let cloudRaf = null;
    let tickTimer = null;
    let pauseTimer = null;
    let watchdogTimer = null;
    let isListening = false;
    let accText = "";
    let submitted = false;
    let pillGen = 0;

    const getFallbackInp = () =>
      typeof fallbackInputElOrId === "string" ? el(fallbackInputElOrId) : fallbackInputElOrId;

    const cleanupCloudVad = () => {
      if (cloudRaf) {
        cancelAnimationFrame(cloudRaf);
        cloudRaf = null;
      }
      if (cloudAudioCtx) {
        try {
          cloudAudioCtx.close();
        } catch (_) {}
        cloudAudioCtx = null;
      }
      if (cloudStream) {
        cloudStream.getTracks().forEach((t) => t.stop());
        cloudStream = null;
      }
    };

    const resetToIdle = () => {
      isListening = false;
      if (tickTimer) {
        clearInterval(tickTimer);
        tickTimer = null;
      }
      if (pauseTimer) {
        clearTimeout(pauseTimer);
        pauseTimer = null;
      }
      if (watchdogTimer) {
        clearTimeout(watchdogTimer);
        watchdogTimer = null;
      }
      cleanupCloudVad();
      btnEl.disabled = false;
      btnEl.classList.remove("is-listening", "is-processing", "is-done");
      btnEl.innerHTML = idleHtml;
      if (activeVoiceSessionStop === stopNow) activeVoiceSessionStop = null;
    };

    const stopNow = () => {
      if (pauseTimer) {
        clearTimeout(pauseTimer);
        pauseTimer = null;
      }
      if (cloudRec && cloudRec.state !== "inactive") {
        try {
          cloudRec.stop();
        } catch (_e) {}
        return;
      }
      if (srInst) {
        try {
          srInst.stop();
        } catch (_e) {}
      }
    };

    const handleTranscript = async (txt) => {
      const trimmed = String(txt || "").trim();
      if (!trimmed || submitted) {
        if (!submitted) resetToIdle();
        return;
      }
      submitted = true;
      if (tickTimer) {
        clearInterval(tickTimer);
        tickTimer = null;
      }
      if (pauseTimer) {
        clearTimeout(pauseTimer);
        pauseTimer = null;
      }
      if (watchdogTimer) {
        clearTimeout(watchdogTimer);
        watchdogTimer = null;
      }
      const curGen = pillGen;
      isListening = false;
      btnEl.classList.remove("is-listening");
      btnEl.classList.add("is-processing");
      btnEl.disabled = true;
      btnEl.textContent = isCompactOrb ? "…" : "识别中…";
      try {
        await onResultAsync(trimmed);
        if (curGen !== pillGen) return;
        btnEl.classList.remove("is-processing");
        btnEl.classList.add("is-done");
        btnEl.textContent = isCompactOrb ? "✓" : "✓ 已识别";
        setTimeout(() => {
          if (curGen === pillGen) resetToIdle();
        }, 900);
      } catch (_e) {
        if (curGen === pillGen) resetToIdle();
      }
    };

    const startListeningPill = async () => {
      if (activeVoiceSessionStop) activeVoiceSessionStop();
      stopSpeaking();
      submitted = false;
      accText = "";
      let sec = 0;
      const renderTick = () => {
        if (isCompactOrb) {
          btnEl.innerHTML = orbStopSvg;
          return;
        }
        const sPad = String(sec).padStart(2, "0");
        btnEl.innerHTML = `<span class="vg-wave-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></span><span>0:${sPad} 完</span>`;
      };

      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      const useCloudRec = !SR || (state.asrMode === "cloud" && state.asrConfigured);

      if (useCloudRec) {
        if (
          state.asrConfigured &&
          navigator.mediaDevices &&
          navigator.mediaDevices.getUserMedia &&
          typeof MediaRecorder !== "undefined"
        ) {
          try {
            cloudStream = await navigator.mediaDevices.getUserMedia({ audio: true });
            const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
              ? "audio/webm;codecs=opus"
              : MediaRecorder.isTypeSupported("audio/mp4")
              ? "audio/mp4"
              : "";
            cloudRec = mime ? new MediaRecorder(cloudStream, { mimeType: mime }) : new MediaRecorder(cloudStream);
            const chunks = [];
            isListening = true;
            activeVoiceSessionStop = stopNow;
            btnEl.classList.add("is-listening");
            renderTick();
            tickTimer = setInterval(() => {
              sec += 1;
              renderTick();
            }, 1000);
            watchdogTimer = setTimeout(stopNow, 15000);

            const AC = window.AudioContext || window.webkitAudioContext;
            if (AC) {
              try {
                cloudAudioCtx = new AC();
                const src = cloudAudioCtx.createMediaStreamSource(cloudStream);
                const an = cloudAudioCtx.createAnalyser();
                an.fftSize = 512;
                src.connect(an);
                const buf = new Uint8Array(an.fftSize);
                let heard = false;
                let lastV = Date.now();
                const stepVad = () => {
                  if (!isListening) return;
                  an.getByteTimeDomainData(buf);
                  let sq = 0;
                  for (let i = 0; i < buf.length; i++) {
                    const v = (buf[i] - 128) / 128;
                    sq += v * v;
                  }
                  if (Math.sqrt(sq / buf.length) > 0.024) {
                    heard = true;
                    lastV = Date.now();
                  } else if (heard && Date.now() - lastV >= 1850) {
                    stopNow();
                    return;
                  }
                  cloudRaf = requestAnimationFrame(stepVad);
                };
                cloudRaf = requestAnimationFrame(stepVad);
              } catch (_) {}
            }

            cloudRec.ondataavailable = (e) => {
              if (e.data && e.data.size > 0) chunks.push(e.data);
            };
            cloudRec.onstop = async () => {
              const actualMime = (cloudRec && cloudRec.mimeType) || mime || "audio/webm";
              cleanupCloudVad();
              if (!chunks.length) {
                resetToIdle();
                return;
              }
              btnEl.classList.remove("is-listening");
              btnEl.classList.add("is-processing");
              btnEl.disabled = true;
              btnEl.textContent = isCompactOrb ? "…" : "转写中…";
              try {
                const blob = new Blob(chunks, { type: actualMime });
                const b64 = await new Promise((res, rej) => {
                  const fr = new FileReader();
                  fr.onloadend = () => res(String(fr.result || ""));
                  fr.onerror = rej;
                  fr.readAsDataURL(blob);
                });
                const trUrl = applyWsParam(new URL("/api/voice/transcribe", window.location.origin));
                const r = await fetchWithTimeout(
                  trUrl.toString(),
                  {
                    method: "POST",
                    headers: authHeaders({ "Content-Type": "application/json" }),
                    body: JSON.stringify({ audio_base64: b64, mime_type: actualMime, language: "zh-CN" }),
                  },
                  7500
                );
                const d = await r.json();
                if (r.ok && d.ok && d.text) {
                  await handleTranscript(d.text);
                } else {
                  resetToIdle();
                  showToast(d.error || "未听清语音，请重试或点选输入框手输");
                }
              } catch (_) {
                resetToIdle();
                showToast("网络波动，可直接点选下方输入框使用输入法语音");
              }
            };
            cloudRec.start();
            return;
          } catch (_) {
            cleanupCloudVad();
          }
        }
        el("vgHostSpeechEditRow")?.classList.remove("hidden");
        const fbInp = getFallbackInp() || el("vgHostSpeechEditInput") || el("vgGuardVerifyInput");
        fbInp?.focus();
        showToast("请点手机键盘右下角「语音」直接说出内容");
        return;
      }

      srInst = new SR();
      srInst.lang = "zh-CN";
      srInst.continuous = true;
      srInst.interimResults = true;
      srInst.maxAlternatives = 1;

      srInst.onstart = () => {
        isListening = true;
        activeVoiceSessionStop = stopNow;
        btnEl.classList.add("is-listening");
        renderTick();
        tickTimer = setInterval(() => {
          sec += 1;
          renderTick();
        }, 1000);
        watchdogTimer = setTimeout(() => {
          stopNow();
          if (!accText.trim() && !submitted) resetToIdle();
        }, 15000);
      };
      srInst.onresult = (ev) => {
        let s = "";
        for (let i = 0; i < (ev.results ? ev.results.length : 0); i++) {
          s += ev.results[i][0]?.transcript || "";
        }
        if (s.trim()) {
          accText = s.trim();
          const previewInp = getFallbackInp();
          if (previewInp && previewInp.tagName === "INPUT") {
            el("vgHostSpeechEditRow")?.classList.remove("hidden");
            previewInp.value = accText;
          }
          if (pauseTimer) clearTimeout(pauseTimer);
          pauseTimer = setTimeout(() => {
            stopNow();
            handleTranscript(accText);
          }, 2200);
        }
      };
      srInst.onerror = (ev) => {
        const errCode = String((ev && ev.error) || "").toLowerCase();
        if (!accText.trim() && state.asrConfigured && (errCode === "network" || errCode === "service-not-allowed")) {
          resetToIdle();
          state.asrMode = "cloud";
          startListeningPill();
          return;
        }
        if (!accText.trim() && !submitted) {
          resetToIdle();
          showToast("未听清语音，请再试一次或手输");
        }
      };
      srInst.onend = () => {
        if (accText.trim() && !submitted) {
          handleTranscript(accText);
        } else if (!submitted && !btnEl.classList.contains("is-processing") && !btnEl.classList.contains("is-done")) {
          resetToIdle();
        }
      };
      try {
        srInst.start();
      } catch (_err) {
        resetToIdle();
      }
    };

    let holdTs = 0;
    let skipClick = false;
    btnEl.addEventListener("pointerdown", () => {
      if (!isListening) holdTs = Date.now();
    });
    btnEl.addEventListener("pointerup", () => {
      if (holdTs > 0 && Date.now() - holdTs >= 340 && isListening) {
        skipClick = true;
        holdTs = 0;
        stopNow();
      } else {
        holdTs = 0;
      }
    });

    btnEl.addEventListener("click", () => {
      if (skipClick) {
        skipClick = false;
        return;
      }
      if (isListening) {
        stopNow();
        return;
      }
      startListeningPill();
    });
    const forceCancelAndReset = () => {
      pillGen += 1;
      submitted = true;
      stopNow();
      resetToIdle();
    };
    return { stop: stopNow, reset: resetToIdle, cancel: forceCancelAndReset };
  }

  // iOS Native-Feel Live Camera Viewfinder Sheet (`getUserMedia` on PC & Mobile, graceful fallback to `<input>`)
  let shutterStream = null;
  let shutterFacing = "environment";
  let shutterOnCapture = null;
  let shutterAlbumEl = null;

  function closeLiveShutterModal() {
    const modal = el("vgShutterModal");
    if (modal) modal.classList.add("hidden");
    const vid = el("vgShutterVideo");
    if (vid) vid.srcObject = null;
    if (shutterStream) {
      shutterStream.getTracks().forEach((t) => t.stop());
      shutterStream = null;
    }
    shutterOnCapture = null;
  }

  async function openLiveCameraShutter({ onCaptureBase64, fallbackFileInput, albumFileInput }) {
    const canStream =
      (window.isSecureContext || /^(localhost|127\.0\.0\.1)$/i.test(window.location.hostname)) &&
      Boolean(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);
    if (!canStream) {
      fallbackFileInput?.click();
      return;
    }
    try {
      if (shutterStream) {
        shutterStream.getTracks().forEach((t) => t.stop());
      }
      shutterStream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: shutterFacing }, width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      const vid = el("vgShutterVideo");
      const modal = el("vgShutterModal");
      if (!vid || !modal) {
        fallbackFileInput?.click();
        return;
      }
      shutterOnCapture = onCaptureBase64;
      shutterAlbumEl = albumFileInput || fallbackFileInput;
      vid.srcObject = shutterStream;
      modal.classList.remove("hidden");
    } catch (_err) {
      closeLiveShutterModal();
      fallbackFileInput?.click();
    }
  }

  function populateGuardZoneSelects(zones) {
    const zList = Array.isArray(zones) ? zones : [];
    ["vgInspectZoneSelect", "vgAuditZoneSelect"].forEach((id) => {
      const sel = el(id);
      if (!sel || !zList.length) return;
      const cur = sel.value;
      sel.innerHTML = zList
        .map((z) => `<option value="${escHtmlAd(z.zone_id)}">${escHtmlAd(z.name)} (余${z.effective_free}/${z.total_capacity})</option>`)
        .join("");
      if (cur && zList.some((z) => z.zone_id === cur)) sel.value = cur;
    });
  }

  async function compressPhotoForPlateOcr(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = reject;
      reader.onload = () => {
        const img = new Image();
        img.onerror = reject;
        img.onload = () => {
          const maxE = 1440;
          let w = img.width;
          let h = img.height;
          if (Math.max(w, h) > maxE) {
            const s = maxE / Math.max(w, h);
            w = Math.round(w * s);
            h = Math.round(h * s);
          }
          const c = document.createElement("canvas");
          c.width = w;
          c.height = h;
          c.getContext("2d").drawImage(img, 0, 0, w, h);
          resolve(c.toDataURL("image/jpeg", 0.8));
        };
        img.src = reader.result;
      };
      reader.readAsDataURL(file);
    });
  }

  function bindVisitorAndGuardConsole() {
    let activePassKind = "short_visit";
    let activeCreatedPass = null;
    let activeInviteToken = state.visitToken || "";
    let activeTenantToken = state.tenantToken || "";
    let activeTenantInfo = null;
    let activeGuestPass = null;
    let patrolToken = localStorage.getItem(LS_PATROL_TOK) || state.token || "";
    let pendingSnapBindCode = "";
    let pendingAfterOwnerVerify = null;

    // Sync `/patrol` footer link to paired `:18790` / `parking.<domain>` origin
    const patrolFootLink = el("vgGoPatrolFooterLink");
    if (patrolFootLink) {
      try {
        const pOrigin = resolveMobileViewerUrl("");
        const pUrl = new URL("/patrol", pOrigin);
        if (state.workspaceId && state.workspaceId !== "default") pUrl.searchParams.set("ws", state.workspaceId);
        patrolFootLink.href = pUrl.toString();
      } catch (_) {}
    }

    // Expand showcase by default on >=768px desktop/tablet while keeping it folded on <=767px mobile
    if (typeof window !== "undefined" && window.innerWidth >= 768) {
      el("vgLifeShowcaseCard")?.classList.remove("is-mobile-folded");
      el("vgShowcaseToggleBtn")?.setAttribute("aria-expanded", "true");
    }

    // Mobile/Desktop Page-2 Showcase fold/expand toggle
    el("vgShowcaseToggleBtn")?.addEventListener("click", () => {
      const card = el("vgLifeShowcaseCard");
      if (!card) return;
      const folded = card.classList.toggle("is-mobile-folded");
      el("vgShowcaseToggleBtn")?.setAttribute("aria-expanded", !folded ? "true" : "false");
      const cntTag = el("vgShowcaseCountTag");
      if (cntTag) cntTag.textContent = folded ? "展开 ›" : "收起 ▴";
    });

    const syncOwnerVerifyBadgeUI = () => {
      const btn = el("vgOwnerVerifyStatusBtn");
      if (!btn) return;
      const curUid = el("vgHostUnitSelect")?.value || state.unitId || "";
      const rec = curUid && state.hostVerifyMap ? state.hostVerifyMap[curUid] : null;
      if (activeTenantInfo) {
        btn.classList.add("is-verified");
        btn.textContent = `租客授权 · ${activeTenantInfo.unit_name}`;
      } else if (rec && rec.verified) {
        btn.classList.add("is-verified");
        btn.textContent = `已核验 · ${curUid} ${rec.owner_masked || ""}`.trim();
      } else if (rec && rec.owner_masked && !state.rosterActive) {
        btn.classList.remove("is-verified");
        btn.textContent = `本户 · ${rec.owner_masked}`;
      } else if (state.rosterActive) {
        btn.classList.remove("is-verified");
        btn.textContent = "首次发车码核名";
      } else {
        btn.classList.remove("is-verified");
        btn.textContent = "公益免登";
      }
      const qSub = el("vgQuickCourierSub");
      if (qSub && curUid) {
        qSub.textContent = `送往 ${curUid.replace("-", "栋")}单元 · 60 分钟单次人行指路（点一下直接出卡复制）`;
      }
    };

    const syncOwnerRosterStatusFromServer = async () => {
      try {
        const u = applyWsParam(new URL("/api/owner/status", window.location.origin));
        const r = await fetch(u.toString(), { headers: authHeaders(), cache: "no-store" });
        if (!r.ok) return;
        const d = await r.json();
        state.rosterActive = Boolean(d.roster_active);
        if (d.host_session && d.host_session.unit_id) {
          const hs = d.host_session;
          const prev = state.hostVerifyMap[hs.unit_id] || {};
          state.hostVerifyMap[hs.unit_id] = {
            token: prev.token || "",
            owner_masked: hs.owner_masked,
            verified: Boolean(hs.verified),
          };
          localStorage.setItem(LS_HOST_VERIFY_MAP, JSON.stringify(state.hostVerifyMap));
        } else if (state.rosterActive) {
          // Prune any stale cold-start unverified entries once property activates real roster
          Object.keys(state.hostVerifyMap || {}).forEach((k) => {
            if (!state.hostVerifyMap[k]?.verified) delete state.hostVerifyMap[k];
          });
          localStorage.setItem(LS_HOST_VERIFY_MAP, JSON.stringify(state.hostVerifyMap));
        }
        syncOwnerVerifyBadgeUI();
      } catch (_) {}
    };
    el("vgHostUnitSelect")?.addEventListener("change", () => syncOwnerVerifyBadgeUI());
    el("vgUnitSelect")?.addEventListener("change", () => {
      const hSel = el("vgHostUnitSelect");
      if (hSel && !activeTenantInfo && el("vgUnitSelect")?.value) {
        hSel.value = el("vgUnitSelect").value;
      }
      syncOwnerVerifyBadgeUI();
    });
    syncOwnerRosterStatusFromServer();

    const closeOwnerVerifyModal = () => {
      el("vgOwnerVerifyModal")?.classList.add("hidden");
      pendingAfterOwnerVerify = null;
    };
    el("vgCloseOwnerVerifyBtn")?.addEventListener("click", closeOwnerVerifyModal);
    el("vgOwnerVerifyBackdrop")?.addEventListener("click", closeOwnerVerifyModal);

    let activeSurnameHint = "";
    let roomHintTimer = null;

    const applyLockedSurnameHint = (surname, givenLen) => {
      activeSurnameHint = surname || "";
      const badge = el("vgOvLockedSurnameBadge");
      const inp = el("vgOvNameInput");
      if (badge) {
        badge.textContent = activeSurnameHint;
        badge.classList.toggle("hidden", !activeSurnameHint);
      }
      if (inp) {
        inp.value = "";
        inp.placeholder = activeSurnameHint
          ? `请补全「${activeSurnameHint}」后面的名（${givenLen || 1}～2字，或输全名）`
          : "输入物业登记的业主姓名";
      }
      document.querySelectorAll("#vgOvSurnameHints .vg-surname-chip").forEach((c) => {
        c.classList.toggle("is-selected", c.getAttribute("data-surname") === activeSurnameHint);
      });
    };

    const refreshRoomSurnameHints = async () => {
      const uid = el("vgOvUnitSelect")?.value || state.unitId || "";
      const rm = (el("vgOvRoomInput")?.value || "").trim();
      const box = el("vgOvSurnameHints");
      if (!box) return;
      if (!uid || !rm) {
        box.innerHTML = "";
        box.classList.add("hidden");
        applyLockedSurnameHint("", 0);
        return;
      }
      try {
        const u = applyWsParam(new URL("/api/owner/room-hint", window.location.origin));
        u.searchParams.set("unit_id", uid);
        u.searchParams.set("room_no", rm);
        const r = await fetch(u.toString());
        const d = await r.json();
        const owners = Array.isArray(d.owners) ? d.owners : [];
        if (!owners.length) {
          box.innerHTML = "";
          box.classList.add("hidden");
          applyLockedSurnameHint("", 0);
          return;
        }
        box.classList.remove("hidden");
        box.innerHTML = owners
          .map((o, idx) => {
            const slots = "＿".repeat(Math.max(1, Number(o.given_len || 1)));
            return `<button type="button" class="vg-surname-chip${idx === 0 ? " is-selected" : ""}" data-surname="${escHtmlAd(o.surname)}" data-glen="${Number(o.given_len || 1)}">${escHtmlAd(o.surname)}${slots}</button>`;
          })
          .join("");
        applyLockedSurnameHint(owners[0].surname, owners[0].given_len);
        el("vgOvNameInput")?.focus();
      } catch (_) {}
    };

    el("vgOvSurnameHints")?.addEventListener("click", (ev) => {
      const chip = ev.target.closest(".vg-surname-chip");
      if (!chip) return;
      const s = chip.getAttribute("data-surname") || "";
      const gl = Number(chip.getAttribute("data-glen") || 1);
      if (activeSurnameHint === s) {
        applyLockedSurnameHint("", 0);
      } else {
        applyLockedSurnameHint(s, gl);
        el("vgOvNameInput")?.focus();
      }
    });
    el("vgOvUnitSelect")?.addEventListener("change", () => {
      if (roomHintTimer) clearTimeout(roomHintTimer);
      roomHintTimer = setTimeout(refreshRoomSurnameHints, 120);
    });
    el("vgOvRoomInput")?.addEventListener("input", () => {
      if (roomHintTimer) clearTimeout(roomHintTimer);
      roomHintTimer = setTimeout(refreshRoomSurnameHints, 240);
    });

    const openOwnerVerifyModal = (targetUnitId, afterOk) => {
      pendingAfterOwnerVerify = typeof afterOk === "function" ? afterOk : null;
      const uSel = el("vgOvUnitSelect");
      if (uSel && Array.isArray(state.units) && state.units.length) {
        uSel.innerHTML = state.units
          .map((u) => `<option value="${escHtmlAd(u.unit_id)}">${escHtmlAd(u.name || u.unit_id)}</option>`)
          .join("");
        uSel.value = targetUnitId || state.unitId || state.units[0].unit_id;
      }
      if (el("vgOvRoomInput")) el("vgOvRoomInput").value = "";
      el("vgOvSurnameHints")?.classList.add("hidden");
      applyLockedSurnameHint("", 0);
      el("vgOvLast4Wrap")?.classList.add("hidden");
      if (el("vgOvLast4Input")) el("vgOvLast4Input").value = "";
      const fb = el("vgOvFeedback");
      if (fb) {
        fb.style.color = "";
        fb.textContent = "输入房号（如 302）可自动显示本户登记姓氏（如 王＿＿）补全核验；支持夫妻双业主名册。";
      }
      el("vgOwnerVerifyModal")?.classList.remove("hidden");
      setTimeout(() => (el("vgOvRoomInput") || el("vgOvNameInput"))?.focus(), 40);
    };

    el("vgOwnerVerifyStatusBtn")?.addEventListener("click", () => {
      if (activeTenantInfo) return;
      openOwnerVerifyModal(el("vgHostUnitSelect")?.value || state.unitId, null);
    });

    el("vgOvSubmitBtn")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      const uid = el("vgOvUnitSelect")?.value || state.unitId || "8-1";
      const rm = el("vgOvRoomInput")?.value?.trim() || "";
      const nm = el("vgOvNameInput")?.value?.trim() || "";
      const last4 = el("vgOvLast4Input")?.value?.trim() || "";
      const fb = el("vgOvFeedback");
      const minLen = activeSurnameHint ? 1 : 2;
      if (nm.length < minLen) {
        if (fb) {
          fb.style.color = "var(--cp-danger, #dc2626)";
          fb.textContent = activeSurnameHint ? `请补全「${activeSurnameHint}」后面的名字` : "请输入物业登记的业主姓名（至少 2 个字）";
        }
        return;
      }
      btn.disabled = true;
      try {
        const u = applyWsParam(new URL("/api/owner/verify", window.location.origin));
        const r = await fetch(u.toString(), {
          method: "POST",
          headers: authHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({
            unit_id: uid,
            room_no: rm,
            surname_hint: activeSurnameHint,
            owner_name: nm,
            phone_last4: last4,
          }),
        });
        const d = await r.json();
        if (d.need_phone_last4 && !d.ok) {
          el("vgOvLast4Wrap")?.classList.remove("hidden");
          if (fb) {
            fb.style.color = "var(--amber)";
            fb.textContent = d.error || "请补充物业预留手机号后 4 位";
          }
          el("vgOvLast4Input")?.focus();
          return;
        }
        if (!r.ok || !d.ok) {
          if (fb) {
            fb.style.color = "var(--cp-danger, #dc2626)";
            fb.textContent = d.error || "核验未通过，请核对单元与姓名";
          }
          return;
        }
        state.hostVerifyMap[d.unit_id] = {
          token: d.host_verify_token,
          owner_masked: d.owner_masked,
          verified: Boolean(d.verified),
        };
        localStorage.setItem(LS_HOST_VERIFY_MAP, JSON.stringify(state.hostVerifyMap));
        if (el("vgHostUnitSelect")) el("vgHostUnitSelect").value = d.unit_id;
        syncOwnerVerifyBadgeUI();
        const resumeFn = pendingAfterOwnerVerify;
        closeOwnerVerifyModal();
        showToast(`已激活 ${d.unit_id} 业主放行权限（本机常驻免填）`);
        if (resumeFn) await resumeFn();
      } finally {
        btn.disabled = false;
      }
    });

    // Bento Action Tiles & Half-Screen Sheet Controls (3 Orthogonal Roles: Visitor Vehicle / Courier / Independent Tenant)
    const openHostDrawer = (presetKind) => {
      activePassKind = presetKind || "short_visit";
      document.querySelectorAll("#vgPassKindGrid .vg-vp-kind-btn").forEach((b) => {
        b.classList.toggle("is-active", b.getAttribute("data-kind") === activePassKind);
      });
      syncDurationOptions();
      const titleEl = el("vgHostDrawerTitle");
      if (titleEl) {
        titleEl.textContent = "签发访客通行码";
      }
      el("vgOpenTenantSheetBtn")?.classList.add("hidden");
      el("vgHostDrawerOverlay")?.classList.remove("hidden");
    };
    const closeHostDrawer = () => el("vgHostDrawerOverlay")?.classList.add("hidden");
    el("vgCloseHostDrawerBtn")?.addEventListener("click", closeHostDrawer);
    el("vgHostDrawerBackdrop")?.addEventListener("click", closeHostDrawer);

    const openIndependentTenantModal = () => {
      closeHostDrawer();
      el("vgTenantModalTitle").textContent = `租客独立授权（${getSelectedUnitDisplayLabel()}）`;
      el("vgTenantHostBody")?.classList.remove("hidden");
      el("vgTenantSelfBody")?.classList.add("hidden");
      el("vgTenantModal")?.classList.remove("hidden");
      if (typeof refreshTenantListForUnit === "function") refreshTenantListForUnit();
    };

    el("vgBentoVehicleBtn")?.addEventListener("click", () => openHostDrawer("short_visit"));
    el("vgBentoFamilyTenantBtn")?.addEventListener("click", () => {
      openIndependentTenantModal();
    });

    // 1-Tap Instant Courier Wayfinding Card (0 form fields!)
    el("vgBentoQuickCourierBtn")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      btn.disabled = true;
      try {
        const unitVal = activeTenantInfo
          ? activeTenantInfo.unit_id
          : el("vgHostUnitSelect")?.value || state.unitId || "8-1";
        const u = applyWsParam(new URL("/api/visitor/create", window.location.origin));
        const res = await fetch(u.toString(), {
          method: "POST",
          headers: authHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({
            unit_id: unitVal,
            pass_kind: "courier",
            duration_key: "60m",
            note: "外卖/快递寻楼",
            tenant_token: activeTenantToken || "",
          }),
        });
        const d = await res.json();
        if (res.status === 401 && d.auth_required) {
          el("vgAuthBar")?.classList.remove("hidden");
          showToast("请先输入小区访问口令");
          return;
        }
        if (!res.ok || !d.ok) {
          showToast(d.error || "生成外卖寻楼码失败");
          return;
        }
        activeCreatedPass = d.pass;
        saveMyPassLocal(d.pass);
        el("vgCreatedKindTag").textContent = d.pass.pass_kind_label;
        el("vgCreatedValidTag").textContent = `${d.pass.unit_name} · ${d.pass.duration_label}`;
        el("vgCreatedPassCode").textContent = d.pass.pass_code;
        el("vgCreatedPassSub").textContent =
          "纯人行寻楼导引（禁抬车闸） · 已自动复制骑手路线链接，可直接粘贴到外卖备注或微信";
        el("vgCreatedPassBox")?.classList.remove("hidden");
        const shareUrl = buildInviteShareUrl(d.pass.invite_token);
        const comm = (el("vgTitle")?.textContent || "本小区").split("·")[0].trim();
        copyToClipboard(
          `【${comm} · 外卖/快递骑手寻楼卡】\n送达单元：${d.pass.unit_name}（门岗口令 ${d.pass.pass_code} · ${d.pass.duration_label}）\n点开看进门左拐/右拐路线：${shareUrl}`,
          `已生成 ${d.pass.pass_code} 并复制骑手寻楼链接`
        );
        speakText(`已生成${d.pass.unit_name}外卖寻楼码 ${String(d.pass.pass_code || "").split("").join(" ")}`);
      } finally {
        btn.disabled = false;
      }
    });

    el("vgMyPassesPillBtn")?.addEventListener("click", () => {
      const wrap = el("vgMyPassesWrap");
      if (!wrap) return;
      const hiddenNow = wrap.classList.toggle("hidden");
      el("vgMyPassesPillBtn")?.setAttribute("aria-expanded", !hiddenNow ? "true" : "false");
    });

    // Bind iOS Live Camera Shutter modal controls once
    el("vgCloseShutterBtn")?.addEventListener("click", closeLiveShutterModal);
    el("vgShutterBackdrop")?.addEventListener("click", closeLiveShutterModal);
    el("vgShutterAlbumFallbackBtn")?.addEventListener("click", () => {
      const alb = shutterAlbumEl;
      closeLiveShutterModal();
      alb?.click();
    });
    el("vgShutterFlipCamBtn")?.addEventListener("click", () => {
      shutterFacing = shutterFacing === "environment" ? "user" : "environment";
      if (shutterOnCapture) {
        openLiveCameraShutter({
          onCaptureBase64: shutterOnCapture,
          fallbackFileInput: el("vgGuardCamFileInput"),
          albumFileInput: shutterAlbumEl,
        });
      }
    });
    el("vgShutterCaptureBtn")?.addEventListener("click", async () => {
      const vid = el("vgShutterVideo");
      const cb = shutterOnCapture;
      if (!vid || !cb || !vid.videoWidth) return;
      const maxE = 640;
      let w = vid.videoWidth;
      let h = vid.videoHeight;
      if (Math.max(w, h) > maxE) {
        const s = maxE / Math.max(w, h);
        w = Math.round(w * s);
        h = Math.round(h * s);
      }
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      c.getContext("2d").drawImage(vid, 0, 0, w, h);
      const b64 = c.toDataURL("image/jpeg", 0.82);
      closeLiveShutterModal();
      await cb(b64);
    });

    const patrolHeaders = () => {
      const tok = patrolToken || state.token || "";
      return authHeaders({
        "Content-Type": "application/json",
        "X-Parking-Token": tok,
        "X-Workspace-Admin-Token": tok,
      });
    };

    const switchVisitorSubRole = (role) => {
      const target = role === "guest" || role === "guard" ? role : "host";
      document.querySelectorAll("#vgVisitorRoleTabs .vg-seg-btn").forEach((b) => {
        const on = b.getAttribute("data-vrole") === target;
        b.classList.toggle("is-active", on);
        b.setAttribute("aria-selected", on ? "true" : "false");
      });
      el("vgVisitorHostPanel")?.classList.toggle("hidden", target !== "host");
      el("vgVisitorGuestPanel")?.classList.toggle("hidden", target !== "guest");
      el("vgVisitorGuardPanel")?.classList.toggle("hidden", target !== "guard");
      if (target === "guard") {
        el("vgGuardAuthBox")?.classList.toggle("hidden", Boolean(patrolToken));
        if (patrolToken) loadGuardKanbanOverview();
      }
    };

    const loadGuardKanbanOverview = async () => {
      const u = applyWsParam(new URL("/api/patrol/overview", window.location.origin));
      try {
        const r = await fetch(u.toString(), { headers: patrolHeaders(), cache: "no-store" });
        if (!r.ok) {
          if (r.status === 401) el("vgGuardAuthBox")?.classList.remove("hidden");
          return false;
        }
        const d = await r.json();
        el("vgGuardAuthBox")?.classList.add("hidden");
        const bd = d.inspection_board || {};
        const lg = bd.lights || {};
        const meta = el("vgKanbanSummaryMeta");
        if (meta) {
          meta.textContent = `总余 ${bd.total_effective_free ?? 0}/${bd.total_capacity ?? 0} 位 · ${bd.monitored_cameras_count ?? 0} 路相机自动巡航`;
        }
        const rCnt = Number(lg.red_no_parking_count || 0);
        const yCnt = Number(lg.yellow_straddle_count || 0);
        const oCnt = Number(lg.orange_ebike_blocked_count || 0);
        if (el("vgLightRedNum")) el("vgLightRedNum").textContent = String(rCnt);
        if (el("vgLightYellowNum")) el("vgLightYellowNum").textContent = String(yCnt);
        if (el("vgLightOrangeNum")) el("vgLightOrangeNum").textContent = String(oCnt);
        el("vgLightRedBox")?.classList.toggle("has-alert", rCnt > 0);
        el("vgLightYellowBox")?.classList.toggle("has-alert", yCnt > 0);
        el("vgLightOrangeBox")?.classList.toggle("has-alert", oCnt > 0);

        // Zero-Dead-Control Gate Camera Adaptive Display (`0 -> hide`, `1 -> single button`, `>=2 -> select + button`)
        const gWrap = el("vgGateCamWrap");
        const camSel = el("vgGuardLiveCamSelect");
        const camBtn = el("vgGuardLiveCamVerifyBtn");
        const gCams = bd.gate_cameras || [];
        if (gWrap && camSel && camBtn) {
          if (!gCams.length) {
            gWrap.classList.add("hidden");
            camSel.innerHTML = "";
          } else {
            gWrap.classList.remove("hidden");
            camSel.innerHTML = gCams
              .map((c) => `<option value="${escHtmlAd(c.camera_id)}">${escHtmlAd(c.name)}</option>`)
              .join("");
            camSel.classList.toggle("hidden", gCams.length === 1);
            camBtn.textContent = gCams.length === 1 ? `📹 ${gCams[0].name}核验` : "📹 门岗相机核验";
          }
        }

        const tList = el("vgGuardOpenTicketsList");
        if (tList) {
          const openItems = d.tickets || [];
          tList.innerHTML = openItems.length
            ? openItems
                .map(
                  (t) => `<div class="vg-ticket-row">
                    <span>${escHtmlAd(t.summary)}</span>
                    <button type="button" class="vg-btn vg-btn-primary vg-btn-sm" style="background:#059669;flex-shrink:0;" data-resolve-tid="${escHtmlAd(t.ticket_id)}">已处置</button>
                  </div>`
                )
                .join("")
            : `<div style="font-size:12px;color:var(--green);font-weight:700;padding:4px 2px;">✅ 全场停车规范，无禁停违停、跨位或电瓶车霸位</div>`;
        }

        const zStrip = el("vgKanbanZonesStrip");
        const zonesArr = bd.zones || d.zones || [];
        if (zStrip) {
          zStrip.innerHTML = zonesArr
            .map(
              (z) => `<div class="vg-kz-chip ${z.effective_free <= 0 ? "is-zero" : ""}">
                <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escHtmlAd(z.name)}</span>
                <strong>${z.effective_free}/${z.total_capacity}</strong>
              </div>`
            )
            .join("");
        }
        populateGuardZoneSelects(zonesArr);
        return true;
      } catch (_e) {
        return false;
      }
    };

    el("vgRefreshKanbanBtn")?.addEventListener("click", () => {
      loadGuardKanbanOverview();
      showToast("↻ 已刷新全区自动巡检看板");
    });

    el("vgGuardOpenTicketsList")?.addEventListener("click", async (ev) => {
      const btn = ev.target.closest("[data-resolve-tid]");
      if (!btn) return;
      btn.disabled = true;
      const u = applyWsParam(new URL("/api/patrol/resolve", window.location.origin));
      await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({ ticket_id: btn.getAttribute("data-resolve-tid") }),
      }).catch(() => {});
      await loadGuardKanbanOverview();
      state.lastBriefEtag = "";
      refreshBrief(false);
      showToast("✅ 已核销异常并恢复车位状态");
    });

    el("vgVisitorRoleTabs")?.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-vrole]");
      if (b) switchVisitorSubRole(b.getAttribute("data-vrole"));
    });

    const syncDurationOptions = () => {
      const list = VP_PRESET_DURATIONS[activePassKind] || VP_PRESET_DURATIONS.short_visit;
      const dSel = el("vgPassDurationSelect");
      if (dSel) {
        dSel.innerHTML = list
          .map((d) => `<option value="${escHtmlAd(d.key)}">${escHtmlAd(d.label)}</option>`)
          .join("");
      }
      const hint = el("vgPassKindRuleHint");
      if (hint && list[0]) hint.textContent = list[0].hint;
      const isCourier = activePassKind === "courier";
      // Progressive disclosure: 0ms auto-hide plate & note when courier is selected!
      el("vgFieldHostPlate")?.classList.toggle("hidden", isCourier);
      el("vgFieldHostNote")?.classList.toggle("hidden", isCourier);
      const createBtn = el("vgCreatePassBtn");
      if (createBtn) {
        createBtn.textContent = isCourier
          ? "✨ 一键生成外卖/闪送寻楼导引卡"
          : "✨ 生成 4 位通行码 & 微信贵宾邀约卡";
      }
      const plateLbl = el("vgHostPlateLabel");
      if (plateLbl) {
        plateLbl.textContent = activePassKind === "family_long" ? "亲属车牌（建议直填或由家人绑定）" : "访客车牌（选填）";
      }
    };
    syncDurationOptions();
    el("vgPassDurationSelect")?.addEventListener("change", () => {
      const list = VP_PRESET_DURATIONS[activePassKind] || [];
      const cur = list.find((d) => d.key === el("vgPassDurationSelect")?.value);
      if (cur && el("vgPassKindRuleHint")) el("vgPassKindRuleHint").textContent = cur.hint;
    });

    el("vgPassKindGrid")?.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-kind]");
      if (!btn) return;
      activePassKind = btn.getAttribute("data-kind") || "short_visit";
      document.querySelectorAll("#vgPassKindGrid .vg-vp-kind-btn").forEach((b) => {
        b.classList.toggle("is-active", b === btn);
      });
      syncDurationOptions();
    });

    const stripNestedUnitParens = (uName) =>
      String(uName || "")
        .replace(/[（(].*?[）)]/g, "")
        .trim();

    const loadMySavedPasses = () => {
      try {
        const raw = JSON.parse(localStorage.getItem(LS_MY_PASSES) || "[]");
        if (!Array.isArray(raw)) return [];
        const nowSec = Date.now() / 1000;
        // Immediately purge locally known expired items so stale passes NEVER sit around!
        const alive = raw.filter((x) => x && x.pass_id && (!x.valid_until || Number(x.valid_until) > nowSec));
        if (alive.length !== raw.length) {
          localStorage.setItem(LS_MY_PASSES, JSON.stringify(alive));
        }
        state.myInviteTokensCache = alive.map((x) => x.invite_token).filter(Boolean);
        return alive;
      } catch (_e) {
        return [];
      }
    };

    const saveMyPassLocal = (p) => {
      const cur = loadMySavedPasses().filter((x) => x.pass_id !== p.pass_id);
      cur.unshift({
        pass_id: p.pass_id,
        pass_code: p.pass_code,
        invite_token: p.invite_token,
        unit_name: p.unit_name,
        unit_short_name: p.unit_short_name || stripNestedUnitParens(p.unit_name),
        pass_kind: p.pass_kind || "short_visit",
        pass_kind_label: p.pass_kind_label,
        short_kind_tag: p.short_kind_tag || "",
        duration_label: p.duration_label,
        plate_masked: p.plate_masked || p.plate_number || "",
        pedestrian_only: Boolean(p.pedestrian_only),
        multi_entry: p.multi_entry !== false,
        entry_count: Number(p.entry_count || 0),
        status: p.status || "ACTIVE",
        created_at: Number(p.created_at || Date.now() / 1000),
        valid_until: Number(p.valid_until || 0),
        extend_hours: Number(p.extend_hours || (["overnight", "family_long"].includes(p.pass_kind) ? 24 : 4)),
        extend_label: p.extend_label || (["overnight", "family_long"].includes(p.pass_kind) ? "延期1天" : "延期4小时"),
        when_label: p.when_label || "",
      });
      const trimmed = cur.slice(0, 10);
      localStorage.setItem(LS_MY_PASSES, JSON.stringify(trimmed));
      state.myInviteTokensCache = trimmed.map((x) => x.invite_token).filter(Boolean);
      renderMyPassesList(true);
    };

    const renderMyPassesList = (autoOpenIfNonEmpty = false) => {
      const list = loadMySavedPasses();
      const wrap = el("vgMyPassesWrap");
      const box = el("vgMyPassesList");
      const pillBtn = el("vgMyPassesPillBtn");
      const cntNum = el("vgMyPassesCountNum");
      if (pillBtn && cntNum) {
        cntNum.textContent = String(list.length);
        pillBtn.classList.toggle("hidden", list.length === 0);
      }
      if (!wrap || !box) return;
      if (list.length === 0) {
        wrap.classList.add("hidden");
        box.innerHTML = "";
        return;
      }
      if (autoOpenIfNonEmpty) wrap.classList.remove("hidden");
      box.innerHTML = list
        .map((p) => {
          const cd = formatLocalPassCountdown(p.valid_until, p.created_at);
          const uShort = p.unit_short_name || stripNestedUnitParens(p.unit_name);
          const rawKind = String(p.short_kind_tag || p.pass_kind_label || "访客")
            .replace(/^[^\u4e00-\u9fa5A-Za-z0-9]+\s*/, "")
            .replace(/亲友短时探访|亲友来访|亲友/g, "访客");
          const plateBit = p.plate_masked
            ? ` · ${escHtmlAd(p.plate_masked)}`
            : p.pedestrian_only
            ? " · 单次寻楼"
            : " · 多次进出";
          const entryBit = Number(p.entry_count || 0) > 0 ? ` · 已入园${p.entry_count}次` : "";
          const expTxt = p.status === "USED" ? "🛵 已核销单次入园" : `${cd.urgent ? "⏰ " : "🟢 "}${cd.label || p.when_label}${entryBit}`;
          const canExt = !p.pedestrian_only && p.status !== "USED" && p.invite_token;
          const extHours = Number(p.extend_hours || (["overnight", "family_long"].includes(p.pass_kind) ? 24 : 4));
          const extLabel = p.extend_label || (extHours >= 24 ? "延期1天" : "延期4小时");
          return `<div class="vg-pass-live-card ${cd.urgent ? "is-urgent" : ""}">
            <div class="vg-pass-live-main">
              <div class="vg-pass-live-top">
                <strong class="vg-pass-code-mono">${escHtmlAd(p.status === "USED" ? "已核销" : p.pass_code)}</strong>
                <span>${escHtmlAd(rawKind)} · ${escHtmlAd(uShort)}${plateBit}</span>
              </div>
              <span class="vg-pass-exp-line">${escHtmlAd(expTxt)}</span>
            </div>
            <div class="vg-pass-live-acts">
              ${
                p.status !== "USED" && p.invite_token
                  ? `<button type="button" class="vg-today-mini-btn" data-share-tok="${escHtmlAd(p.invite_token)}" data-share-code="${escHtmlAd(p.pass_code)}" data-share-unit="${escHtmlAd(uShort)}" data-share-ped="${p.pedestrian_only ? "1" : "0"}">分享</button>`
                  : ""
              }
              ${
                canExt
                  ? `<button type="button" class="vg-today-mini-btn" data-ext-tok="${escHtmlAd(p.invite_token)}" data-ext-hours="${extHours}">${escHtmlAd(extLabel)}</button>`
                  : ""
              }
              <button type="button" class="vg-today-mini-btn" style="color:#dc2626;" data-revoke-pid="${escHtmlAd(p.pass_id)}" data-revoke-tok="${escHtmlAd(p.invite_token || "")}">作废</button>
            </div>
          </div>`;
        })
        .join("");
    };

    const syncMyPassesFromServer = async () => {
      const localList = loadMySavedPasses();
      const toks = localList.map((x) => x.invite_token).filter(Boolean);
      if (!toks.length) {
        renderMyPassesList(false);
        return;
      }
      try {
        const u = applyWsParam(new URL("/api/visitor/my-passes", window.location.origin));
        const r = await fetch(u.toString(), {
          method: "POST",
          headers: authHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({ invite_tokens: toks }),
        });
        if (!r.ok) return;
        const d = await r.json();
        if (!d.ok || !Array.isArray(d.active)) return;
        const synced = d.active.map((p) => ({
          pass_id: p.pass_id,
          pass_code: p.pass_code,
          invite_token: p.invite_token,
          unit_name: p.unit_name,
          unit_short_name: p.unit_short_name || stripNestedUnitParens(p.unit_name),
          pass_kind: p.pass_kind || "short_visit",
          pass_kind_label: p.pass_kind_label,
          short_kind_tag: p.short_kind_tag || "",
          duration_label: p.duration_label,
          plate_masked: p.plate_masked || "",
          pedestrian_only: Boolean(p.pedestrian_only),
          multi_entry: p.multi_entry !== false,
          entry_count: Number(p.entry_count || 0),
          status: p.status || "ACTIVE",
          created_at: Number(p.created_at || 0),
          valid_until: Number(p.valid_until || 0),
          extend_hours: Number(p.extend_hours || (["overnight", "family_long"].includes(p.pass_kind) ? 24 : 4)),
          extend_label: p.extend_label || (["overnight", "family_long"].includes(p.pass_kind) ? "延期1天" : "延期4小时"),
          when_label: p.when_label || "",
        }));
        localStorage.setItem(LS_MY_PASSES, JSON.stringify(synced));
        state.myInviteTokensCache = synced.map((x) => x.invite_token).filter(Boolean);
        renderMyPassesList(synced.length > 0);
      } catch (_) {}
    };
    state.syncMyPassesFn = syncMyPassesFromServer;

    renderMyPassesList(true);
    syncMyPassesFromServer();
    setInterval(syncMyPassesFromServer, 30000);
    // Live 15s local minute-granularity countdown refresh (zero extra network traffic; purges immediately on expiry!)
    setInterval(() => {
      if (document.hidden) return;
      const listNow = loadMySavedPasses();
      if (!listNow.length) return;
      const anyJustExpired = listNow.some(
        (x) => x.valid_until && Number(x.valid_until) <= Date.now() / 1000
      );
      if (anyJustExpired) {
        syncMyPassesFromServer();
      } else {
        renderMyPassesList(false);
      }
    }, 15000);

    el("vgMyPassesList")?.addEventListener("click", async (ev) => {
      const shareBtn = ev.target.closest("[data-share-tok]");
      if (shareBtn) {
        const itok = shareBtn.getAttribute("data-share-tok");
        const code = shareBtn.getAttribute("data-share-code");
        const uShort = shareBtn.getAttribute("data-share-unit");
        const isPed = shareBtn.getAttribute("data-share-ped") === "1";
        const pObj = {
          invite_token: itok,
          pass_code: code,
          unit_name: uShort,
          pass_kind_label: isPed ? "外卖寻楼" : "亲友来访",
          pedestrian_only: isPed,
          multi_entry: !isPed,
        };
        const sp = buildCleanPassSharePayload(pObj);
        shareOrCopyText(sp.title, sp.bodyNoUrl, sp.url, `已复制 ${code} 通行文案`, pObj);
        return;
      }
      const extBtn = ev.target.closest("[data-ext-tok]");
      if (extBtn) {
        const itok = extBtn.getAttribute("data-ext-tok");
        const addH = Number(extBtn.getAttribute("data-ext-hours") || 4);
        extBtn.disabled = true;
        const u = applyWsParam(new URL("/api/visitor/extend", window.location.origin));
        const r = await fetch(u.toString(), {
          method: "POST",
          headers: authHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({ invite_token: itok, add_hours: addH }),
        }).catch(() => null);
        const d = r ? await r.json().catch(() => ({})) : {};
        if (r && r.ok && d.ok) {
          saveMyPassLocal(d.pass);
          await syncMyPassesFromServer();
          showToast(`✅ 通行码 ${d.pass.pass_code} 已顺延 ${addH >= 24 ? "1 天" : addH + " 小时"}`);
        } else {
          extBtn.disabled = false;
          showToast(d.error || "顺延失败");
        }
        return;
      }
      const btn = ev.target.closest("[data-revoke-pid]");
      if (!btn) return;
      const pid = btn.getAttribute("data-revoke-pid");
      const itok = btn.getAttribute("data-revoke-tok");
      btn.disabled = true;
      const u = applyWsParam(new URL("/api/visitor/revoke", window.location.origin));
      await fetch(u.toString(), {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ pass_id: pid, invite_token: itok }),
      }).catch(() => {});
      const rem = loadMySavedPasses().filter((x) => x.pass_id !== pid);
      localStorage.setItem(LS_MY_PASSES, JSON.stringify(rem));
      state.myInviteTokensCache = rem.map((x) => x.invite_token).filter(Boolean);
      renderMyPassesList(false);
      fetchAndRenderTodayBriefing(false, true);
      showToast("🗑️ 已作废并清理该通行码");
    });

    const buildInviteShareUrl = (invTok) => {
      const u = applyWsParam(new URL(window.location.pathname || "/", window.location.origin));
      u.searchParams.set("visit", invTok);
      return u.toString();
    };

    const buildCleanPassSharePayload = (p) => {
      const shareUrl = buildInviteShareUrl(p.invite_token);
      const comm = (el("vgTitle")?.textContent || "本小区").split("·")[0].trim();
      const uClean = stripNestedUnitParens(p.unit_name || "");
      const durClean = String(p.duration_label || "")
        .replace(/[（(]至\s*([^）)]+)[）)]/g, "至$1")
        .trim();
      const isPed = Boolean(p.pedestrian_only);
      const ruleTxt = isPed || p.multi_entry === false ? "单次入园有效" : "有效期内可多次进出";
      const title = isPed ? `${comm} · 骑手寻楼卡` : `${comm} · 来访通行证`;
      const bodyNoUrl = isPed
        ? `【${comm} · 骑手寻楼卡】\n送达：${uClean} ｜ 口令：${p.pass_code}\n时效：${durClean || "45分钟"} · ${ruleTxt}\n单元门路线：`
        : `【${comm} · 来访通行证】\n受访：${uClean} ｜ 通行码：${p.pass_code}${p.plate_number ? " ｜ 车牌：" + p.plate_number : ""}\n时效：${durClean || "今日有效"} · ${ruleTxt}\n路线与绑牌：`;
      return {
        title,
        bodyNoUrl,
        fullText: `${bodyNoUrl}${shareUrl}`,
        url: shareUrl,
      };
    };

    let pendingCreateReqId = "";
    const submitHostPassCreate = async () => {
      const btn = el("vgCreatePassBtn");
      const orig = btn ? btn.textContent : "生成 4 位通行码";
      if (!pendingCreateReqId) {
        pendingCreateReqId = `cr_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
      }
      if (btn) {
        btn.disabled = true;
        btn.textContent = "生成中…";
      }
      try {
        const unitVal = activeTenantInfo ? activeTenantInfo.unit_id : el("vgHostUnitSelect")?.value || state.unitId || "8-1";
        const selDurKey = el("vgPassDurationSelect")?.value || (activePassKind === "courier" ? "60m" : "4h");
        const durMeta = (VP_PRESET_DURATIONS[activePassKind] || []).find((x) => x.key === selDurKey);
        const effKind = (durMeta && durMeta.actualKind) || activePassKind;
        const unitVerifyTok = getHostVerifyTokenForUnit(unitVal);
        const u = applyWsParam(new URL("/api/visitor/create", window.location.origin));
        const res = await fetchWithTimeout(
          u.toString(),
          {
            method: "POST",
            headers: authHeaders({
              "Content-Type": "application/json",
              ...(unitVerifyTok ? { "X-Host-Verify-Token": unitVerifyTok } : {}),
            }),
            body: JSON.stringify({
              unit_id: unitVal,
              pass_kind: effKind,
              duration_key: selDurKey,
              plate_number: effKind === "courier" ? "" : el("vgHostPrePlateInput")?.value?.trim() || "",
              note: effKind === "courier" ? "外卖/闪送寻楼" : el("vgHostNoteInput")?.value?.trim() || "",
              tenant_token: activeTenantToken || "",
              host_verify_token: unitVerifyTok,
              client_req_id: pendingCreateReqId,
            }),
          },
          7000
        );
        const d = await res.json();
        if (res.status === 401 && d.owner_verify_required) {
          openOwnerVerifyModal(unitVal, submitHostPassCreate);
          return;
        }
        if (res.status === 401) {
          el("vgAuthBar")?.classList.remove("hidden");
          showToast("请先输入小区访问口令");
          return;
        }
        if (!res.ok || !d.ok) {
          pendingCreateReqId = "";
          showToast(d.error || "生成失败");
          return;
        }
        pendingCreateReqId = "";
        activeCreatedPass = d.pass;
        saveMyPassLocal(d.pass);
        closeHostDrawer();
        el("vgCreatedKindTag").textContent = d.pass.pass_kind_label;
        el("vgCreatedValidTag").textContent = `${d.pass.unit_name} · ${d.pass.duration_label}`;
        el("vgCreatedPassCode").textContent = d.pass.pass_code;
        el("vgCreatedPassSub").textContent = d.pass.pedestrian_only
          ? "🛵 一次性骑手寻楼码：门岗核验入园一次后即刻核销，转发他人无效"
          : d.pass.has_plate
          ? `已绑车牌 ${d.pass.plate_number || d.pass.plate_masked} · 有效期内可多次进出，到期自动失效`
          : "有效期内亲友可多次进出，到期自动失效；点下方发给访客绑车牌与看路线";
        el("vgShowCreatedQrBtn")?.classList.remove("hidden");
        el("vgCopyInviteWechatBtn")?.classList.remove("hidden");
        el("vgCreatedPassBox")?.classList.remove("hidden");
        const spokenCode = String(d.pass.pass_code || "").split("").join(" ");
        const confirmVoice = d.pass.pedestrian_only
          ? `已生成${d.pass.unit_name}外卖寻楼码 ${spokenCode}`
          : `已生成${d.pass.unit_name}来访通行码 ${spokenCode}`;
        speakText(confirmVoice);
        showToast(`已生成通行码 ${d.pass.pass_code}`);
      } catch (_e) {
        showToast("网络异常，请重试");
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.textContent = orig;
        }
      }
    };

    el("vgCreatePassBtn")?.addEventListener("click", submitHostPassCreate);

    let activeQrShareText = "";
    const openQrPassModal = (passObj, preCopiedText = "") => {
      if (!passObj) return;
      const sp = buildCleanPassSharePayload(passObj);
      activeQrShareText = preCopiedText || sp.fullText;
      const uClean = stripNestedUnitParens(passObj.unit_name || "");
      el("vgQrPassTitle").textContent = `${uClean} · 通行码 ${passObj.pass_code || ""}`;
      if (el("vgQrPassSub")) {
        el("vgQrPassSub").textContent = preCopiedText
          ? "✅ 文案已复制 · 可点下方打开微信粘贴，或用手机微信扫码直接转发"
          : "向门岗出示大字码，或用手机微信扫码打开通行证转发给访客";
      }
      el("vgQrHeroCode").textContent = passObj.pass_code || "----";
      const qrImg = el("vgQrSvgImg");
      if (qrImg) {
        const qUrl = applyWsParam(new URL("/api/public/qr.svg", window.location.origin));
        qUrl.searchParams.set("text", sp.url);
        qUrl.searchParams.set("size", "200");
        qrImg.src = qUrl.toString();
      }
      el("vgQrPassModal")?.classList.remove("hidden");
    };
    state.openShareQrSheetFn = openQrPassModal;
    const closeQrPassModal = () => el("vgQrPassModal")?.classList.add("hidden");
    el("vgCloseQrPassBtn")?.addEventListener("click", closeQrPassModal);
    el("vgQrPassBackdrop")?.addEventListener("click", closeQrPassModal);
    el("vgQrCopyCardBtn")?.addEventListener("click", () => {
      if (activeQrShareText) copyToClipboard(activeQrShareText, "✅ 已复制通行证文案，可直接粘贴到微信");
    });
    el("vgQrOpenWechatBtn")?.addEventListener("click", () => {
      if (activeQrShareText) copyToClipboard(activeQrShareText, "✅ 已复制文案，正在唤起微信粘贴发送");
    });
    el("vgShowCreatedQrBtn")?.addEventListener("click", () => openQrPassModal(activeCreatedPass));
    el("vgGuestShowQrBtn")?.addEventListener("click", () => {
      if (activeGuestPass) openQrPassModal(Object.assign({}, activeGuestPass, { invite_token: activeInviteToken }));
    });

    el("vgCopyInviteWechatBtn")?.addEventListener("click", () => {
      if (!activeCreatedPass) return;
      const sp = buildCleanPassSharePayload(activeCreatedPass);
      shareOrCopyText(sp.title, sp.bodyNoUrl, sp.url, "✅ 已复制通行证文案，可粘贴到微信", activeCreatedPass);
    });
    el("vgCopyOnlyInviteBtn")?.addEventListener("click", () => {
      if (!activeCreatedPass) return;
      const sp = buildCleanPassSharePayload(activeCreatedPass);
      copyToClipboard(sp.fullText, "✅ 已复制通行证文案与链接");
    });

    el("vgRevokeCreatedBtn")?.addEventListener("click", async () => {
      if (!activeCreatedPass) return;
      const u = applyWsParam(new URL("/api/visitor/revoke", window.location.origin));
      await fetch(u.toString(), {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ pass_id: activeCreatedPass.pass_id, invite_token: activeCreatedPass.invite_token }),
      }).catch(() => {});
      el("vgCreatedPassBox")?.classList.add("hidden");
      activeCreatedPass = null;
      showToast("🗑️ 已作废该访客通行码");
    });

    // Live Client Auto-Expiration Watcher: flip open pass cards to EXPIRED the moment `valid_until` passes!
    setInterval(() => {
      const nowSec = Date.now() / 1000;
      if (activeCreatedPass && Number(activeCreatedPass.valid_until || 0) > 0 && nowSec >= Number(activeCreatedPass.valid_until)) {
        if (el("vgCreatedPassCode") && el("vgCreatedPassCode").textContent !== "已过期") {
          el("vgCreatedPassCode").textContent = "已过期";
          if (el("vgCreatedPassSub")) el("vgCreatedPassSub").textContent = "⏰ 该通行码已到期自动失效，如需继续使用请重新生成";
          el("vgShowCreatedQrBtn")?.classList.add("hidden");
          el("vgCopyInviteWechatBtn")?.classList.add("hidden");
        }
      }
      if (activeGuestPass && Number(activeGuestPass.valid_until || 0) > 0 && nowSec >= Number(activeGuestPass.valid_until)) {
        if (el("vgGuestPassCode") && el("vgGuestPassCode").textContent !== "已过期") {
          el("vgGuestPassCode").textContent = "已过期";
          if (el("vgGuestStatusPill")) el("vgGuestStatusPill").textContent = "⏰ 已到期失效";
          if (el("vgGuestParkingHint")) el("vgGuestParkingHint").textContent = "该来访通行证已过有效期自动失效，请联系受访业主重新发放。";
          el("vgGuestShowQrBtn")?.classList.add("hidden");
          el("vgWayfindingCard")?.classList.add("hidden");
        }
      }
    }, 15000);

    // Host 1-Sentence Voice Invitation Auto-Fill + Inline Editable Bar + Province Quick Chips
    const syncProvQuickChipsActive = (val) => {
      const firstCh = String(val || "").trim().charAt(0);
      document.querySelectorAll("#vgProvinceQuickBar .vg-prov-chip").forEach((c) => {
        c.classList.toggle("is-active", c.getAttribute("data-prov") === firstCh);
      });
    };

    el("vgHostPrePlateInput")?.addEventListener("focus", () => {
      el("vgProvinceQuickBar")?.classList.remove("hidden");
      syncProvQuickChipsActive(el("vgHostPrePlateInput")?.value);
    });
    el("vgHostPrePlateInput")?.addEventListener("input", (ev) => {
      syncProvQuickChipsActive(ev.target.value);
    });
    el("vgProvinceQuickBar")?.addEventListener("click", (ev) => {
      const chip = ev.target.closest("[data-prov]");
      const inp = el("vgHostPrePlateInput");
      if (!chip || !inp) return;
      const prov = chip.getAttribute("data-prov") || "鄂";
      const cur = inp.value.trim().toUpperCase();
      if (!cur) {
        inp.value = prov;
      } else if (/^[A-HJ-NP-Z0-9]/.test(cur)) {
        inp.value = `${prov}${cur.replace(/^[2二]/, "")}`;
      } else {
        inp.value = `${prov}${cur.slice(1)}`;
      }
      syncProvQuickChipsActive(inp.value);
      inp.focus();
    });

    el("vgToggleManualSpeechBtn")?.addEventListener("click", () => {
      const editRow = el("vgHostSpeechEditRow");
      if (!editRow) return;
      const isHidden = editRow.classList.toggle("hidden");
      if (!isHidden) el("vgHostSpeechEditInput")?.focus();
    });

    const applySpokenHostInvite = async (rawText) => {
      const clean = String(rawText || "").trim();
      if (!clean) return;
      el("vgHostSpeechEditRow")?.classList.remove("hidden");
      const editInp = el("vgHostSpeechEditInput");
      if (editInp) editInp.value = clean;
      const u = applyWsParam(new URL("/api/visitor/parse-speech", window.location.origin));
      const res = await fetch(u.toString(), {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ text: clean }),
      });
      const d = await res.json();
      if (!d.ok) return;
      if (d.pass_kind && VP_PRESET_DURATIONS[d.pass_kind]) {
        activePassKind = d.pass_kind;
        document.querySelectorAll("#vgPassKindGrid .vg-vp-kind-btn").forEach((b) => {
          b.classList.toggle("is-active", b.getAttribute("data-kind") === activePassKind);
        });
        syncDurationOptions();
      }
      if (d.duration_key && el("vgPassDurationSelect")) {
        el("vgPassDurationSelect").value = d.duration_key;
        el("vgFieldHostDuration")?.classList.add("is-voice-filled");
      }
      if (d.unit_id && el("vgHostUnitSelect")) {
        el("vgHostUnitSelect").value = d.unit_id;
        el("vgFieldHostUnit")?.classList.add("is-voice-filled");
      }
      if ((d.plate_number || d.plate_tail_candidate) && el("vgHostPrePlateInput")) {
        el("vgHostPrePlateInput").value = d.plate_number || d.plate_tail_candidate;
        el("vgFieldHostPlate")?.classList.add("is-voice-filled");
        syncProvQuickChipsActive(el("vgHostPrePlateInput").value);
      }
      if (d.plate_uncertain_province) {
        el("vgProvinceQuickBar")?.classList.remove("hidden");
      }
      if (d.note && el("vgHostNoteInput")) {
        el("vgHostNoteInput").value = d.note;
        el("vgFieldHostNote")?.classList.add("is-voice-filled");
      }
      const echo = el("vgHostVoiceEcho");
      if (echo) {
        echo.textContent = d.plate_uncertain_province
          ? `✅ 已智能纠偏回填车牌（若首字省份不同，点下方简称胶囊一键切换，也可在上方框内直接改字）`
          : `✅ 已识别回填 — 若有偏差可在上方框内改字重解，或直接微调下方菜单`;
        echo.classList.remove("hidden");
      }
      showToast("✅ 已识别回填，支持直接改字或点选省份简称调整");
    };

    el("vgReparseSpeechBtn")?.addEventListener("click", () => {
      applySpokenHostInvite(el("vgHostSpeechEditInput")?.value || "");
    });
    el("vgHostSpeechEditInput")?.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        applySpokenHostInvite(ev.target.value || "");
      }
    });

    bindSiriVoicePill(
      el("vgHostVoiceFillBtn"),
      "说话填单",
      applySpokenHostInvite,
      "vgHostSpeechEditInput"
    );

    // Apple Maps Heading-Up + Smart Auto-Framing Sanitized Wayfinding Renderer
    let lastWfData = null;
    let wfHeadingUp = true;
    let wfExpanded = false;

    const computeSmartWayfindingViewBox = (wf, ww, wh, rotDeg, useHeadingUp) => {
      const px = (v) => (Number(v || 0) / 100) * ww;
      const py = (v) => (Number(v || 0) / 100) * wh;
      const cx = ww / 2;
      const cy = wh / 2;
      const rad = ((useHeadingUp ? rotDeg : 0) * Math.PI) / 180.0;
      const cosA = Math.cos(rad);
      const sinA = Math.sin(rad);
      const rotPt = (x, y) => [
        cx + (x - cx) * cosA - (y - cy) * sinA,
        cy + (x - cx) * sinA + (y - cy) * cosA,
      ];

      if (!useHeadingUp) {
        return { vb: `0 0 ${ww.toFixed(2)} ${wh.toFixed(2)}`, invScale: 0.92 };
      }

      const routeSvg = (wf.path_points || []).map(([x, y]) => [px(x), py(y)]);
      const focusRaw = [
        [px(wf.origin.x), py(wf.origin.y)],
        [px(wf.target.door_x), py(wf.target.door_y)],
        ...routeSvg,
      ];
      // Include neighboring buildings along the route corridor as visual landmarks
      (wf.buildings || []).forEach((b) => {
        const bx = px(b.map_x);
        const by = py(b.map_y);
        if (b.is_target) {
          focusRaw.push([bx, by]);
          return;
        }
        const nearRoute = routeSvg.some(([rx, ry]) => Math.hypot(bx - rx, by - ry) <= 30.0);
        if (nearRoute) focusRaw.push([bx, by]);
      });

      let minX = 1e9, minY = 1e9, maxX = -1e9, maxY = -1e9;
      focusRaw.forEach(([x, y]) => {
        const [rx, ry] = rotPt(x, y);
        if (rx < minX) minX = rx;
        if (ry < minY) minY = ry;
        if (rx > maxX) maxX = rx;
        if (ry > maxY) maxY = ry;
      });

      // Add extra headroom above target & below origin so callout badges never clip!
      let spanX = Math.max(44, (maxX - minX) * 1.34 + 14);
      let spanY = Math.max(36, (maxY - minY) * 1.38 + 16);
      const stageEl = el("vgWfStageBox");
      const stageAspect =
        stageEl && stageEl.clientWidth > 40 && stageEl.clientHeight > 40
          ? stageEl.clientWidth / stageEl.clientHeight
          : 1.85;
      if (spanX / spanY < stageAspect) {
        spanX = spanY * stageAspect;
      } else {
        spanY = spanX / stageAspect;
      }
      const midX = (minX + maxX) / 2;
      const midY = (minY + maxY) / 2;
      const scaleRatio = Math.max(spanX / ww, spanY / wh);
      const invScale = Math.max(0.54, Math.min(1.0, scaleRatio * 1.08));
      return {
        vb: `${(midX - spanX / 2).toFixed(2)} ${(midY - spanY / 2).toFixed(2)} ${spanX.toFixed(2)} ${spanY.toFixed(2)}`,
        invScale,
      };
    };

    const renderWayfindingCard = (wf) => {
      if (!wf || !wf.ok) return;
      lastWfData = wf;
      if (Array.isArray(wf.gates) && wf.gates.length) {
        state.wayfindingGates = wf.gates;
      }
      const card = el("vgWayfindingCard");
      const svg = el("vgWfSvg");
      if (!card || !svg) return;
      card.classList.remove("hidden");
      if (el("vgWfHeadline")) el("vgWfHeadline").textContent = wf.headline_turn || "⬆️ 顺路直达";
      if (el("vgWfSubline")) el("vgWfSubline").textContent = wf.summary_instruction || "";

      const ww = Number(wf.world_w || 145);
      const wh = Number(wf.world_h || 100);
      const px = (v) => +((Number(v || 0) / 100) * ww).toFixed(2);
      const py = (v) => +((Number(v || 0) / 100) * wh).toFixed(2);

      const rot = wfHeadingUp ? Number(wf.heading_deg || 0) : 0;
      const { vb, invScale } = computeSmartWayfindingViewBox(wf, ww, wh, Number(wf.heading_deg || 0), wfHeadingUp);
      svg.setAttribute("viewBox", vb);

      const cx = (ww / 2).toFixed(2);
      const cy = (wh / 2).toFixed(2);
      const unrot = (-rot).toFixed(1);

      let gBody = "";
      // 1. Subtle courtyard lawns
      (wf.greens || []).forEach((gr) => {
        gBody += `<rect x="${px(gr.x)}" y="${py(gr.y)}" width="${px(gr.w)}" height="${py(gr.h)}" rx="2.0" fill="rgba(52, 199, 89, 0.08)"/>`;
      });

      // 2. Apple Maps 3-layer cased vehicular roads
      (wf.roads || []).forEach((r) => {
        const pts = (r.points || []).map(([x, y]) => `${px(x)},${py(y)}`).join(" ");
        if (pts) {
          const rw = Math.max(2.2, Number(r.width || 4.2));
          gBody += `<polyline points="${pts}" fill="none" stroke="rgba(30, 41, 59, 0.18)" stroke-width="${(rw + 0.55).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`;
          gBody += `<polyline points="${pts}" fill="none" stroke="#e2e8f0" stroke-width="${rw.toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`;
        }
      });

      // 3. Delicate contrast-haloed courtyard walkways (no ugly heavy dashes!)
      (wf.walkways || []).forEach((w) => {
        const pts = (w.points || []).map(([x, y]) => `${px(x)},${py(y)}`).join(" ");
        if (pts) {
          gBody += `<polyline points="${pts}" fill="none" stroke="rgba(255, 255, 255, 0.85)" stroke-width="${(1.3 * invScale).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`;
          gBody += `<polyline points="${pts}" fill="none" stroke="#0d9488" stroke-width="${(0.75 * invScale).toFixed(2)}" stroke-dasharray="${(0.8 * invScale).toFixed(2)},${(1.4 * invScale).toFixed(2)}" stroke-linecap="round"/>`;
        }
      });

      // 4. Glowing Apple Maps emerald walking route + directional chevrons `➤`
      const routeArr = (wf.path_points || []).map(([x, y]) => [px(x), py(y)]);
      const routePts = routeArr.map(([x, y]) => `${x},${y}`).join(" ");
      if (routePts) {
        gBody += `<polyline points="${routePts}" fill="none" stroke="#ffffff" stroke-width="${(3.8 * invScale).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`;
        gBody += `<polyline points="${routePts}" fill="none" stroke="#059669" stroke-width="${(2.2 * invScale).toFixed(2)}" stroke-linecap="round" stroke-linejoin="round"/>`;
        // Draw crisp white directional chevrons along the route
        let accum = 0;
        let nextAt = 6.5 * invScale;
        const stepChev = 11.0 * invScale;
        for (let i = 0; i < routeArr.length - 1; i++) {
          const [x1, y1] = routeArr[i];
          const [x2, y2] = routeArr[i + 1];
          const dx = x2 - x1;
          const dy = y2 - y1;
          const seg = Math.hypot(dx, dy);
          if (seg < 0.2) continue;
          const ang = (Math.atan2(dy, dx) * 180) / Math.PI;
          while (nextAt <= accum + seg - 2.0 * invScale) {
            const t = (nextAt - accum) / seg;
            const mx = x1 + dx * t;
            const my = y1 + dy * t;
            const s = 0.85 * invScale;
            gBody += `<polygon transform="translate(${mx.toFixed(2)} ${my.toFixed(2)}) rotate(${ang.toFixed(1)})" points="${(1.2 * s).toFixed(2)},0 ${(-0.8 * s).toFixed(2)},${(-0.8 * s).toFixed(2)} ${(-0.35 * s).toFixed(2)},0 ${(-0.8 * s).toFixed(2)},${(0.8 * s).toFixed(2)}" fill="#ffffff"/>`;
            nextAt += stepChev;
          }
          accum += seg;
        }
      }

      const ox = px(wf.origin.x);
      const oy = py(wf.origin.y);
      const tx = px(wf.target.door_x);
      const ty = py(wf.target.door_y);

      // 5. Crisp upright Apple Maps Building Pills (zero giant boxy rectangles colliding with roads!)
      (wf.buildings || []).forEach((b) => {
        const cxB = px(b.map_x);
        const cyB = py(b.map_y);
        if (b.is_target) {
          // Soft emerald footprint aura on target building; unified callout rendered at door if close!
          const distToDoor = Math.hypot(cxB - tx, cyB - ty);
          gBody += `<circle cx="${cxB.toFixed(2)}" cy="${cyB.toFixed(2)}" r="${(4.6 * invScale).toFixed(2)}" fill="rgba(5, 150, 105, 0.14)"/>`;
          if (distToDoor >= 9.5 * invScale) {
            const bShort = `${String(b.unit_id || "").split("-")[0]}栋`;
            const pw = (bShort.length * 2.2 + 3.2) * invScale;
            const ph = 3.6 * invScale;
            gBody += `<g data-wf-unit="${escHtmlAd(b.unit_id)}" transform="translate(${cxB.toFixed(2)} ${cyB.toFixed(2)}) rotate(${unrot})" style="cursor:pointer;">
              <rect x="${(-pw / 2).toFixed(2)}" y="${(-ph / 2).toFixed(2)}" width="${pw.toFixed(2)}" height="${ph.toFixed(2)}" rx="${(1.2 * invScale).toFixed(2)}" fill="#ecfdf5" stroke="#059669" stroke-width="${(0.5 * invScale).toFixed(2)}"/>
              <text x="0" y="${(0.95 * invScale).toFixed(2)}" text-anchor="middle" font-size="${(2.6 * invScale).toFixed(2)}" font-weight="800" fill="#065f46">${escHtmlAd(bShort)}</text>
            </g>`;
          }
          return;
        }
        const lbl = b.short_label || b.unit_id;
        const pw = Math.max(7.2, lbl.length * 2.15 + 3.0) * invScale;
        const ph = 3.6 * invScale;
        gBody += `<g data-wf-unit="${escHtmlAd(b.unit_id)}" transform="translate(${cxB.toFixed(2)} ${cyB.toFixed(2)}) rotate(${unrot})" style="cursor:pointer;">
          <rect x="${(-pw / 2).toFixed(2)}" y="${(-ph / 2).toFixed(2)}" width="${pw.toFixed(2)}" height="${ph.toFixed(2)}" rx="${(1.2 * invScale).toFixed(2)}" fill="rgba(255, 255, 255, 0.96)" stroke="#64748b" stroke-width="${(0.42 * invScale).toFixed(2)}"/>
          <text x="0" y="${(0.95 * invScale).toFixed(2)}" text-anchor="middle" font-size="${(2.5 * invScale).toFixed(2)}" font-weight="700" fill="#1e293b">${escHtmlAd(lbl)}</text>
        </g>`;
      });

      // 6. Non-origin gates (origin gate gets its own clear blue start badge so they never double-stack!)
      (wf.gates || []).forEach((g) => {
        if (wf.origin.gate_id && g.gate_id === wf.origin.gate_id) return;
        const gx = px(g.x);
        const gy = py(g.y);
        const gw = Math.max(11, String(g.name || "").length * 2.3 + 3.4) * invScale;
        const gh = 3.8 * invScale;
        gBody += `<g data-wf-gate="${escHtmlAd(g.gate_id)}" style="cursor:pointer;" transform="translate(${gx.toFixed(2)} ${gy.toFixed(2)}) rotate(${unrot})">
          <rect x="${(-gw / 2).toFixed(2)}" y="${(-gh / 2).toFixed(2)}" width="${gw.toFixed(2)}" height="${gh.toFixed(2)}" rx="${(gh / 2).toFixed(2)}" fill="#334155" stroke="#fff" stroke-width="${(0.4 * invScale).toFixed(2)}"/>
          <text x="0" y="${(0.95 * invScale).toFixed(2)}" text-anchor="middle" font-size="${(2.4 * invScale).toFixed(2)}" font-weight="700" fill="#f8fafc">${escHtmlAd(g.name)}</text>
        </g>`;
      });

      // 7. Key Turn Callout Dot (`↰` / `↱`)
      if (Array.isArray(wf.turn_points) && wf.turn_points.length > 0) {
        const tp0 = wf.turn_points[0];
        const tpx = px(tp0.x);
        const tpy = py(tp0.y);
        gBody += `<g transform="translate(${tpx.toFixed(2)} ${tpy.toFixed(2)}) rotate(${unrot})" pointer-events="none">
          <circle cx="0" cy="0" r="${(2.3 * invScale).toFixed(2)}" fill="#f59e0b" stroke="#ffffff" stroke-width="${(0.55 * invScale).toFixed(2)}"/>
          <text x="0" y="${(0.95 * invScale).toFixed(2)}" text-anchor="middle" font-size="${(2.5 * invScale).toFixed(2)}" font-weight="900" fill="#ffffff">${escHtmlAd(tp0.icon)}</text>
        </g>`;
      }

      // 8. Origin Blue Puck + Non-Occluded Callout (`▲ 起点：南门`)
      if (wf.gps_location && wf.gps_location.accuracy_pct_r) {
        const haloR = Math.max(4, px(wf.gps_location.accuracy_pct_r));
        gBody += `<circle cx="${ox.toFixed(2)}" cy="${oy.toFixed(2)}" r="${haloR.toFixed(2)}" fill="rgba(0, 113, 227, 0.14)" stroke="rgba(0, 113, 227, 0.35)" stroke-width="0.4"/>`;
      }
      const origTxt = `▲ 起点：${wf.origin.label || "当前位置"}`;
      const ow = (origTxt.length * 2.15 + 3.8) * invScale;
      const oh = 4.0 * invScale;
      gBody += `<g transform="translate(${ox.toFixed(2)} ${oy.toFixed(2)}) rotate(${unrot})" pointer-events="none">
        <circle cx="0" cy="0" r="${(3.4 * invScale).toFixed(2)}" fill="rgba(0, 113, 227, 0.22)"/>
        <circle cx="0" cy="0" r="${(2.1 * invScale).toFixed(2)}" fill="#0071e3" stroke="#ffffff" stroke-width="${(0.7 * invScale).toFixed(2)}"/>
        <rect x="${(-ow / 2).toFixed(2)}" y="${(2.8 * invScale).toFixed(2)}" width="${ow.toFixed(2)}" height="${oh.toFixed(2)}" rx="${(oh / 2).toFixed(2)}" fill="#0071e3" stroke="#ffffff" stroke-width="${(0.45 * invScale).toFixed(2)}"/>
        <text x="0" y="${(5.65 * invScale).toFixed(2)}" text-anchor="middle" font-size="${(2.45 * invScale).toFixed(2)}" font-weight="800" fill="#ffffff">${escHtmlAd(origTxt)}</text>
      </g>`;

      // 9. Unified Collision-Free Target Unit-Door Callout (`🎯 6栋1单元门`)
      const targetShort = `🎯 ${String(wf.target.unit_id || "").replace("-", "栋")}单元门`;
      const tw = (targetShort.length * 2.25 + 4.2) * invScale;
      const th = 4.3 * invScale;
      gBody += `<g transform="translate(${tx.toFixed(2)} ${ty.toFixed(2)}) rotate(${unrot})" pointer-events="none">
        <circle cx="0" cy="0" r="${(3.8 * invScale).toFixed(2)}" fill="rgba(4, 120, 87, 0.24)"/>
        <circle cx="0" cy="0" r="${(2.25 * invScale).toFixed(2)}" fill="#047857" stroke="#ffffff" stroke-width="${(0.75 * invScale).toFixed(2)}"/>
        <rect x="${(-tw / 2).toFixed(2)}" y="${(-3.0 * invScale - th).toFixed(2)}" width="${tw.toFixed(2)}" height="${th.toFixed(2)}" rx="${(th / 2).toFixed(2)}" fill="#047857" stroke="#ffffff" stroke-width="${(0.55 * invScale).toFixed(2)}"/>
        <text x="0" y="${(-3.0 * invScale - th + 2.95 * invScale).toFixed(2)}" text-anchor="middle" font-size="${(2.65 * invScale).toFixed(2)}" font-weight="900" fill="#ffffff">${escHtmlAd(targetShort)}</text>
      </g>`;

      svg.innerHTML = `<g id="vgWfRotGroup" transform="rotate(${rot.toFixed(1)} ${cx} ${cy})">${gBody}</g>`;

      const pillsBox = el("vgWfGatePills");
      if (pillsBox) {
        const sortedGates = [...(wf.gates || [])].sort(
          (a, b) => Number(a.walk_meters ?? 9999) - Number(b.walk_meters ?? 9999)
        );
        const pillHtmlParts = [];
        if (wf.parking_origin) {
          const pkActive = wf.origin && wf.origin.kind === "parking";
          const pkM = wf.parking_origin.walk_meters ? ` · ${wf.parking_origin.walk_meters}m` : "";
          pillHtmlParts.push(
            `<button type="button" class="vg-wf-gate-btn ${
              pkActive ? "is-active" : ""
            }" data-wf-parking="1" title="停好车后从车位步行前往单元门">🅿️ 从停车点走${escHtmlAd(pkM)}</button>`
          );
        }
        sortedGates.forEach((g) => {
          const isAct = wf.origin && wf.origin.kind !== "parking" && wf.origin.gate_id === g.gate_id;
          const mTag = g.walk_meters ? ` · ${g.walk_meters}m` : "";
          pillHtmlParts.push(
            `<button type="button" class="vg-wf-gate-btn ${
              isAct ? "is-active" : ""
            }" data-wf-gate-btn="${escHtmlAd(g.gate_id)}">📍 我在${escHtmlAd(g.name)}${escHtmlAd(mTag)}</button>`
          );
        });
        pillsBox.innerHTML = pillHtmlParts.join("");
      }
    };

    el("vgWfOrientBtn")?.addEventListener("click", () => {
      wfHeadingUp = !wfHeadingUp;
      const btn = el("vgWfOrientBtn");
      if (btn) btn.textContent = wfHeadingUp ? "⬆️ 朝向跟随" : "🧭 正北全览";
      if (lastWfData) renderWayfindingCard(lastWfData);
    });

    el("vgWfExpandBtn")?.addEventListener("click", () => {
      wfExpanded = !wfExpanded;
      el("vgWfStageBox")?.classList.toggle("is-expanded", wfExpanded);
      const btn = el("vgWfExpandBtn");
      if (btn) btn.textContent = wfExpanded ? "🗕 收起" : "⛶ 放大";
      if (lastWfData) renderWayfindingCard(lastWfData);
    });

    const fetchWayfindingUpdate = async (paramsObj = {}) => {
      const u = applyWsParam(new URL("/api/visitor/wayfinding", window.location.origin));
      if (activeInviteToken) u.searchParams.set("invite_token", activeInviteToken);
      else if (activeTenantToken) u.searchParams.set("tenant_token", activeTenantToken);
      else u.searchParams.set("unit_id", state.unitId || "5-1");
      Object.entries(paramsObj).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== "") u.searchParams.set(k, String(v));
      });
      const r = await fetch(u.toString(), { headers: authHeaders() });
      const d = await r.json();
      if (!d.ok) {
        showToast(d.message || d.error || "请轻触下方大门或身边楼栋校准起点");
        if (d.message) speakText(d.message);
        return;
      }
      renderWayfindingCard(d);
      speakText(d.summary_instruction || d.headline_turn);
    };

    el("vgWfSpeakRouteBtn")?.addEventListener("click", () => {
      if (lastWfData) {
        speakText(lastWfData.summary_instruction || lastWfData.headline_turn);
      }
    });

    el("vgWfLocateMeBtn")?.addEventListener("click", () => {
      if (!navigator.geolocation) {
        showToast("当前浏览器不支持GPS定位，请轻触图上身边楼栋或下方大门校准");
        return;
      }
      const btn = el("vgWfLocateMeBtn");
      if (btn) btn.textContent = "⏳ 定位中";
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          if (btn) btn.textContent = "⌖ 我在哪";
          await fetchWayfindingUpdate({
            user_lat: pos.coords.latitude.toFixed(6),
            user_lon: pos.coords.longitude.toFixed(6),
            accuracy_m: Math.round(pos.coords.accuracy || 15),
          });
        },
        () => {
          if (btn) btn.textContent = "⌖ 我在哪";
          showToast("未获取到手机定位权限，可直接点选图上身边楼号或下方入口校准");
        },
        { enableHighAccuracy: true, timeout: 6500 }
      );
    });

    el("vgWfGatePills")?.addEventListener("click", (ev) => {
      const pkBtn = ev.target.closest("[data-wf-parking]");
      if (pkBtn) {
        fetchWayfindingUpdate({ origin_parking: "1" });
        return;
      }
      const b = ev.target.closest("[data-wf-gate-btn]");
      if (b) fetchWayfindingUpdate({ origin_gate: b.getAttribute("data-wf-gate-btn") });
    });

    el("vgWfSvg")?.addEventListener("click", (ev) => {
      const gNode = ev.target.closest("[data-wf-gate]");
      if (gNode) {
        fetchWayfindingUpdate({ origin_gate: gNode.getAttribute("data-wf-gate") });
        return;
      }
      const uNode = ev.target.closest("[data-wf-unit]");
      if (uNode) {
        fetchWayfindingUpdate({ origin_unit: uNode.getAttribute("data-wf-unit") });
        return;
      }
      const svg = el("vgWfSvg");
      const grp = el("vgWfRotGroup");
      if (!svg || !grp || !lastWfData) return;
      const pt = svg.createSVGPoint();
      pt.x = ev.clientX;
      pt.y = ev.clientY;
      const ctm = grp.getScreenCTM();
      if (!ctm) return;
      const localP = pt.matrixTransform(ctm.inverse());
      const pctX = (localP.x / Number(lastWfData.world_w || 145)) * 100;
      const pctY = (localP.y / Number(lastWfData.world_h || 100)) * 100;
      fetchWayfindingUpdate({ origin_x: pctX.toFixed(1), origin_y: pctY.toFixed(1) });
    });

    el("vgGuestToggleWayfindingBtn")?.addEventListener("click", () => {
      const card = el("vgWayfindingCard");
      if (!card) return;
      if (!card.classList.contains("hidden")) {
        card.classList.add("hidden");
      } else if (lastWfData) {
        renderWayfindingCard(lastWfData);
        speakText(lastWfData.summary_instruction || lastWfData.headline_turn);
      } else {
        fetchWayfindingUpdate({});
      }
    });

    // Strict Guest / Courier Surface Isolation when opened via shared `?visit=<token>` link!
    const enforceSharedGuestIsolation = (isCourier) => {
      el("vgVisitorRoleTabs")?.classList.add("hidden");
      el("vgVisitorHostPanel")?.classList.add("hidden");
      el("vgVisitorGuardPanel")?.classList.add("hidden");
      el("vgSharePortalBtn")?.classList.add("hidden");
      el("vgAddHomeAppBtn")?.classList.add("hidden");
      el("vgOpenMobileMapLink")?.classList.add("hidden");

      const topTabs = el("vgPageTabs");
      if (isCourier) {
        state.actorRole = "courier";
        topTabs?.classList.add("hidden");
        el("vgFreeBadge")?.classList.add("hidden");
        el("vgFloatTodayBtn")?.classList.add("hidden");
      } else {
        state.actorRole = "visitor";
        if (topTabs) {
          topTabs.classList.remove("hidden");
          topTabs.classList.add("is-two-tabs");
          const aiTab = topTabs.querySelector('[data-page="ai"]');
          const liveTab = topTabs.querySelector('[data-page="live"]');
          const visTab = topTabs.querySelector('[data-page="visitor"]');
          aiTab?.classList.add("hidden");
          const liveSpan = liveTab?.querySelector("span:last-child");
          const visSpan = visTab?.querySelector("span:last-child");
          if (liveSpan) liveSpan.textContent = "开车寻位";
          if (visSpan) visSpan.textContent = "通行证";
        }
        if (activeGuestPass) {
          state.lockedSingleUnit = {
            unit_id: activeGuestPass.unit_id,
            label: `🏠 受访：${activeGuestPass.unit_name}`,
          };
          if (el("vgUnitSelect")) {
            el("vgUnitSelect").innerHTML = `<option value="${escHtmlAd(activeGuestPass.unit_id)}">🏠 受访：${escHtmlAd(activeGuestPass.unit_name)}</option>`;
            el("vgUnitSelect").disabled = true;
          }
        }
      }
    };

    el("vgPreviewGuestCardBtn")?.addEventListener("click", () => {
      if (!activeCreatedPass) return;
      el("vgPreviewExitBar")?.classList.remove("hidden");
      switchVisitorSubRole("guest");
      loadGuestInvite(activeCreatedPass.invite_token, false);
    });
    el("vgExitGuestPreviewBtn")?.addEventListener("click", () => {
      el("vgPreviewExitBar")?.classList.add("hidden");
      activeInviteToken = state.visitToken || "";
      switchVisitorSubRole("host");
    });
    const loadGuestInvite = async (rawTok, isDedicatedShareLink = false) => {
      let cleanTok = String(rawTok || "").trim();
      const mUrl = cleanTok.match(/[?&]visit=([A-Za-z0-9_-]+)/);
      if (mUrl) cleanTok = mUrl[1];
      if (!cleanTok) return;
      activeInviteToken = cleanTok;
      const LS_INV_LKG = `cp_vg_invite_lkg_${cleanTok}`;
      if (isDedicatedShareLink) {
        state.visitToken = cleanTok;
        el("vgPreviewExitBar")?.classList.add("hidden");
      }
      const u = applyWsParam(new URL("/api/visitor/invite", window.location.origin));
      u.searchParams.set("invite_token", cleanTok);
      let d = null;
      let resOk = false;
      try {
        const res = await fetchWithTimeout(u.toString(), {}, 4800);
        d = await res.json();
        resOk = Boolean(res.ok && d.ok);
        if (resOk) {
          try {
            localStorage.setItem(LS_INV_LKG, JSON.stringify({ ts: Date.now(), payload: d }));
          } catch (_) {}
        }
      } catch (_netErr) {
        // 0-bar gate / underground basement offline fallback — NEVER revive an expired pass!
        try {
          const cachedInv = JSON.parse(localStorage.getItem(LS_INV_LKG) || "null");
          const cachedPass = cachedInv && cachedInv.payload && cachedInv.payload.pass;
          if (cachedPass && Number(cachedPass.valid_until || 0) > Date.now() / 1000) {
            d = cachedInv.payload;
            resOk = true;
            showToast("弱网环境 · 已加载本机缓存通行码与寻楼图");
          }
        } catch (_) {}
      }
      if (!resOk || !d || !d.ok) {
        try {
          localStorage.removeItem(LS_INV_LKG);
        } catch (_) {}
        if (isDedicatedShareLink) {
          try {
            sessionStorage.removeItem(SS_LOCKED_VISIT);
          } catch (_) {}
          state.visitToken = "";
        }
        if (el("vgGuestEmptyBox")) {
          el("vgGuestEmptyBox").classList.remove("hidden");
          el("vgGuestPassCard")?.classList.add("hidden");
        }
        showToast((d && d.error) || "来访通行码已到期或已核销失效");
        return;
      }
      if (isDedicatedShareLink) {
        try {
          sessionStorage.setItem(
            SS_LOCKED_VISIT,
            JSON.stringify({ token: cleanTok, pedestrian_only: Boolean(d.pass?.pedestrian_only), ts: Date.now() })
          );
        } catch (_) {}
      }
      if (d.arrival_city) state.arrivalCity = String(d.arrival_city).trim();
      if (d.arrival_place) state.arrivalPlace = d.arrival_place;
      if (isValidGeoCoord(d.arrival_lat, d.arrival_lon)) {
        state.arrivalCoords = { lat: d.arrival_lat, lon: d.arrival_lon, source: "invite" };
      }
      const p = d.pass;
      activeGuestPass = p;
      state.unitId = p.unit_id;
      state.visitorWelcomeSpeech = d.visitor_welcome_text || "";
      el("vgGuestEmptyBox")?.classList.add("hidden");
      el("vgGuestPassCard")?.classList.remove("hidden");

      const isCourier = Boolean(p.pedestrian_only);
      const isUsedOnce = p.status === "USED" || p.pass_code === "已核销";
      // Switch topbar & favicon SVG brand mark to match exact Visitor vs Courier role!
      setBrandSceneLogo(isCourier ? "express-arrow-pin" : "vip-shield-pass");
      if (isDedicatedShareLink) {
        enforceSharedGuestIsolation(isCourier);
      }
      if (el("vgGuestCrest")) {
        el("vgGuestCrest").textContent = isCourier
          ? "EXPRESS WAYFINDING · 骑手单次寻楼卡"
          : "VIP VISITOR PASS · 贵宾通行证";
      }
      const uGuestShort = stripNestedUnitParens(p.unit_name);
      const durGuestClean = String(p.duration_label || "")
        .replace(/[（(]至\s*([^）)]+)[）)]/g, "至$1")
        .trim();
      el("vgGuestUnitTitle").textContent = isCourier
        ? `送达目标：${uGuestShort}`
        : `受访：${uGuestShort} · ${durGuestClean}`;
      el("vgGuestPassCode").textContent = p.pass_code;
      el("vgGuestStatusPill").textContent = isUsedOnce
        ? "🛵 已核销（转发无效）"
        : isCourier
        ? `🛵 单次有效 · ${p.duration_label}`
        : p.plate_number
        ? `✅ 已绑 ${p.plate_number} · 多次有效`
        : "有效期内可多次进出";
      el("vgGuestShowQrBtn")?.classList.toggle("hidden", isUsedOnce);
      el("vgGuestVehicleFields")?.classList.toggle("hidden", isCourier);
      el("vgGuestGoIndoorMapBtn")?.classList.toggle("hidden", isCourier);
      el("vgGuestToggleWayfindingBtn")?.classList.toggle("hidden", isCourier);
      if (p.plate_number && el("vgGuestPlateInput")) el("vgGuestPlateInput").value = p.plate_number;
      if (d.wayfinding && Array.isArray(d.wayfinding.gates) && d.wayfinding.gates.length) {
        state.wayfindingGates = d.wayfinding.gates;
      }

      if (isCourier) {
        el("vgGuestParkingHint").textContent = isUsedOnce
          ? "单次入园口令已核销（转发他人无效），请按下方步行路线送达单元门："
          : "向门岗出示上方 4 位码单次入园（核销即焚防转发），下方为单元门路线：";
        if (d.wayfinding) renderWayfindingCard(d.wayfinding);
      } else {
        const pk = d.parking_recommendation;
        if (pk && pk.primary) {
          el("vgGuestParkingHint").textContent = `当前院内余 ${pk.total_effective_free} 位 · 推荐停「${pk.primary.zone_name}」`;
        }
        lastWfData = d.wayfinding || null;
        if (lastWfData) {
          renderWayfindingCard(lastWfData);
          el("vgWayfindingCard")?.classList.add("hidden");
        }
      }
    };

    el("vgLoadInviteTokBtn")?.addEventListener("click", () => {
      loadGuestInvite(el("vgManualInviteTokInput")?.value || "");
    });

    el("vgGuestBindBtn")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      const plate = el("vgGuestPlateInput")?.value?.trim() || "";
      const phone = el("vgGuestPhoneInput")?.value?.trim() || "";
      if (!plate) {
        showToast("请填写车牌号码（如 鄂A88990）");
        return;
      }
      btn.disabled = true;
      try {
        const u = applyWsParam(new URL("/api/visitor/bind-plate", window.location.origin));
        const res = await fetch(u.toString(), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ invite_token: activeInviteToken, plate_number: plate, visitor_phone: phone }),
        });
        const d = await res.json();
        if (!res.ok || !d.ok) {
          showToast(d.error || "车牌绑定失败");
          return;
        }
        el("vgGuestStatusPill").textContent = `✅ 已绑 ${d.pass.plate_number}`;
        showToast("✅ 车牌绑定成功！到门岗支持拍车牌秒放行");
      } finally {
        btn.disabled = false;
      }
    });

    el("vgGuestGoIndoorMapBtn")?.addEventListener("click", async () => {
      switchPage("live");
      await refreshBrief(false);
      const politeMsg =
        state.visitorWelcomeSpeech ||
        `尊敬的${getSelectedUnitDisplayLabel()}访客您好，${state.latestSingleText || "欢迎光临"}`;
      speakText(politeMsg);
    });

    // Guard / Patrol Unlock & Gate Verification Triad (Code / Voice / Camera Snap / Album / Live Camera)
    el("vgSavePatrolTokenBtn")?.addEventListener("click", async () => {
      patrolToken = el("vgPatrolTokenInput")?.value?.trim() || "";
      if (!patrolToken) return;
      localStorage.setItem(LS_PATROL_TOK, patrolToken);
      const ok = await loadGuardKanbanOverview();
      if (ok) {
        showToast("✅ 门岗巡检工作台与三色看板已解锁");
      } else {
        patrolToken = "";
        showToast("❌ 巡逻/管理口令不正确");
      }
    });

    const renderGuardGateCard = (d) => {
      const box = el("vgGuardVerifyResult");
      if (!box) return;
      box.classList.remove("hidden");
      if (d.auth_required) {
        el("vgGuardAuthBox")?.classList.remove("hidden");
        box.innerHTML = `<span style="color:#dc2626;font-weight:700;">🔐 请先在上方输入物业门岗口令解锁</span>`;
        return;
      }
      if (!d.ok) {
        box.innerHTML = `<span style="color:#dc2626;font-weight:700;">❌ ${escHtmlAd(d.error || "核验未通过")}</span>`;
        return;
      }
      if (!d.matched || !d.pass) {
        box.innerHTML = `<span style="color:var(--amber);font-weight:700;">⚠️ ${escHtmlAd(d.message || "未找到匹配的有效来访预约单")}</span>`;
        return;
      }
      const p = d.pass;
      const guide = d.parking_guide?.primary
        ? `院内推荐停：${d.parking_guide.primary.zone_name}（余${d.parking_guide.primary.effective_free}位）`
        : "";
      if (d.admitted) {
        box.innerHTML = `<div style="color:var(--green);font-weight:800;font-size:14.5px;">✅ 已核验放行 · ${escHtmlAd(p.pass_kind_label)}</div>
          <div style="font-size:13px;">受访：<strong>${escHtmlAd(p.unit_name)}</strong> ${p.plate_number ? "· 车牌 <strong>" + escHtmlAd(p.plate_number) + "</strong>" : ""}</div>
          ${guide ? `<div style="font-size:12px;color:var(--muted);">${escHtmlAd(guide)}</div>` : ""}`;
        speakText(`核验通过，前往${p.unit_name}，请放行`);
        return;
      }
      pendingSnapBindCode = p.pass_code;
      box.innerHTML = `<div style="font-weight:800;font-size:14px;">🎫 ${escHtmlAd(p.pass_kind_label)} · 码 ${escHtmlAd(p.pass_code)}</div>
        <div style="font-size:13px;">受访：<strong>${escHtmlAd(p.unit_name)}</strong> · ${p.plate_number ? "已绑 <strong>" + escHtmlAd(p.plate_number) + "</strong>" : "⚠️ 访客尚未绑车牌"}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:4px;">
          ${!p.plate_number ? `<button type="button" class="vg-btn vg-btn-primary vg-btn-sm" id="vgSnapBindAndAdmitBtn" style="flex:1;">📷 顺手拍车牌补绑放行</button>` : ""}
          ${!d.needs_plate_binding ? `<button type="button" class="vg-btn vg-btn-primary vg-btn-sm" id="vgConfirmAdmitBtn" style="flex:1;background:#059669;">✅ 确认核验放行</button>` : ""}
        </div>`;
      el("vgConfirmAdmitBtn")?.addEventListener("click", async (e2) => {
        e2.currentTarget.disabled = true;
        const u = applyWsParam(new URL("/api/patrol/verify-visitor", window.location.origin));
        const r = await fetch(u.toString(), {
          method: "POST",
          headers: patrolHeaders(),
          body: JSON.stringify({ query: p.pass_code, confirm_admit: true }),
        });
        renderGuardGateCard(await r.json());
      });
      el("vgSnapBindAndAdmitBtn")?.addEventListener("click", () => {
        el("vgGuardBindSnapInput")?.click();
      });
    };

    const runGuardVerify = async (queryStr, confirmAdmit = false) => {
      const cleaned = cleanSpokenVerifyInput(queryStr);
      if (!cleaned) return;
      if (el("vgGuardVerifyInput")) el("vgGuardVerifyInput").value = cleaned;
      const u = applyWsParam(new URL("/api/patrol/verify-visitor", window.location.origin));
      const r = await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({ query: cleaned, confirm_admit: confirmAdmit }),
      });
      renderGuardGateCard(await r.json());
    };

    // 4-Wheel Mechanical Combination-Lock Scroll Drum for Guard Verification (`vgGuardCodeWheels`) + WebAudio Gear Click
    const VG_DRUM_SLOTS = ["·", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"];
    const vgWheelCols = Array.from(document.querySelectorAll("#vgGuardCodeWheels .vg-drum-col"));
    const vgWheelVals = ["·", "·", "·", "·"];
    let vgDrumTimer = null;
    let vgLastDrumCode = "";
    let vgProgrammaticSpin = false;
    let vgGearCtx = null;

    const playVgGearClick = (isLockIn = false) => {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      try {
        if (!vgGearCtx) vgGearCtx = new AC();
        if (vgGearCtx.state === "suspended") vgGearCtx.resume().catch(() => {});
        const now = vgGearCtx.currentTime;
        const osc = vgGearCtx.createOscillator();
        const g = vgGearCtx.createGain();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(isLockIn ? 2050 : 1680, now);
        osc.frequency.exponentialRampToValueAtTime(isLockIn ? 740 : 410, now + 0.013);
        g.gain.setValueAtTime(0.14, now);
        g.gain.exponentialRampToValueAtTime(0.001, now + 0.015);
        osc.connect(g);
        g.connect(vgGearCtx.destination);
        osc.start(now);
        osc.stop(now + 0.016);
      } catch (_) {}
    };

    const syncVgGuardDrums = (code4) => {
      if (!/^\d{4}$/.test(code4) || !vgWheelCols.length) return;
      vgProgrammaticSpin = true;
      vgLastDrumCode = code4;
      vgWheelCols.forEach((col, wIdx) => {
        const d = code4.charAt(wIdx);
        const sIdx = VG_DRUM_SLOTS.indexOf(d);
        if (sIdx >= 0) {
          vgWheelVals[wIdx] = d;
          col.scrollTo({ top: sIdx * 28, behavior: "smooth" });
          col.querySelectorAll(".vg-drum-item").forEach((it, ii) => it.classList.toggle("is-selected", ii === sIdx));
        }
      });
      setTimeout(() => {
        vgProgrammaticSpin = false;
      }, 400);
    };

    vgWheelCols.forEach((col, wIdx) => {
      col.innerHTML = VG_DRUM_SLOTS.map(
        (ch, idx) => `<div class="vg-drum-item${idx === 0 ? " is-selected" : ""}" data-sidx="${idx}">${ch}</div>`
      ).join("");
      col.addEventListener("click", (ev) => {
        const it = ev.target.closest("[data-sidx]");
        if (!it) return;
        col.scrollTo({ top: Number(it.getAttribute("data-sidx")) * 28, behavior: "smooth" });
      });
      col.addEventListener(
        "scroll",
        () => {
          const idx = Math.max(0, Math.min(VG_DRUM_SLOTS.length - 1, Math.round(col.scrollTop / 28)));
          const nv = VG_DRUM_SLOTS[idx];
          if (vgWheelVals[wIdx] !== nv) {
            vgWheelVals[wIdx] = nv;
            playVgGearClick(false);
            if (navigator.vibrate) {
              try {
                navigator.vibrate(6);
              } catch (_) {}
            }
            col.querySelectorAll(".vg-drum-item").forEach((it, ii) => it.classList.toggle("is-selected", ii === idx));
          }
          if (vgProgrammaticSpin) return;
          if (vgDrumTimer) clearTimeout(vgDrumTimer);
          if (vgWheelVals.every((v) => v !== "·")) {
            const c4 = vgWheelVals.join("");
            if (el("vgGuardVerifyInput")) el("vgGuardVerifyInput").value = c4;
            vgDrumTimer = setTimeout(() => {
              if (c4 !== vgLastDrumCode) {
                vgLastDrumCode = c4;
                playVgGearClick(true);
                runGuardVerify(c4, false);
              }
            }, 340);
          }
        },
        { passive: true }
      );
    });

    el("vgGuardDrumResetBtn")?.addEventListener("click", () => {
      vgProgrammaticSpin = true;
      vgLastDrumCode = "";
      if (el("vgGuardVerifyInput")) el("vgGuardVerifyInput").value = "";
      el("vgGuardVerifyResult")?.classList.add("hidden");
      vgWheelCols.forEach((col, wIdx) => {
        vgWheelVals[wIdx] = "·";
        col.scrollTo({ top: 0, behavior: "smooth" });
        col.querySelectorAll(".vg-drum-item").forEach((it, ii) => it.classList.toggle("is-selected", ii === 0));
      });
      setTimeout(() => {
        vgProgrammaticSpin = false;
      }, 380);
    });

    el("vgGuardVerifyBtn")?.addEventListener("click", () => {
      runGuardVerify(el("vgGuardVerifyInput")?.value?.trim() || "", false);
    });
    el("vgGuardVerifyInput")?.addEventListener("input", (ev) => {
      const v = ev.target.value.trim();
      if (/^\d{4}$/.test(v)) syncVgGuardDrums(v);
    });
    el("vgGuardVerifyInput")?.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        runGuardVerify(el("vgGuardVerifyInput")?.value?.trim() || "", false);
      }
    });

    bindSiriVoicePill(
      el("vgGuardVoiceBtn"),
      "语音",
      async (spoken) => {
        await runGuardVerify(spoken, false);
        const m4 = String(spoken || "").match(/(\d{4})/);
        if (m4) syncVgGuardDrums(m4[1]);
      },
      "vgGuardVerifyInput"
    );

    const submitGateBase64Ocr = async (b64) => {
      showToast("⏳ 正在内存识别车牌并核验…");
      const u = applyWsParam(new URL("/api/patrol/verify-visitor", window.location.origin));
      const r = await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({ image_base64: b64, confirm_admit: true, method: "plate_ocr" }),
      });
      renderGuardGateCard(await r.json());
    };

    const verifyPlateFromFile = async (ev) => {
      const f = ev.target.files?.[0];
      ev.target.value = "";
      if (!f) return;
      const b64 = await compressPhotoForPlateOcr(f);
      await submitGateBase64Ocr(b64);
    };
    let pendingPhotoChoiceCfg = null;
    const closeVgPhotoChoice = () => {
      el("vgPhotoChoiceModal")?.classList.add("hidden");
    };
    el("vgChoiceCancelBtn")?.addEventListener("click", closeVgPhotoChoice);
    el("vgPhotoChoiceBackdrop")?.addEventListener("click", closeVgPhotoChoice);
    el("vgChoiceTakePhotoBtn")?.addEventListener("click", () => {
      const cfg = pendingPhotoChoiceCfg;
      closeVgPhotoChoice();
      if (cfg) openLiveCameraShutter(cfg);
    });
    el("vgChoicePickAlbumBtn")?.addEventListener("click", () => {
      const cfg = pendingPhotoChoiceCfg;
      closeVgPhotoChoice();
      cfg?.albumFileInput?.click();
    });
    const openVgPhotoChoice = (cfg) => {
      pendingPhotoChoiceCfg = cfg;
      el("vgPhotoChoiceModal")?.classList.remove("hidden");
    };

    el("vgGuardSnapPlateBtn")?.addEventListener("click", () => {
      openVgPhotoChoice({
        onCaptureBase64: submitGateBase64Ocr,
        fallbackFileInput: el("vgGuardCamFileInput"),
        albumFileInput: el("vgGuardAlbumFileInput"),
      });
    });
    el("vgGuardPickAlbumBtn")?.addEventListener("click", () => el("vgGuardAlbumFileInput")?.click());
    el("vgGuardCamFileInput")?.addEventListener("change", verifyPlateFromFile);
    el("vgGuardAlbumFileInput")?.addEventListener("change", verifyPlateFromFile);

    el("vgGuardLiveCamVerifyBtn")?.addEventListener("click", async () => {
      const cid = el("vgGuardLiveCamSelect")?.value || "";
      if (!cid) {
        showToast("暂无已接相机，请使用拍照或选照片核验");
        return;
      }
      showToast("⏳ 正在调取已接摄像头最新帧核验…");
      const u = applyWsParam(new URL("/api/patrol/verify-visitor", window.location.origin));
      const r = await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({ camera_id: cid, confirm_admit: true, method: "plate_ocr" }),
      });
      renderGuardGateCard(await r.json());
    });

    el("vgGuardBindSnapInput")?.addEventListener("change", async (ev) => {
      const f = ev.target.files?.[0];
      ev.target.value = "";
      if (!f || !pendingSnapBindCode) return;
      showToast("⏳ 正在拍车牌补绑并放行…");
      const b64 = await compressPhotoForPlateOcr(f);
      const u = applyWsParam(new URL("/api/patrol/verify-visitor", window.location.origin));
      const r = await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({ query: pendingSnapBindCode, image_base64: b64, confirm_admit: true, method: "snap_bind" }),
      });
      renderGuardGateCard(await r.json());
    });

    // Yard Violation Snap / Album & Move-Car Lookup + Spot Count Audit
    const submitViolationBase64 = async (b64) => {
      const fb = el("vgInspectFeedback");
      if (fb) fb.textContent = "⏳ 正在内存识别车牌并上报物业…";
      const u = applyWsParam(new URL("/api/patrol/report-violation", window.location.origin));
      const r = await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({
          violation_type: el("vgInspectViolationType")?.value || "no_parking_violation",
          zone_id: el("vgInspectZoneSelect")?.value || "",
          image_base64: b64,
        }),
      });
      const d = await r.json();
      if (d.plate_number) el("vgInspectPlateInput").value = d.plate_number;
      const callPart = d.visitor_contact?.visitor_phone
        ? ` · <a href="tel:${escHtmlAd(d.visitor_contact.visitor_phone)}" style="color:var(--accent);font-weight:700;">📞 呼叫挪车(${escHtmlAd(d.visitor_contact.unit_name)})</a>`
        : "";
      if (fb) fb.innerHTML = r.ok ? `✅ 已上报物业${d.plate_number ? "（" + escHtmlAd(d.plate_number) + "）" : ""}${callPart}` : `❌ ${escHtmlAd(d.error || "上报失败")}`;
      loadGuardKanbanOverview();
    };
    const handleViolationImageInput = async (ev) => {
      const f = ev.target.files?.[0];
      ev.target.value = "";
      if (!f) return;
      const b64 = await compressPhotoForPlateOcr(f);
      await submitViolationBase64(b64);
    };
    el("vgInspectSnapBtn")?.addEventListener("click", () => {
      openVgPhotoChoice({
        onCaptureBase64: submitViolationBase64,
        fallbackFileInput: el("vgInspectSnapFileInput"),
        albumFileInput: el("vgInspectAlbumFileInput"),
      });
    });
    el("vgInspectAlbumBtn")?.addEventListener("click", () => el("vgInspectAlbumFileInput")?.click());
    el("vgInspectSnapFileInput")?.addEventListener("change", handleViolationImageInput);
    el("vgInspectAlbumFileInput")?.addEventListener("change", handleViolationImageInput);

    el("vgLookupMoveCarBtn")?.addEventListener("click", async () => {
      const q = el("vgInspectPlateInput")?.value?.trim() || "";
      const fb = el("vgInspectFeedback");
      if (!q) {
        showToast("请输入车牌或后 4 位查询");
        return;
      }
      const u = applyWsParam(new URL("/api/patrol/lookup-plate", window.location.origin));
      const r = await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({ query: q }),
      });
      const d = await r.json();
      if (!r.ok) {
        if (fb) fb.textContent = `❌ ${d.error || "需要门岗口令"}`;
        return;
      }
      if (!d.found || !d.matches?.length) {
        if (fb) fb.textContent = "⚠️ 未在当前来访登记中找到该车牌";
        return;
      }
      const m = d.matches[0];
      if (fb) {
        fb.innerHTML = `✅ 访客车 <strong>${escHtmlAd(m.plate_number)}</strong> · 受访 ${escHtmlAd(m.unit_name)} ${
          m.visitor_phone ? `· <a href="tel:${escHtmlAd(m.visitor_phone)}" style="color:var(--accent);font-weight:700;">📞 拨号通知挪车 (${escHtmlAd(m.visitor_phone)})</a>` : "（未留手机号，可联系受访单元）"
        }`;
      }
    });

    el("vgSubmitViolationBtn")?.addEventListener("click", async () => {
      const fb = el("vgInspectFeedback");
      const u = applyWsParam(new URL("/api/patrol/report-violation", window.location.origin));
      const r = await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({
          violation_type: el("vgInspectViolationType")?.value || "no_parking_violation",
          zone_id: el("vgInspectZoneSelect")?.value || "",
          plate_number: el("vgInspectPlateInput")?.value?.trim() || "",
        }),
      });
      const d = await r.json();
      const callPart = d.visitor_contact?.visitor_phone
        ? ` · <a href="tel:${escHtmlAd(d.visitor_contact.visitor_phone)}" style="color:var(--accent);font-weight:700;">📞 呼叫访客挪车</a>`
        : "";
      if (fb) fb.innerHTML = r.ok ? `✅ 已生成违停巡检工单并通知物业${callPart}` : `❌ ${escHtmlAd(d.error || "上报失败")}`;
    });

    el("vgAuditMinusBtn")?.addEventListener("click", () => {
      const inp = el("vgAuditFreeCountInput");
      if (inp) inp.value = String(Math.max(0, (parseInt(inp.value, 10) || 0) - 1));
    });
    el("vgAuditPlusBtn")?.addEventListener("click", () => {
      const inp = el("vgAuditFreeCountInput");
      if (inp) inp.value = String(Math.min(200, (parseInt(inp.value, 10) || 0) + 1));
    });
    el("vgSubmitAuditBtn")?.addEventListener("click", async () => {
      const zid = el("vgAuditZoneSelect")?.value || "";
      const cnt = Math.max(0, parseInt(el("vgAuditFreeCountInput")?.value || "0", 10) || 0);
      const u = applyWsParam(new URL("/api/patrol/spot-audit", window.location.origin));
      const r = await fetch(u.toString(), {
        method: "POST",
        headers: patrolHeaders(),
        body: JSON.stringify({ zone_id: zid, free_count: cnt }),
      });
      const d = await r.json();
      if (r.ok && d.ok) {
        showToast(`✅ 已上报盘点余位：${cnt} 位`);
        state.lastBriefEtag = "";
        refreshBrief(false);
      } else {
        showToast(d.error || "请先解锁门岗口令");
      }
    });

    // Landlord-to-Tenant Scoped Delegation Sheet & `?tenant=<token>` Scoped Runtime
    const closeTenantModal = () => el("vgTenantModal")?.classList.add("hidden");
    el("vgCloseTenantModalBtn")?.addEventListener("click", closeTenantModal);
    el("vgTenantBackdrop")?.addEventListener("click", closeTenantModal);

    const refreshTenantListForUnit = async () => {
      const box = el("vgTenantListWrap");
      if (!box) return;
      const curUid = el("vgHostUnitSelect")?.value || state.unitId || "";
      const u = applyWsParam(new URL("/api/tenant/list", window.location.origin));
      if (curUid) u.searchParams.set("unit_id", curUid);
      const r = await fetch(u.toString(), { headers: authHeaders() });
      if (!r.ok) return;
      const d = await r.json();
      const items = d.delegations || [];
      box.innerHTML = items.length
        ? items
            .map((td) => {
              const shareU = applyWsParam(new URL(window.location.pathname || "/", window.location.origin));
              shareU.searchParams.set("tenant", td.tenant_token);
              return `<div class="ios-group" style="padding:9px 11px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                <div style="font-size:12px;">
                  <strong>🔑 ${escHtmlAd(td.unit_name)}</strong> · 余 ${td.remaining_days} 天
                  ${td.plates?.length ? ` · 车牌 ${escHtmlAd(td.plates.join(","))}` : ""}
                </div>
                <div style="display:flex;gap:6px;">
                  <button type="button" class="vg-btn vg-btn-primary vg-btn-sm" data-copy-tenant="${escHtmlAd(shareU.toString())}" data-tenant-unit="${escHtmlAd(td.unit_name)}">复制链接</button>
                  <button type="button" class="vg-btn vg-btn-soft vg-btn-sm" data-revoke-tid="${escHtmlAd(td.delegation_id)}">收回</button>
                </div>
              </div>`;
            })
            .join("")
        : `<div style="font-size:12px;color:var(--muted);">当前单元暂无生效中的租客授权链接</div>`;
    };

    el("vgOpenTenantSheetBtn")?.addEventListener("click", () => {
      closeHostDrawer();
      el("vgTenantModalTitle").textContent = `授权租客使用（${getSelectedUnitDisplayLabel()}）`;
      el("vgTenantHostBody")?.classList.remove("hidden");
      el("vgTenantSelfBody")?.classList.add("hidden");
      el("vgTenantModal")?.classList.remove("hidden");
      refreshTenantListForUnit();
    });

    const submitTenantCreate = async () => {
      const btn = el("vgCreateTenantLinkBtn");
      if (btn) btn.disabled = true;
      try {
        const curUid = el("vgHostUnitSelect")?.value || state.unitId || "5-1";
        const unitVerifyTok = getHostVerifyTokenForUnit(curUid);
        const u = applyWsParam(new URL("/api/tenant/create", window.location.origin));
        const r = await fetch(u.toString(), {
          method: "POST",
          headers: authHeaders({
            "Content-Type": "application/json",
            ...(unitVerifyTok ? { "X-Host-Verify-Token": unitVerifyTok } : {}),
          }),
          body: JSON.stringify({
            unit_id: curUid,
            valid_days: parseInt(el("vgTenantDaysSelect")?.value || "180", 10),
            max_plates: parseInt(el("vgTenantMaxPlatesSelect")?.value || "1", 10),
            host_verify_token: unitVerifyTok,
          }),
        });
        const d = await r.json();
        if (r.status === 401 && d.owner_verify_required) {
          closeTenantModal();
          openOwnerVerifyModal(curUid, submitTenantCreate);
          return;
        }
        if (!r.ok || !d.ok) {
          showToast(d.error || "生成租客授权失败");
          return;
        }
        const td = d.delegation;
        const shareU = applyWsParam(new URL(window.location.pathname || "/", window.location.origin));
        shareU.searchParams.set("tenant", td.tenant_token);
        await refreshTenantListForUnit();
        speakText(`已为${td.unit_name}生成租客日常寻位与通行授权，有效期${td.remaining_days}天`);
        copyToClipboard(
          `【${td.unit_name} · 租客日常寻位与通行授权】\n打开即可使用本单元实时寻位播报、一键发外卖闪送寻楼卡与短时访客码：${shareU.toString()}`,
          "已生成并复制租客专属链接，可直接微信发给租客"
        );
      } finally {
        if (btn) btn.disabled = false;
      }
    };
    el("vgCreateTenantLinkBtn")?.addEventListener("click", submitTenantCreate);

    el("vgTenantListWrap")?.addEventListener("click", async (ev) => {
      const cpBtn = ev.target.closest("[data-copy-tenant]");
      if (cpBtn) {
        copyToClipboard(cpBtn.getAttribute("data-copy-tenant") || "", "✅ 已复制租客专属授权链接");
        return;
      }
      const rvBtn = ev.target.closest("[data-revoke-tid]");
      if (rvBtn) {
        rvBtn.disabled = true;
        const u = applyWsParam(new URL("/api/tenant/revoke", window.location.origin));
        await fetch(u.toString(), {
          method: "POST",
          headers: authHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({ delegation_id: rvBtn.getAttribute("data-revoke-tid") }),
        }).catch(() => {});
        await refreshTenantListForUnit();
        showToast("✅ 已秒级收回该租客权限（其发出的在途码已同步失效）");
      }
    });

    el("vgOpenTenantSelfBtn")?.addEventListener("click", () => {
      el("vgTenantModalTitle").textContent = "🔑 登记租客本人车牌与挪车电话";
      el("vgTenantHostBody")?.classList.add("hidden");
      el("vgTenantSelfBody")?.classList.remove("hidden");
      el("vgTenantModal")?.classList.remove("hidden");
    });

    el("vgSaveTenantSelfBtn")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      btn.disabled = true;
      try {
        const u = applyWsParam(new URL("/api/tenant/update-self", window.location.origin));
        const r = await fetch(u.toString(), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            tenant_token: activeTenantToken,
            plate_number: el("vgTenantSelfPlateInp")?.value?.trim() || "",
            tenant_phone: el("vgTenantSelfPhoneInp")?.value?.trim() || "",
          }),
        });
        const d = await r.json();
        if (!r.ok || !d.ok) {
          showToast(d.error || "保存失败");
          return;
        }
        activeTenantInfo = d.tenant;
        el("vgTenantMeta").textContent = `有效期余 ${d.tenant.remaining_days} 天${
          d.tenant.plates?.length ? ` · 已绑 ${d.tenant.plates.join(",")}` : ""
        }`;
        closeTenantModal();
        showToast("✅ 已保存登记，院内挪车将优先直联您本人");
      } finally {
        btn.disabled = false;
      }
    });

    const activateTenantModeIfPresent = async () => {
      if (!activeTenantToken) return;
      const u = applyWsParam(new URL("/api/tenant/info", window.location.origin));
      u.searchParams.set("tenant_token", activeTenantToken);
      const r = await fetch(u.toString());
      const d = await r.json();
      if (!r.ok || !d.ok) {
        showToast(d.error || "租客授权链接已失效");
        activeTenantToken = "";
        return;
      }
      activeTenantInfo = d.tenant;
      state.actorRole = "tenant";
      state.lockedSingleUnit = {
        unit_id: d.tenant.unit_id,
        label: `🏠 ${d.tenant.unit_name}`,
      };
      state.unitId = d.tenant.unit_id;
      localStorage.setItem(LS_UNIT, state.unitId);
      el("vgTenantBanner")?.classList.remove("hidden");
      el("vgTenantTitle").textContent = `🔑 ${d.tenant.unit_name} · 租客专享工作台`;
      el("vgTenantMeta").textContent = `授权余 ${d.tenant.remaining_days} 天${
        d.tenant.plates?.length ? ` · 已登记车牌 ${d.tenant.plates.join(",")}` : " · 支持寻位、外卖寻楼码与短时访客码"
      }`;
      // Hide guard patrol tab & landlord tenant-delegation row in tenant view!
      document.querySelector('#vgVisitorRoleTabs [data-vrole="guard"]')?.classList.add("hidden");
      // Lock unit selectors to delegated unit & hide landlord-only actions
      if (el("vgUnitSelect")) {
        el("vgUnitSelect").innerHTML = `<option value="${escHtmlAd(d.tenant.unit_id)}">🏠 ${escHtmlAd(d.tenant.unit_name)}</option>`;
        el("vgUnitSelect").disabled = true;
      }
      if (el("vgHostUnitSelect")) {
        el("vgHostUnitSelect").innerHTML = `<option value="${escHtmlAd(d.tenant.unit_id)}">${escHtmlAd(d.tenant.unit_name)}</option>`;
        el("vgHostUnitSelect").disabled = true;
      }
      el("vgOpenTenantSheetBtn")?.classList.add("hidden");
      el("vgPatrolQuietFoot")?.classList.add("hidden");
      if (!d.tenant.allow_long_pass) {
        el("vgKindFamilyLongBtn")?.classList.add("hidden");
        el("vgBentoFamilyTenantBtn")?.classList.add("hidden");
      }
      syncOwnerVerifyBadgeUI();
    };

    // ==================== Round-13: Outlook-Style "Today 源" Briefing + Smart Popup + Copilot Voice Sheet ====================
    const LS_TODAY_PREFS = `cp_voice_${WS_KEY_PREFIX}today_prefs_v1`;
    const LS_TODAY_SEEN_WIN = `cp_voice_${WS_KEY_PREFIX}today_popup_seen_v1`;
    const LS_TODAY_ACK = `cp_voice_${WS_KEY_PREFIX}today_ack_v1`;

    let lastTodayBrief = null;
    let activeTodayTopic = "all";

    const loadTodayPrefs = () => {
      try {
        return JSON.parse(localStorage.getItem(LS_TODAY_PREFS) || "{}") || {};
      } catch (_) {
        return {};
      }
    };
    const saveTodayPrefs = (p) => {
      try {
        localStorage.setItem(LS_TODAY_PREFS, JSON.stringify(p || {}));
      } catch (_) {}
    };
    const loadAckSet = () => {
      try {
        return new Set(JSON.parse(localStorage.getItem(LS_TODAY_ACK) || "[]") || []);
      } catch (_) {
        return new Set();
      }
    };
    const saveAckSet = (s) => {
      try {
        localStorage.setItem(LS_TODAY_ACK, JSON.stringify(Array.from(s).slice(-40)));
      } catch (_) {}
    };

    const renderKpiCardsHtml = (kpis) =>
      (kpis || [])
        .slice(0, 2)
        .map(
          (k) => `<div class="vg-today-kpi-card">
            <span class="vg-today-kpi-lbl">${escHtmlAd(k.label)}</span>
            <div class="vg-today-kpi-num-row">
              <strong class="vg-today-kpi-val is-${escHtmlAd(k.tone || "accent")}">${escHtmlAd(k.value)}</strong>
              <span class="vg-today-kpi-unit">${escHtmlAd(k.unit || "")}</span>
            </div>
            <span class="vg-today-kpi-sub">${escHtmlAd(k.sub || "")}</span>
          </div>`
        )
        .join("");

    const executeTodayAction = async (act) => {
      if (!act || !act.type) return;
      el("vgTodayPopupModal")?.classList.add("hidden");
      if (act.type === "extend_pass" && act.invite_token) {
        const addH = Number(act.add_hours || 4);
        const u = applyWsParam(new URL("/api/visitor/extend", window.location.origin));
        const r = await fetch(u.toString(), {
          method: "POST",
          headers: authHeaders({ "Content-Type": "application/json" }),
          body: JSON.stringify({ invite_token: act.invite_token, add_hours: addH }),
        });
        const d = await r.json().catch(() => ({}));
        if (r.ok && d.ok) {
          saveMyPassLocal(d.pass);
          const durTxt = addH >= 24 ? "1天" : `${addH}小时`;
          showToast(`已顺延通行码 ${d.pass.pass_code}（+${durTxt}）`);
          speakText(`已为您顺延通行码 ${String(d.pass.pass_code || "").split("").join(" ")} ${addH >= 24 ? "一天" : "四小时"}`);
          await fetchAndRenderTodayBriefing(false, true);
        } else {
          showToast(d.error || "顺延失败");
        }
        return;
      }
      if (act.type === "speak_live_brief") {
        switchPage("live");
        if (state.latestSingleText || state.latestSpeech) speakCurrentBrief();
        else await refreshBrief(true);
        return;
      }
      if (act.type === "ask_copilot") {
        openCopilotSheet();
        if (act.prompt) {
          if (el("vgCopilotInput")) el("vgCopilotInput").value = act.prompt;
          await runCopilotIntent(act.prompt);
        }
        return;
      }
      if (act.type === "jump_visitor_bind") {
        switchPage("visitor");
        switchVisitorSubRole("guest");
        setTimeout(() => el("vgGuestPlateInput")?.focus(), 80);
        return;
      }
      if (act.type === "jump_live_map") {
        switchPage("live");
        await refreshBrief(true);
        return;
      }
      if (act.type === "jump_visitor_tab") {
        switchPage("visitor");
        return;
      }
      if (act.type === "open_tenant_self") {
        el("vgOpenTenantSelfBtn")?.click();
        return;
      }
      if (act.type === "copy_lease_renew") {
        const uLbl = lastTodayBrief?.unit_name || state.unitId || "本户";
        copyToClipboard(
          `房东您好，咱们 ${uLbl} 的邻里停租客通行授权链接即将到期，方便时麻烦帮我重新生成续期一下，谢谢！`,
          "已复制续期提醒，可直接粘贴发给房东微信"
        );
        return;
      }
      if (act.type === "open_ad_perk") {
        const adObj = act.ad || (act.campaign_id && vgAdState.byId[act.campaign_id]) || null;
        if (adObj) {
          // Pop the perk detail/coupon/nav modal right ON TOP (`z-index: 1060`) of the current view — never jump to background tab!
          openVoiceAdModal(adObj, "18791_today");
          return;
        }
        el("vgPageToday")?.classList.add("hidden");
        switchPage("ai");
        el("vgLifeShowcaseCard")?.classList.remove("is-mobile-folded");
        el("vgLifeShowcaseCard")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    };

    const renderTodayFeedCards = () => {
      if (!lastTodayBrief) return;
      const d = lastTodayBrief;
      const ackSet = loadAckSet();
      if (el("vgTodayRoleTitle")) el("vgTodayRoleTitle").textContent = d.role_label || "今日动态";
      if (el("vgTodayDateSub")) el("vgTodayDateSub").textContent = d.date_label || "";
      if (el("vgTodayLeadText")) el("vgTodayLeadText").textContent = d.summary_lead || "";
      if (el("vgTodayKpiRow")) {
        el("vgTodayKpiRow").innerHTML = renderKpiCardsHtml(d.kpis);
      }

      const topicsBox = el("vgTodayTopicChips");
      if (topicsBox) {
        const validTopics = d.topics || [{ id: "all", label: "全部", count: (d.cards || []).length }];
        if (!validTopics.some((t) => t.id === activeTodayTopic)) activeTodayTopic = "all";
        // Hide topic filter strip when there is only 1 category (`全部` + 1 single category)!
        topicsBox.classList.toggle("hidden", validTopics.length <= 2);
        topicsBox.innerHTML = validTopics
          .map(
            (t) =>
              `<button type="button" class="vg-topic-pill ${
                t.id === activeTodayTopic ? "is-active" : ""
              }" data-topic-id="${escHtmlAd(t.id)}">${escHtmlAd(t.label)}${
                t.id !== "all" && t.count ? ` · ${t.count}` : ""
              }</button>`
          )
          .join("");
      }

      const feedBox = el("vgTodayCardsList");
      if (!feedBox) return;
      const filteredCards = (d.cards || []).filter(
        (c) => activeTodayTopic === "all" || c.topic === activeTodayTopic
      );
      if (!filteredCards.length) {
        feedBox.innerHTML = `<div style="padding:10px 12px;border-radius:12px;background:var(--surface-sub);font-size:12.5px;color:var(--muted);text-align:center;">✓ 今日通行与授权均正常，暂无待办事项</div>`;
        return;
      }

      const iconByTopic = {
        notice: "📢",
        pass_lease: "🗓️",
        parking: "🅿️",
        perks: "🎁",
      };
      feedBox.innerHTML = filteredCards
        .map((c, idx) => {
          const isRead = ackSet.has(c.card_id);
          const tlHtml = (c.timeline || []).length
            ? `<div class="vg-tl-list">${c.timeline
                .map((tl) => {
                  const liveCd = tl.valid_until ? formatLocalPassCountdown(tl.valid_until) : null;
                  const whenShow = (liveCd && !liveCd.expired ? liveCd.label : tl.when) || "";
                  const urgShow = liveCd ? liveCd.urgent : Boolean(tl.urgent);
                  const extH = Number(tl.extend_hours || 4);
                  const extLbl = tl.extend_label || (extH >= 24 ? "延期1天" : "延期4小时");
                  const whatDisplay = tl.pass_code
                    ? `<span class="vg-tl-capsule"><span class="vg-tl-capsule-kind">${escHtmlAd(
                        tl.kind_tag || "访客"
                      )}</span><span>·</span><span class="vg-tl-capsule-code">${escHtmlAd(tl.pass_code)}</span>${
                        tl.plate_masked ? `<span>·</span><span>${escHtmlAd(tl.plate_masked)}</span>` : ""
                      }</span>`
                    : `<span class="vg-tl-what">${escHtmlAd(tl.what)}</span>`;
                  return `<div class="vg-tl-item ${urgShow ? "is-urgent" : ""}">
                    <span class="vg-tl-dot" aria-hidden="true"></span>
                    <span class="vg-tl-when">${escHtmlAd(whenShow)}</span>
                    <div class="vg-tl-what-row">
                      ${whatDisplay}
                      ${
                        tl.can_extend && tl.invite_token
                          ? `<button type="button" class="vg-today-mini-btn" data-tl-extend="${escHtmlAd(
                              tl.invite_token
                            )}" data-tl-hours="${extH}">${escHtmlAd(extLbl)}</button>`
                          : ""
                      }
                    </div>
                  </div>`;
                })
                .join("")}</div>`
            : "";

          const metHtml = (c.metrics || []).length
            ? `<div class="vg-today-kpi-grid">${c.metrics
                .map(
                  (m) => `<div class="vg-today-kpi-card">
                    <span class="vg-today-kpi-lbl">${escHtmlAd(m.label)}</span>
                    <div class="vg-today-kpi-num-row">
                      <strong class="vg-today-kpi-val is-accent">${escHtmlAd(m.value)}</strong>
                      <span class="vg-today-kpi-unit">${escHtmlAd(m.unit || "")}</span>
                    </div>
                  </div>`
                )
                .join("")}</div>`
            : "";

          const actHtml = c.copilot_action
            ? `<button type="button" class="vg-card-copilot-box" data-card-act-idx="${idx}">
                <span style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">✨ ${escHtmlAd(
                  c.copilot_action.label
                )}</span>
                <span style="color:var(--accent);flex-shrink:0;">›</span>
              </button>`
            : "";

          return `<article class="vg-today-feed-card ${isRead ? "is-read" : ""}" data-cid="${escHtmlAd(c.card_id)}">
            <div class="vg-today-card-head">
              <div style="display:flex;gap:10px;min-width:0;flex:1;">
                <span class="vg-today-card-avatar is-${escHtmlAd(c.tone || "accent")}" aria-hidden="true">${
            iconByTopic[c.topic] || "☀️"
          }</span>
                <div style="min-width:0;flex:1;">
                  <span style="font-size:11px;font-weight:700;color:var(--muted);">${escHtmlAd(c.badge || "")}</span>
                  <h3 class="vg-today-card-title">${escHtmlAd(c.title)}</h3>
                </div>
              </div>
              <span style="font-size:11px;color:var(--muted);white-space:nowrap;flex-shrink:0;">${escHtmlAd(
                c.time_ago || ""
              )}</span>
            </div>
            <p class="vg-today-card-body">${escHtmlAd(c.body || "")}</p>
            ${tlHtml}
            ${metHtml}
            ${actHtml}
            <div class="vg-today-card-foot">
              <span class="vg-today-src-pill">🔒 ${escHtmlAd(c.source_label || "源 · 实时台账")}</span>
              <button type="button" class="vg-today-ack-btn" data-ack-cid="${escHtmlAd(
                c.card_id
              )}" title="标记为已知晓">✓</button>
            </div>
          </article>`;
        })
        .join("");

      feedBox.onclick = (ev) => {
        const extB = ev.target.closest("[data-tl-extend]");
        if (extB) {
          executeTodayAction({
            type: "extend_pass",
            invite_token: extB.getAttribute("data-tl-extend"),
            add_hours: Number(extB.getAttribute("data-tl-hours") || 4),
          });
          return;
        }
        const actB = ev.target.closest("[data-card-act-idx]");
        if (actB) {
          const item = filteredCards[Number(actB.getAttribute("data-card-act-idx"))];
          if (item && item.copilot_action) executeTodayAction(item.copilot_action);
          return;
        }
        const ackB = ev.target.closest("[data-ack-cid]");
        if (ackB) {
          const cid = ackB.getAttribute("data-ack-cid");
          const s = loadAckSet();
          if (s.has(cid)) s.delete(cid);
          else s.add(cid);
          saveAckSet(s);
          renderTodayFeedCards();
        }
      };
    };

    const maybeShowSmartTodayPopup = (d) => {
      if (!d || d.suppress_auto_popup || state.autostartRequested || urlParams.get("role") === "guard") return;
      const todayIso = new Date().toISOString().slice(0, 10);
      const winKey = `${todayIso}:${d.time_window || "day"}`;
      let seen = {};
      try {
        seen = JSON.parse(localStorage.getItem(LS_TODAY_SEEN_WIN) || "{}") || {};
      } catch (_) {}
      if (seen.winKey === winKey) return;
      try {
        localStorage.setItem(LS_TODAY_SEEN_WIN, JSON.stringify({ winKey, fp: d.fingerprint }));
      } catch (_) {}

      if (el("vgTodayPopupTitle")) el("vgTodayPopupTitle").textContent = `${d.greeting} · ${d.role_label}`;
      if (el("vgTodayPopupDate")) el("vgTodayPopupDate").textContent = `${d.date_label} · 今日与未来 7 天重点`;
      if (el("vgTodayPopupLead")) el("vgTodayPopupLead").textContent = d.summary_lead || "";
      if (el("vgTodayPopupKpis")) el("vgTodayPopupKpis").innerHTML = renderKpiCardsHtml(d.kpis);
      const hlBox = el("vgTodayPopupHighlights");
      if (hlBox) {
        const hlRows = [];
        (d.cards || []).slice(0, 3).forEach((c) => {
          if ((c.timeline || []).length) {
            c.timeline.slice(0, 2).forEach((t) => {
              const liveCd = t.valid_until ? formatLocalPassCountdown(t.valid_until) : null;
              hlRows.push({
                when: (liveCd && !liveCd.expired ? liveCd.label : t.when) || "",
                what: t.what,
                urgent: liveCd ? liveCd.urgent : t.urgent,
              });
            });
          } else {
            hlRows.push({ when: c.badge || c.time_ago, what: c.title, urgent: c.priority >= 88 });
          }
        });
        hlBox.innerHTML = hlRows
          .slice(0, 3)
          .map(
            (r) => `<div class="vg-tl-item ${r.urgent ? "is-urgent" : ""}">
              <span class="vg-tl-dot" aria-hidden="true"></span>
              <span class="vg-tl-when">${escHtmlAd(r.when)}</span>
              <div class="vg-tl-what-row"><span class="vg-tl-what">${escHtmlAd(r.what)}</span></div>
            </div>`
          )
          .join("");
      }
      el("vgTodayPopupModal")?.classList.remove("hidden");
    };

    const fetchAndRenderTodayBriefing = async (allowAutoPopup = false, _force = false) => {
      try {
        const unitVal = activeTenantInfo
          ? activeTenantInfo.unit_id
          : activeGuestPass
          ? activeGuestPass.unit_id
          : state.unitId || "8-1";
        const myTokens = loadMySavedPasses()
          .map((x) => x.invite_token)
          .filter(Boolean);
        const unitVerifyTok = getHostVerifyTokenForUnit(unitVal);
        const prefs = loadTodayPrefs();
        const u = applyWsParam(new URL("/api/today/briefing", window.location.origin));
        const r = await fetchWithTimeout(
          u.toString(),
          {
            method: "POST",
            headers: authHeaders({
              "Content-Type": "application/json",
              ...(unitVerifyTok ? { "X-Host-Verify-Token": unitVerifyTok } : {}),
            }),
            body: JSON.stringify({
              unit_id: unitVal,
              invite_token: activeInviteToken || state.visitToken || "",
              tenant_token: activeTenantToken || state.tenantToken || "",
              my_invite_tokens: myTokens,
              prefs,
              use_ai_lead: true,
            }),
          },
          4800
        );
        if (!r.ok) return null;
        const d = await r.json();
        if (!d || !d.ok) return null;
        lastTodayBrief = d;

        const badgeEl = el("vgTodayTabBadge");
        if (badgeEl) {
          const cnt = Number(d.unread_priority_count || 0);
          badgeEl.textContent = String(cnt);
          badgeEl.classList.toggle("hidden", cnt <= 0);
        }

        renderTodayFeedCards();
        renderCopilotStarters();
        if (allowAutoPopup) maybeShowSmartTodayPopup(d);
        return d;
      } catch (_) {
        return null;
      }
    };
    state.refreshTodayFn = fetchAndRenderTodayBriefing;

    el("vgTodayTopicChips")?.addEventListener("click", (ev) => {
      const b = ev.target.closest("[data-topic-id]");
      if (!b) return;
      activeTodayTopic = b.getAttribute("data-topic-id") || "all";
      renderTodayFeedCards();
    });

    el("vgSpeakTodayBtn")?.addEventListener("click", () => {
      if (lastTodayBrief?.summary_lead) speakText(lastTodayBrief.summary_lead);
    });
    document.querySelectorAll("[data-today-fb]").forEach((b) => {
      b.addEventListener("click", () => {
        document.querySelectorAll("[data-today-fb]").forEach((x) => x.classList.remove("is-picked"));
        b.classList.add("is-picked");
        showToast(b.getAttribute("data-today-fb") === "up" ? "感谢认可，将持续为您精炼每日重点" : "已记录反馈，可在“自定义”调整关注偏好");
      });
    });

    // Sort Popmenu & Custom Today Preferences Modal
    el("vgTodaySortBtn")?.addEventListener("click", (ev) => {
      ev.stopPropagation();
      el("vgTodaySortMenu")?.classList.toggle("hidden");
    });
    document.addEventListener("click", (ev) => {
      if (!ev.target.closest("#vgTodaySortBtn") && !ev.target.closest("#vgTodaySortMenu")) {
        el("vgTodaySortMenu")?.classList.add("hidden");
      }
    });
    document.querySelectorAll("[data-today-sort]").forEach((b) => {
      b.addEventListener("click", async () => {
        const sortMode = b.getAttribute("data-today-sort") || "priority";
        document.querySelectorAll("[data-today-sort]").forEach((x) => {
          const sel = x.getAttribute("data-today-sort") === sortMode;
          x.classList.toggle("is-selected", sel);
          x.textContent = `${sel ? "✓ " : ""}${x.getAttribute("data-today-sort") === "latest" ? "最新动态" : "优先级"}`;
        });
        const p = loadTodayPrefs();
        p.sort_by = sortMode;
        saveTodayPrefs(p);
        el("vgTodaySortMenu")?.classList.add("hidden");
        await fetchAndRenderTodayBriefing(false, true);
      });
    });
    el("vgTodayForceRefreshBtn")?.addEventListener("click", async () => {
      el("vgTodaySortMenu")?.classList.add("hidden");
      await fetchAndRenderTodayBriefing(false, true);
      showToast("已更新今日与未来 7 天简报");
    });

    const closeTodayPrefs = () => el("vgTodayPrefsModal")?.classList.add("hidden");
    el("vgCloseTodayPrefsBtn")?.addEventListener("click", closeTodayPrefs);
    el("vgTodayPrefsBackdrop")?.addEventListener("click", closeTodayPrefs);
    el("vgTodayPrefsBtn")?.addEventListener("click", () => {
      const p = loadTodayPrefs();
      if (el("vgPrefFocusEvChk")) el("vgPrefFocusEvChk").checked = Boolean(p.focus_ev);
      if (el("vgPrefHideOffersChk")) el("vgPrefHideOffersChk").checked = Boolean(p.hide_offers);
      if (el("vgPrefCustomNoteInp")) el("vgPrefCustomNoteInp").value = p.custom_note || "";
      el("vgTodayPrefsModal")?.classList.remove("hidden");
    });
    el("vgSaveTodayPrefsBtn")?.addEventListener("click", async () => {
      const p = loadTodayPrefs();
      p.focus_ev = Boolean(el("vgPrefFocusEvChk")?.checked);
      p.hide_offers = Boolean(el("vgPrefHideOffersChk")?.checked);
      p.custom_note = (el("vgPrefCustomNoteInp")?.value || "").trim();
      saveTodayPrefs(p);
      closeTodayPrefs();
      await fetchAndRenderTodayBriefing(false, true);
      showToast("已保存您的“今天”自定义偏好");
    });

    const closeTodayPopup = () => el("vgTodayPopupModal")?.classList.add("hidden");
    el("vgCloseTodayPopupBtn")?.addEventListener("click", closeTodayPopup);
    el("vgTodayPopupBackdrop")?.addEventListener("click", closeTodayPopup);
    el("vgPopupOpenFullTodayBtn")?.addEventListener("click", () => {
      closeTodayPopup();
      switchPage("today");
    });
    el("vgPopupSpeakBtn")?.addEventListener("click", () => {
      if (lastTodayBrief?.summary_lead) speakText(lastTodayBrief.summary_lead);
    });

    // Collapsible Floating Widget Dock (`[ ☀️ 今日 | 🎙️ 管家 | › ]` <-> `‹`)
    const LS_FLOAT_COLLAPSED = `cp_voice_${WS_KEY_PREFIX}float_collapsed_v1`;
    const applyFloatDockCollapsed = (collapsed) => {
      el("vgFloatWidgetDock")?.classList.toggle("is-collapsed", Boolean(collapsed));
      el("vgFloatPillBody")?.classList.toggle("hidden", Boolean(collapsed));
      el("vgFloatExpandBtn")?.classList.toggle("hidden", !collapsed);
    };
    applyFloatDockCollapsed(localStorage.getItem(LS_FLOAT_COLLAPSED) === "1");
    el("vgFloatCollapseBtn")?.addEventListener("click", () => {
      localStorage.setItem(LS_FLOAT_COLLAPSED, "1");
      applyFloatDockCollapsed(true);
    });
    el("vgFloatExpandBtn")?.addEventListener("click", () => {
      localStorage.setItem(LS_FLOAT_COLLAPSED, "0");
      applyFloatDockCollapsed(false);
    });

    const closeTodayQuickModal = () => el("vgPageToday")?.classList.add("hidden");
    el("vgFloatTodayBtn")?.addEventListener("click", () => {
      el("vgPageToday")?.classList.remove("hidden");
      fetchAndRenderTodayBriefing(false, false);
    });
    el("vgCloseTodayQuickBtn")?.addEventListener("click", closeTodayQuickModal);
    el("vgTodayQuickBackdrop")?.addEventListener("click", closeTodayQuickModal);

    // ==================== Minimalist Copilot Sheet + 7-Oil / 8-NEV Poka-Yoke Plate Slot Editor ====================
    const ALL_CN_PROVS = "鄂粤沪京浙苏川豫鲁湘皖闽赣渝陕冀津辽吉黑贵桂晋蒙甘青琼云藏宁新".split("");
    const ALL_PLATE_LTRS = "ABCDEFGHJKLMNPQRSTUVWXYZ".split(""); // Strictly excludes I and O
    const ALL_PLATE_DIGS = "0123456789".split("");

    const cpMicSvg = `<svg viewBox="0 0 18 18" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M3.5 7.5v3M6.8 4.8v8.4M10.2 3.6v10.8M13.5 6.2v5.6"/></svg>`;
    let copilotInFlightSeq = 0;
    let copilotAbortCtrl = null;
    let copilotBusy = false;
    let copilotMicCtrl = null;

    const setCopilotBusyUI = (busy) => {
      copilotBusy = Boolean(busy);
      el("vgCopilotSheetModal")?.querySelector(".vg-copilot-bar")?.classList.toggle("is-busy", copilotBusy);
      const sendB = el("vgCopilotSendBtn");
      const inpEl = el("vgCopilotInput");
      const plusB = el("vgCopilotArrangeShortcutBtn");
      const micB = el("vgCopilotVoiceBtn");
      if (inpEl) inpEl.readOnly = copilotBusy;
      if (plusB) plusB.disabled = copilotBusy;
      if (sendB) {
        if (copilotBusy) {
          sendB.classList.remove("hidden");
          sendB.disabled = true;
          sendB.textContent = "识别中…";
        } else {
          sendB.disabled = false;
          sendB.textContent = "发送";
          sendB.classList.toggle("hidden", !Boolean(inpEl?.value?.trim()));
        }
      }
      if (micB) {
        if (copilotBusy) {
          micB.disabled = true;
          micB.classList.add("is-processing");
          micB.textContent = "…";
        } else {
          micB.disabled = false;
          micB.classList.remove("is-processing");
          if (!micB.classList.contains("is-done") && !micB.classList.contains("is-listening")) {
            micB.innerHTML = cpMicSvg;
          }
        }
      }
    };

    const abortCopilotInFlight = () => {
      copilotInFlightSeq += 1;
      if (copilotAbortCtrl) {
        try {
          copilotAbortCtrl.abort();
        } catch (_) {}
        copilotAbortCtrl = null;
      }
      if (copilotMicCtrl) copilotMicCtrl.cancel();
      setCopilotBusyUI(false);
    };

    const closeCopilotSheet = () => {
      abortCopilotInFlight();
      el("vgCopilotSheetModal")?.classList.add("hidden");
    };
    const renderCopilotStarters = () => {
      const box = el("vgCopilotStarters");
      if (!box) return;
      const shortU = String(state.unitId || "8-1");
      const list = lastTodayBrief?.copilot_starters?.length
        ? lastTodayBrief.copilot_starters
        : [
            { label: "今日提醒", action: "speak_today" },
            { label: `回${shortU}停哪`, action: "ask", query: `现在回${shortU}停哪排最近？` },
            { label: "安排访客来访", action: "arrange_pass", sample: `今天下午鄂A88990来${shortU}探亲` },
          ];
      box.innerHTML = list
        .map(
          (st, idx) =>
            `<button type="button" class="vg-copilot-starter-pill" data-cp-starter="${idx}">${escHtmlAd(st.label)}</button>`
        )
        .join("");
      box.onclick = async (ev) => {
        const b = ev.target.closest("[data-cp-starter]");
        if (!b) return;
        const item = list[Number(b.getAttribute("data-cp-starter"))];
        if (!item) return;
        abortCopilotInFlight();
        if (item.action === "speak_today") {
          const d = lastTodayBrief || (await fetchAndRenderTodayBriefing(false, true));
          const txt = d?.summary_lead || "今日车位与通行正常。";
          const stg = el("vgCopilotStage");
          if (stg) {
            stg.classList.remove("hidden");
            stg.innerHTML = `<p class="vg-copilot-ans-body" style="margin:0;">${escHtmlAd(txt)}</p>
              <div style="display:flex;gap:8px;"><button type="button" class="vg-today-mini-btn" id="vgCpGoTodayBtn">查看详情 ›</button></div>`;
            el("vgCpGoTodayBtn")?.addEventListener("click", () => {
              closeCopilotSheet();
              switchPage("today");
            });
          }
          speakText(txt);
        } else if (item.action === "speak_route") {
          closeCopilotSheet();
          if (lastWfData) speakText(lastWfData.summary_instruction || lastWfData.headline_turn);
        } else if (item.action === "speak_live") {
          closeCopilotSheet();
          switchPage("live");
          await refreshBrief(true);
        } else if (item.action === "open_walk_guide") {
          closeCopilotSheet();
          switchPage("visitor");
          el("vgWayfindingCard")?.classList.remove("hidden");
          if (lastWfData) speakText(lastWfData.summary_instruction || lastWfData.headline_turn);
        } else if (item.action === "arrange_pass") {
          renderInteractivePlateEditor({
            intent: "arrange_visitor",
            unit_id: state.unitId || "8-1",
            pass_kind: "short_visit",
            duration_key: "4h",
            plate: "",
            energy_type: "oil_7",
            prov_candidates: ["鄂", "粤", "沪", "京", "浙", "苏"],
            letter_candidates: ["A", "B", "C", "D"],
            alt_plates: [],
          });
        } else if (item.query) {
          if (el("vgCopilotInput")) el("vgCopilotInput").value = item.query;
          await runCopilotIntent(item.query);
        }
      };
    };

    const renderInteractivePlateEditor = (hubData) => {
      const stg = el("vgCopilotStage");
      if (!stg) return;
      stg.classList.remove("hidden");

      let pKind = hubData.pass_kind || "short_visit";
      let durKey = hubData.duration_key || (pKind === "courier" ? "60m" : "4h");
      let targetU = activeTenantInfo ? activeTenantInfo.unit_id : hubData.unit_id || state.unitId || "8-1";
      let slots = new Array(8).fill("");
      const initP = String(hubData.plate || "").trim().toUpperCase();
      const partialArr = Array.isArray(hubData.partial_slots) ? hubData.partial_slots : [];
      if (initP.length >= 2) {
        for (let i = 0; i < Math.min(8, initP.length); i++) slots[i] = initP[i];
      } else if (partialArr.length > 0) {
        for (let i = 0; i < Math.min(8, partialArr.length); i++) {
          slots[i] = String(partialArr[i] || "").toUpperCase();
        }
      }
      const hadInitialSpeechChars = slots.some(Boolean);
      let pickerOpenForSlot =
        pKind === "courier"
          ? -1
          : hubData.province_missing || (hadInitialSpeechChars && !slots[0])
          ? 0
          : hubData.plate_uncertain && hadInitialSpeechChars
          ? 0
          : -1;
      let pokaMsg = String(hubData.phonetic_hint || "");
      let pokaIsWarn = Boolean(hubData.province_missing);

      const unitOpts = (state.units || []).length
        ? state.units
            .map((u) => {
              const shortLbl = String(u.name || u.unit_id).replace(/[（(].*?[）)]/g, "").trim();
              return `<option value="${escHtmlAd(u.unit_id)}" ${u.unit_id === targetU ? "selected" : ""}>${escHtmlAd(shortLbl)}</option>`;
            })
            .join("")
        : `<option value="${escHtmlAd(targetU)}">${escHtmlAd(targetU)}</option>`;

      const computePlateState = () => {
        const anyFilled = slots.some(Boolean);
        const first7Full = slots.slice(0, 7).every(Boolean);
        const slot8Full = Boolean(slots[7]);
        const missingProv = !slots[0] && slots.slice(1).some(Boolean);
        const missingLtr = Boolean(slots[0]) && !slots[1] && slots.slice(2).some(Boolean);
        const fullPlate = first7Full ? slots.slice(0, slot8Full ? 8 : 7).join("") : "";
        return { anyFilled, first7Full, slot8Full, missingProv, missingLtr, fullPlate };
      };

      const rerenderCard = () => {
        const isCourier = pKind === "courier";
        const pst = computePlateState();

        let pickerHtml = "";
        if (!isCourier && pickerOpenForSlot >= 0) {
          if (pickerOpenForSlot === 0) {
            const topProvs = new Set((hubData.prov_candidates || []).slice(0, 4));
            const orderedProvs = [
              ...(hubData.prov_candidates || []).filter((p) => ALL_CN_PROVS.includes(p)),
              ...ALL_CN_PROVS.filter((p) => !(hubData.prov_candidates || []).includes(p)),
            ];
            pickerHtml = `<div class="vg-plate-picker-grid">${orderedProvs
              .map(
                (p) =>
                  `<button type="button" class="vg-plate-key-btn ${topProvs.has(p) ? "is-top-cand" : ""}" data-pick-ch="${p}">${p}</button>`
              )
              .join("")}</div>`;
          } else if (pickerOpenForSlot === 1) {
            const topLtrs = new Set((hubData.letter_candidates || []).slice(0, 4));
            pickerHtml = `<div class="vg-plate-picker-grid">${ALL_PLATE_LTRS.map(
              (l) =>
                `<button type="button" class="vg-plate-key-btn ${topLtrs.has(l) ? "is-top-cand" : ""}" data-pick-ch="${l}">${l}</button>`
            ).join("")}</div>`;
          } else {
            const keys = [...ALL_PLATE_DIGS, ...ALL_PLATE_LTRS];
            pickerHtml = `<div class="vg-plate-picker-grid">${keys
              .map((k) => `<button type="button" class="vg-plate-key-btn" data-pick-ch="${k}">${k}</button>`)
              .join("")}<button type="button" class="vg-plate-key-btn" data-pick-del="1">⌫</button></div>`;
          }
        }

        const altChipsHtml =
          !isCourier && Array.isArray(hubData.alt_plates) && hubData.alt_plates.length
            ? `<div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center;">
                <span style="font-size:11px;color:var(--muted);">同音备选：</span>
                ${hubData.alt_plates
                  .map(
                    (ap) =>
                      `<button type="button" class="vg-today-mini-btn" data-alt-plate="${escHtmlAd(ap)}">${escHtmlAd(ap)}</button>`
                  )
                  .join("")}
              </div>`
            : "";

        let slotsHtml = "";
        if (!isCourier) {
          let rightMeta = `<span style="font-size:11.5px;color:var(--muted);">选填 · 按位数自动识油/电</span>`;
          if (pst.missingProv) {
            rightMeta = `<span style="font-size:11.5px;color:#d97706;font-weight:700;">请补全第1格省简称</span>`;
          } else if (pst.first7Full && pst.slot8Full) {
            rightMeta = `<span style="font-size:11.5px;color:var(--green);font-weight:700;">⚡ 8位新能源</span>`;
          } else if (pst.first7Full) {
            rightMeta = `<span style="font-size:11.5px;color:var(--accent);font-weight:700;">7位油车</span>`;
          }
          const clearBtn = pst.anyFilled
            ? `<button type="button" id="vgCpClearPlateBtn" style="border:none;background:transparent;color:var(--muted);font-size:11.5px;padding:0 2px;cursor:pointer;">清空</button>`
            : "";

          const cells = [];
          for (let i = 0; i < 8; i++) {
            if (i === 2) cells.push(`<span class="vg-plate-slot-dot">·</span>`);
            const isFoc = pickerOpenForSlot === i;
            const val = slots[i];
            let cls = "vg-plate-slot-cell";
            let disp = val;
            if (!val) {
              if (i === 0 && pst.missingProv) {
                cls += " is-missing-prov";
                disp = "省?";
              } else if (i === 0) {
                cls += " is-placeholder";
                disp = "省";
              } else if (i === 7) {
                cls += " is-nev-optional";
                disp = "+绿";
              } else {
                cls += " is-placeholder";
                disp = "·";
              }
            } else if (i === 7) {
              cls += " is-nev-slot";
            }
            if (isFoc) cls += " is-focused";
            cells.push(
              `<button type="button" class="${cls}" data-slot-idx="${i}" title="${
                i === 0 ? "第1格：省份简称" : i === 7 ? "第8格：新能源专用（7位油车留空即可）" : ""
              }">${escHtmlAd(disp)}</button>`
            );
          }
          slotsHtml = `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
              <span style="font-size:12px;font-weight:700;color:var(--text);">点格核对车牌</span>
              <span style="display:inline-flex;align-items:center;gap:6px;">${rightMeta}${clearBtn}</span>
            </div>
            <div class="vg-plate-slot-row">${cells.join("")}</div>
            ${altChipsHtml}
            ${pickerHtml}
          `;
        } else {
          slotsHtml = `<div style="font-size:12px;color:var(--muted);padding:2px 0;">🛵 外卖码仅限骑手单次核销入园，转发他人无效</div>`;
        }

        const hintColor = pokaIsWarn ? "#d97706" : "var(--muted)";
        stg.innerHTML = `<div style="display:flex;flex-direction:column;gap:8px;">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
            <select id="vgCpUnitSel" class="vg-sub-select" ${activeTenantInfo ? "disabled" : ""}>${unitOpts}</select>
            <select id="vgCpKindDurSel" class="vg-sub-select">
              <option value="short_visit:4h" ${pKind === "short_visit" && !["8h", "12h"].includes(durKey) ? "selected" : ""}>亲友来访 · 4小时</option>
              <option value="short_visit:8h" ${pKind === "short_visit" && durKey === "8h" ? "selected" : ""}>亲友半天 · 8小时</option>
              <option value="overnight:24h" ${pKind === "overnight" && durKey !== "48h" && durKey !== "72h" ? "selected" : ""}>过夜小住 · 24小时</option>
              <option value="overnight:48h" ${pKind === "overnight" && (durKey === "48h" || durKey === "72h") ? "selected" : ""}>次日/两日 · 48小时</option>
              <option value="service:2h" ${pKind === "service" ? "selected" : ""}>送货/家政 · 2小时</option>
              <option value="family_long:7d" ${pKind === "family_long" ? "selected" : ""}>家人探亲 · 7天</option>
              <option value="courier:60m" ${pKind === "courier" ? "selected" : ""}>外卖/快递 · 单次60分</option>
            </select>
          </div>
          ${slotsHtml}
          <p id="vgCpPokaHint" style="margin:0;font-size:11.5px;color:${hintColor};display:${pokaMsg ? "block" : "none"};">${escHtmlAd(pokaMsg)}</p>
          <button type="button" id="vgCpConfirmIssueBtn" class="vg-btn vg-btn-primary vg-btn-cta">生成通行码</button>
        </div>`;

        el("vgCpUnitSel")?.addEventListener("change", (e) => {
          targetU = e.target.value;
        });
        el("vgCpKindDurSel")?.addEventListener("change", (e) => {
          const [k, d] = String(e.target.value || "short_visit:4h").split(":");
          pKind = k;
          durKey = d;
          rerenderCard();
        });
        el("vgCpClearPlateBtn")?.addEventListener("click", () => {
          slots = new Array(8).fill("");
          pokaMsg = "";
          pokaIsWarn = false;
          pickerOpenForSlot = -1;
          rerenderCard();
        });
        stg.querySelectorAll("[data-slot-idx]").forEach((b) => {
          b.addEventListener("click", () => {
            const idx = Number(b.getAttribute("data-slot-idx"));
            pickerOpenForSlot = pickerOpenForSlot === idx ? -1 : idx;
            rerenderCard();
          });
        });
        stg.querySelectorAll("[data-alt-plate]").forEach((b) => {
          b.addEventListener("click", () => {
            const ap = String(b.getAttribute("data-alt-plate") || "").toUpperCase();
            slots = new Array(8).fill("");
            for (let i = 0; i < Math.min(8, ap.length); i++) slots[i] = ap[i];
            pokaMsg = "";
            pokaIsWarn = false;
            pickerOpenForSlot = -1;
            rerenderCard();
          });
        });
        stg.querySelectorAll("[data-pick-ch]").forEach((b) => {
          b.addEventListener("click", () => {
            const ch = b.getAttribute("data-pick-ch") || "";
            const cur = pickerOpenForSlot;
            slots[cur] = ch;
            pokaMsg = "";
            pokaIsWarn = false;
            // Advance automatically through slots 0..6; once 7 chars are complete, close keyboard unless user tapped slot 7!
            if (cur === 0 && slots.slice(1, 7).every(Boolean)) {
              pickerOpenForSlot = -1;
            } else if (cur < 6) {
              pickerOpenForSlot = cur + 1;
            } else {
              pickerOpenForSlot = -1;
            }
            rerenderCard();
          });
        });
        stg.querySelector("[data-pick-del]")?.addEventListener("click", () => {
          slots[pickerOpenForSlot] = "";
          if (pickerOpenForSlot === 7) {
            pickerOpenForSlot = -1;
          } else if (pickerOpenForSlot > 2) {
            pickerOpenForSlot -= 1;
          }
          rerenderCard();
        });

        const doIssueFromCopilot = async () => {
          const curSt = computePlateState();
          let plFinal = "";
          if (pKind !== "courier" && curSt.anyFilled) {
            if (!slots[0]) {
              pokaMsg = "请先点选第 1 格补全省份简称（或点「清空」免绑车牌直接生成）";
              pokaIsWarn = true;
              pickerOpenForSlot = 0;
              rerenderCard();
              return;
            }
            if (!slots[1]) {
              pokaMsg = "请点选第 2 格补全发牌字母";
              pokaIsWarn = true;
              pickerOpenForSlot = 1;
              rerenderCard();
              return;
            }
            if (!curSt.first7Full) {
              const firstEmpty = slots.findIndex((v, idx) => idx < 7 && !v);
              pokaMsg = "车牌尚未填满（油车 7 位、新能源 8 位；也可点「清空」免绑牌生成）";
              pokaIsWarn = true;
              pickerOpenForSlot = firstEmpty >= 0 ? firstEmpty : 2;
              rerenderCard();
              return;
            }
            plFinal = curSt.fullPlate;
          }

          const btnI = el("vgCpConfirmIssueBtn");
          if (btnI) btnI.disabled = true;
          const unitVerifyTok = getHostVerifyTokenForUnit(targetU);
          const uCreate = applyWsParam(new URL("/api/visitor/create", window.location.origin));
          const rC = await fetch(uCreate.toString(), {
            method: "POST",
            headers: authHeaders({
              "Content-Type": "application/json",
              ...(unitVerifyTok ? { "X-Host-Verify-Token": unitVerifyTok } : {}),
            }),
            body: JSON.stringify({
              unit_id: targetU,
              pass_kind: pKind,
              duration_key: durKey,
              plate_number: plFinal,
              tenant_token: activeTenantToken || "",
            }),
          });
          const dC = await rC.json();
          if (rC.status === 401 && dC.owner_verify_required) {
            if (btnI) btnI.disabled = false;
            openOwnerVerifyModal(targetU, doIssueFromCopilot);
            return;
          }
          if (!rC.ok || !dC.ok) {
            if (btnI) btnI.disabled = false;
            showToast(dC.error || "生成失败");
            return;
          }
          saveMyPassLocal(dC.pass);
          const spC = buildCleanPassSharePayload(dC.pass);
          const ruleHint = dC.pass.multi_entry === false ? "单次入园有效" : "有效期内可多次进出";

          stg.innerHTML = `<div style="text-align:center;padding:4px 0;display:flex;flex-direction:column;gap:6px;">
            <span style="font-size:12px;color:var(--green);font-weight:600;">✅ 通行码已生成 · ${escHtmlAd(ruleHint)}${
              dC.pass.plate_number ? " · " + escHtmlAd(dC.pass.plate_number) : ""
            }</span>
            <div class="vg-vp-code-hero" style="margin:2px 0;">${escHtmlAd(dC.pass.pass_code)}</div>
            <div style="display:flex;gap:8px;justify-content:center;flex-wrap:wrap;">
              <button type="button" id="vgCpNativeSharePassBtn" class="vg-btn vg-btn-primary vg-btn-sm">转发到微信/应用</button>
              <button type="button" id="vgCpCopyOnlyPassBtn" class="vg-btn vg-btn-soft vg-btn-sm">复制文案</button>
            </div>
          </div>`;
          el("vgCpNativeSharePassBtn")?.addEventListener("click", () => {
            shareOrCopyText(spC.title, spC.bodyNoUrl, spC.url, "已复制通行证文案，可直接粘贴发送", dC.pass);
          });
          el("vgCpCopyOnlyPassBtn")?.addEventListener("click", () => {
            copyToClipboard(spC.fullText, "✅ 已复制通行证文案与链接");
          });
          copyToClipboard(spC.fullText, `已生成 ${dC.pass.pass_code}，可点「转发到微信/应用」直接分享`);
          speakText(`已生成通行码 ${String(dC.pass.pass_code).split("").join(" ")}`);
          fetchAndRenderTodayBriefing(false, true);
        };
        el("vgCpConfirmIssueBtn")?.addEventListener("click", doIssueFromCopilot);
      };
      rerenderCard();
    };

    const openCopilotSheet = () => {
      renderCopilotStarters();
      el("vgCopilotSheetModal")?.classList.remove("hidden");
      if (!lastTodayBrief) fetchAndRenderTodayBriefing(false, false);
    };
    state.openCopilotWithIntent = (intentObj) => {
      openCopilotSheet();
      renderInteractivePlateEditor(intentObj);
    };

    el("vgCopilotOrbBtn")?.addEventListener("click", openCopilotSheet);
    el("vgCloseCopilotSheetBtn")?.addEventListener("click", closeCopilotSheet);
    el("vgCopilotSheetBackdrop")?.addEventListener("click", closeCopilotSheet);

    el("vgCopilotInput")?.addEventListener("input", (ev) => {
      if (copilotBusy) return;
      const hasTxt = Boolean(ev.target.value.trim());
      el("vgCopilotSendBtn")?.classList.toggle("hidden", !hasTxt);
    });
    el("vgCopilotArrangeShortcutBtn")?.addEventListener("click", () => {
      if (copilotBusy) return;
      abortCopilotInFlight();
      renderInteractivePlateEditor({
        intent: "arrange_visitor",
        unit_id: state.unitId || "8-1",
        pass_kind: "short_visit",
        duration_key: "4h",
        plate: "",
        energy_type: "oil_7",
        prov_candidates: ["鄂", "粤", "沪", "京", "浙", "苏"],
        letter_candidates: ["A", "B", "C", "D"],
        alt_plates: [],
      });
    });

    const parseLocalVisitorFallback = (rawQ) => {
      const s = String(rawQ || "").trim();
      const sClean = s.replace(/[\s·•\-_.,，。！？、!?:：;；"'“”‘’]+/g, "");
      const isPoi = /(?:加油站|加油|超充|快充|洗车|补胎|汽修|保养|驿站|菜鸟|哪里有|在哪|多久到期|几张码)/.test(s);
      if (isPoi) return null;
      const isCour = /(?:外卖|快递|闪送|跑腿|送餐|美团|饿了么|骑手)/.test(s);
      const isVis = /(?:访客|来客|客人|朋友|亲戚|爸妈|父母|过来|汇过来|会过来|到访|来访|探访|探亲|放行|通行码|访客码|过夜|搬家|送货)/.test(s);
      const inferKindDurLocal = (txt) => {
        if (/探亲|常住|爸妈|父母/.test(txt)) return ["family_long", "7d"];
        if (/明天|明日|明早|明晚/.test(txt)) return ["overnight", "48h"];
        if (/过夜|住一晚/.test(txt)) return ["overnight", "24h"];
        if (/搬家|送货|拉货|装修|安装|保洁|家政|师傅/.test(txt)) return ["service", "2h"];
        return ["short_visit", "4h"];
      };
      const mExact = sClean.match(/([京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼][A-Za-z][A-Za-z0-9]{5,6})/);
      if (mExact) {
        const pl = mExact[1].toUpperCase();
        const [lk, ld] = inferKindDurLocal(s);
        return {
          intent: "arrange_visitor",
          unit_id: state.unitId || "8-1",
          pass_kind: lk,
          duration_key: ld,
          plate: pl,
          energy_type: pl.length === 8 ? "nev_8" : "oil_7",
          province_missing: false,
          partial_slots: pl.split(""),
          plate_uncertain: false,
          prov_candidates: [pl[0], "鄂", "粤", "沪", "京", "浙", "苏"],
          letter_candidates: [pl[1], "A", "B", "C", "D"],
          alt_plates: [],
        };
      }
      const m2a = sClean.match(/2([A-HJ-NP-Za-hj-np-z][A-Za-z0-9]{5,6})/);
      if (m2a) {
        const pl2 = `鄂${m2a[1].toUpperCase()}`;
        const [lk2, ld2] = inferKindDurLocal(s);
        return {
          intent: "arrange_visitor",
          unit_id: state.unitId || "8-1",
          pass_kind: lk2,
          duration_key: ld2,
          plate: pl2,
          energy_type: pl2.length === 8 ? "nev_8" : "oil_7",
          province_missing: false,
          partial_slots: pl2.split(""),
          phonetic_hint: "首字「2」已匹配省简称「鄂」，可点第 1 格调整",
          plate_uncertain: true,
          prov_candidates: ["鄂", "粤", "沪", "京", "浙", "苏"],
          letter_candidates: [pl2[1], "A", "B", "C", "D"],
          alt_plates: [],
        };
      }
      if (isCour || isVis) {
        const [lk3, ld3] = inferKindDurLocal(s);
        return {
          intent: isCour ? "arrange_courier" : "arrange_visitor",
          unit_id: state.unitId || "8-1",
          pass_kind: isCour ? "courier" : lk3,
          duration_key: isCour ? "60m" : ld3,
          plate: "",
          energy_type: "oil_7",
          province_missing: false,
          partial_slots: [],
          plate_uncertain: false,
          prov_candidates: ["鄂", "粤", "沪", "京", "浙", "苏"],
          letter_candidates: ["A", "B", "C", "D"],
          alt_plates: [],
        };
      }
      return null;
    };

    const runCopilotIntent = async (rawText) => {
      const q = String(rawText || "").trim();
      if (!q || copilotBusy) return;
      const stg = el("vgCopilotStage");
      if (!stg) return;
      stg.classList.remove("hidden");

      // Fast-path 0: Local 0ms Mic-Check / Greeting (`"hello hello"`, `"喂喂"`, `"你好"`, `"在吗"`) — ZERO network wait!
      const qCompact = q.replace(/[，。！？,.!?、~\-_\s]+/g, "").toLowerCase();
      if (/^(?:hello|hi|hey|ok|test|testing|哈喽|嗨|喂|你好|您好|在吗|在不在|听到吗|能听到吗|测试)+$/.test(qCompact)) {
        const greetMsg = "我在呢！您可以直接说「回几号楼停哪」、「附近哪里有加油站」，或报车牌号生成访客通行码。";
        stg.innerHTML = `<p class="vg-copilot-ans-body" style="margin:0;">${escHtmlAd(greetMsg)}</p>`;
        speakText(greetMsg);
        return;
      }

      const mySeq = ++copilotInFlightSeq;
      if (copilotAbortCtrl) {
        try {
          copilotAbortCtrl.abort();
        } catch (_) {}
      }
      const reqCtrl = typeof AbortController !== "undefined" ? new AbortController() : null;
      copilotAbortCtrl = reqCtrl;
      setCopilotBusyUI(true);
      stg.innerHTML = `<span style="font-size:12.5px;color:var(--muted);">正在识别意图…</span>`;

      try {
        // Step 1: Bounded 3.2s AI + Phonetic Intent Hub (`/api/voice/intent-hub`)
        if (!activeInviteToken) {
          let hubHandled = false;
          try {
            const uHub = applyWsParam(new URL("/api/voice/intent-hub", window.location.origin));
            const rH = await fetchWithTimeout(
              uHub.toString(),
              {
                method: "POST",
                headers: authHeaders({ "Content-Type": "application/json" }),
                body: JSON.stringify({
                  text: q,
                  unit_id: state.unitId || "8-1",
                  tenant_token: activeTenantToken || "",
                }),
              },
              3200,
              reqCtrl ? reqCtrl.signal : null
            );
            if (mySeq !== copilotInFlightSeq) return;
            if (rH.ok) {
              const dH = await rH.json();
              if (mySeq !== copilotInFlightSeq) return;
              if (dH.ok && dH.intent === "greeting_check") {
                const gTxt = dH.reply_text || "我在呢！请直接说出目的地或来访车牌。";
                stg.innerHTML = `<p class="vg-copilot-ans-body" style="margin:0;">${escHtmlAd(gTxt)}</p>`;
                speakText(gTxt);
                return;
              }
              if (dH.ok && dH.intent === "today_brief") {
                const dT = await fetchAndRenderTodayBriefing(false, true);
                if (mySeq !== copilotInFlightSeq) return;
                const txt = dT?.summary_lead || "今日车位与通行正常。";
                stg.innerHTML = `<p class="vg-copilot-ans-body" style="margin:0;">${escHtmlAd(txt)}</p>
                  <div style="display:flex;gap:8px;"><button type="button" class="vg-today-mini-btn" id="vgCpOpenToday2">查看详情 ›</button></div>`;
                el("vgCpOpenToday2")?.addEventListener("click", () => {
                  closeCopilotSheet();
                  switchPage("today");
                });
                speakText(txt);
                return;
              }
              if (dH.ok && (dH.intent === "arrange_visitor" || dH.intent === "arrange_courier")) {
                renderInteractivePlateEditor(dH);
                const spokenHint = dH.province_missing
                  ? "已识别来访车牌后几位，请点选第一格补全省份简称后生成通行码"
                  : dH.plate
                  ? `已识别访客车牌 ${dH.plate}，请核对后生成通行码`
                  : "已为您打开来访通行卡，可点选车牌或直接生成通行码";
                speakText(spokenHint);
                return;
              }
              hubHandled = true;
            }
          } catch (_hubErr) {
            if (mySeq !== copilotInFlightSeq || (reqCtrl && reqCtrl.signal.aborted)) return;
          }

          // Instant 0ms Local Fallback if `/api/voice/intent-hub` timed out on cellular/VPN for a visitor/plate sentence!
          if (!hubHandled) {
            const localVis = parseLocalVisitorFallback(q);
            if (localVis) {
              renderInteractivePlateEditor(localVis);
              speakText(localVis.plate ? `已识别访客车牌 ${localVis.plate}，请核对后生成通行码` : "已为您打开来访通行卡");
              return;
            }
          }
        }

        // Step 2: Bounded 5.2s Live Parking / EV / Partner / My-Passes Q&A via `/api/voice/ask`
        try {
          const myToksCp = loadMySavedPasses().map((x) => x.invite_token).filter(Boolean);
          const askU = applyWsParam(new URL("/api/voice/ask", window.location.origin));
          const rA = await fetchWithTimeout(
            askU.toString(),
            {
              method: "POST",
              headers: authHeaders({ "Content-Type": "application/json" }),
              body: JSON.stringify({
                question: q,
                unit_id: state.unitId,
                vehicle_type: state.vehicle,
                tag_filter: state.tagFilter || undefined,
                voice_lang: state.voiceLang || "zh-CN",
                my_invite_tokens: myToksCp,
              }),
            },
            5200,
            reqCtrl ? reqCtrl.signal : null
          );
          if (mySeq !== copilotInFlightSeq) return;
          const dA = await rA.json();
          if (mySeq !== copilotInFlightSeq) return;
          if (!rA.ok) {
            stg.innerHTML = `<span style="color:#dc2626;font-size:13px;">${escHtmlAd(dA.error || "提问失败")}</span>`;
            return;
          }
          const ans = dA.answer || dA.speech_text || "";
          const poiKw = String(dA.nav_poi_keyword || "").trim();
          state.latestAnswer = ans;
          stg.innerHTML = `<p class="vg-copilot-ans-body" style="margin:0;">${escHtmlAd(ans)}</p>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button type="button" class="vg-today-mini-btn" id="vgCpReplayAnsBtn">🔊 重播</button>
              ${
                poiKw
                  ? `<button type="button" class="vg-today-mini-btn" id="vgCpNavPoiBtn" style="color:var(--accent);">🧭 搜附近${escHtmlAd(
                      poiKw
                    )}</button>`
                  : `<button type="button" class="vg-today-mini-btn" id="vgCpSeeMapBtn">🗺️ 看图</button>`
              }
            </div>`;
          el("vgCpReplayAnsBtn")?.addEventListener("click", () => speakText(ans));
          el("vgCpNavPoiBtn")?.addEventListener("click", () => openNearbyPoiSearch(poiKw));
          el("vgCpSeeMapBtn")?.addEventListener("click", () => {
            closeCopilotSheet();
            switchPage("live");
            renderVoiceMapSvg();
          });
          if (dA.unit_id && dA.unit_id !== state.unitId) {
            state.unitId = dA.unit_id;
            localStorage.setItem(LS_UNIT, state.unitId);
            populateUnitDropdown(state.units, state.unitId);
            refreshBrief(false);
          }
          speakText(ans);
        } catch (_askErr) {
          if (mySeq !== copilotInFlightSeq || (reqCtrl && reqCtrl.signal.aborted)) return;
          const localVis2 = parseLocalVisitorFallback(q);
          if (localVis2) {
            renderInteractivePlateEditor(localVis2);
            return;
          }
          stg.innerHTML = `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
            <span style="color:var(--amber);font-size:13px;">当前网络响应较慢，请点右侧重试</span>
            <button type="button" class="vg-today-mini-btn" id="vgCpRetryIntentBtn">重试</button>
          </div>`;
          el("vgCpRetryIntentBtn")?.addEventListener("click", () => runCopilotIntent(q));
        }
      } finally {
        if (mySeq === copilotInFlightSeq) {
          copilotAbortCtrl = null;
          setCopilotBusyUI(false);
        }
      }
    };

    el("vgCopilotSendBtn")?.addEventListener("click", () => {
      if (copilotBusy) return;
      const v = el("vgCopilotInput")?.value?.trim() || "";
      if (v) runCopilotIntent(v);
    });
    el("vgCopilotInput")?.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        ev.preventDefault();
        if (copilotBusy) return;
        const v = el("vgCopilotInput")?.value?.trim() || "";
        if (v) runCopilotIntent(v);
      }
    });

    copilotMicCtrl = bindSiriVoicePill(
      el("vgCopilotVoiceBtn"),
      cpMicSvg,
      async (spoken) => {
        if (el("vgCopilotInput")) el("vgCopilotInput").value = spoken;
        el("vgCopilotSendBtn")?.classList.remove("hidden");
        await runCopilotIntent(spoken);
      },
      "vgCopilotInput"
    );

    // Auto-route if opened via visitor invite link (`?visit=...`), `?tenant=...`, or `?role=guard`
    if (activeTenantToken) {
      activateTenantModeIfPresent();
    }
    if (activeInviteToken) {
      switchPage("visitor");
      switchVisitorSubRole("guest");
      loadGuestInvite(activeInviteToken, true).then(() => {
        fetchAndRenderTodayBriefing(true, false);
      });
    } else if (urlParams.get("role") === "guard") {
      el("vgVisitorRoleTabs")?.classList.remove("hidden");
      switchPage("visitor");
      switchVisitorSubRole("guard");
    } else {
      setTimeout(() => fetchAndRenderTodayBriefing(true, false), 420);
    }
  }

  async function init() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    bindEvents();
    try {
      const ok = await loadGatewayStatus();
      if (ok) {
        await refreshBrief(state.autostartRequested);
      }
    } catch (_err) {
      el("vgLiveDot")?.classList.add("is-offline");
    }
    window.addEventListener("online", () => {
      state.lastBriefEtag = "";
      refreshBrief(false, true);
    });
    setInterval(() => {
      if (!document.hidden && el("vgAuthBar").classList.contains("hidden")) {
        refreshBrief(false, true);
      }
    }, 12000);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
