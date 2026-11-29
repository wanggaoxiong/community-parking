"""Dynamic Multi-Node Health-Routed AI & Speech (`gpt-4o-transcribe`) Mesh Router.

Implements `/prod-council` Stage 4 mandatory resilience:
- Zero-restart hot-editable multi-node pool (`vlm.endpoints`: Azure AI Foundry, OpenAI, Qwen,
  Gemini, and keyless local Ollama `auth_mode="none"`).
- Per-node circuit breaker (`60s` cooldown on `429 / 5xx / timeout`) + `0ms` zero-sleep failover
  across healthy nodes -> deterministic local OpenCV / voice template fallback.
- Hybrid cloud ASR (`gpt-4o-transcribe` / `gpt-4o-mini-transcribe` / Whisper) operating strictly
  in RAM (`0` audio bytes written to disk), compatible with both Azure AI Foundry deployments
  and OpenAI `/v1/audio/transcriptions`.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests

from app.config import config_manager
from app.security_shield import scrub_outbound_voice_pii

logger = logging.getLogger("parking.ai_mesh")

MAX_AUDIO_TRANSCRIBE_BYTES = 1536 * 1024  # 1.5 MB (~12s speech max)


def _is_blocked_imds_host(host: str) -> bool:
    h = str(host or "").strip().lower()
    if not h:
        return True
    if h in ("169.254.169.254", "100.100.100.200", "metadata.google.internal", "metadata.azure.com", "0.0.0.0"):
        return True
    return h.startswith("169.254.") or h.endswith(".internal")


def resolve_asr_transcription_target(
    node_cfg: Dict[str, Any],
    asr_model_override: str = "",
) -> Tuple[str, str, Dict[str, str], Dict[str, str]]:
    """
    Resolve `(transcription_url, model_name, primary_headers, fallback_headers)` for
    `gpt-4o-transcribe` / `gpt-4o-mini-transcribe` across Azure AI Foundry & OpenAI.
    """
    raw_base = str(node_cfg.get("asr_base_url") or node_cfg.get("base_url") or "").strip().rstrip("/")
    api_key = str(node_cfg.get("asr_api_key") or node_cfg.get("api_key") or "").strip()
    auth_mode = str(node_cfg.get("auth_mode") or "auto").strip().lower()
    api_ver = str(node_cfg.get("api_version") or "2025-03-01-preview").strip() or "2025-03-01-preview"
    asr_model = (
        str(asr_model_override or node_cfg.get("asr_model") or "gpt-4o-transcribe").strip()
        or "gpt-4o-transcribe"
    )

    if not raw_base:
        return "", asr_model, {}, {}

    lower = raw_base.lower()
    # Strip any chat/responses suffix from a pasted Target URI so the same Foundry endpoint works out-of-the-box!
    root_base = re.sub(
        r"(/openai/deployments/[^/?#]+/.*|/openai/responses.*|/openai/v1/.*|/models/chat/completions.*|/chat/completions.*)$",
        "",
        raw_base,
        flags=re.IGNORECASE,
    ).rstrip("/")

    if "/audio/transcriptions" in lower:
        resolved_url = raw_base
    elif any(h in lower for h in (".openai.azure.com", ".cognitiveservices.azure.com")):
        resolved_url = f"{root_base}/openai/deployments/{asr_model}/audio/transcriptions?api-version={api_ver}"
    elif ".services.ai.azure.com" in lower:
        resolved_url = f"{root_base}/openai/deployments/{asr_model}/audio/transcriptions?api-version={api_ver}"
    elif root_base.endswith("/v1"):
        resolved_url = f"{root_base}/audio/transcriptions"
    else:
        resolved_url = f"{root_base}/v1/audio/transcriptions"

    pri_h: Dict[str, str] = {}
    fb_h: Dict[str, str] = {}
    if api_key and auth_mode != "none":
        is_az = any(h in lower for h in (".openai.azure.com", ".cognitiveservices.azure.com", ".services.ai.azure.com"))
        if auth_mode == "api-key" or (auth_mode == "auto" and is_az and not api_key.startswith("eyJ")):
            pri_h["api-key"] = api_key
            fb_h["Authorization"] = f"Bearer {api_key}"
        else:
            pri_h["Authorization"] = f"Bearer {api_key}"
            fb_h["api-key"] = api_key

    return resolved_url, asr_model, pri_h, fb_h


class AIMeshRouter:
    """Health-routed multi-node AI & Speech failover pool with 60s circuit breakers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._circuits: Dict[str, Dict[str, Any]] = {}
        self._asr_sem = threading.BoundedSemaphore(4)
        self._llm_sem = threading.BoundedSemaphore(6)
        self._session = requests.Session()

    @staticmethod
    def _node_id(node: Dict[str, Any], idx: int) -> str:
        explicit = str(node.get("id") or "").strip()
        if explicit:
            return explicit[:48]
        host = (urlparse(str(node.get("base_url") or "")).hostname or f"node{idx}").lower()
        model = str(node.get("model") or "default").strip()
        return f"{host}:{model}"[:64]

    def resolve_candidate_nodes(
        self,
        vlm_cfg: Dict[str, Any],
        role: str = "vlm",
        now_mono: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Return ordered healthy candidate nodes, auto-hydrating legacy scalar `vlm` config."""
        now = time.monotonic() if now_mono is None else float(now_mono)
        raw_eps = vlm_cfg.get("endpoints")
        candidates: List[Dict[str, Any]] = []
        if isinstance(raw_eps, list) and raw_eps:
            for idx, ep in enumerate(raw_eps):
                if not isinstance(ep, dict) or not ep.get("enabled", True):
                    continue
                roles = ep.get("roles") or ["vlm", "llm", "asr"]
                if role not in roles:
                    continue
                merged = {
                    "preset": vlm_cfg.get("preset", "azure_foundry"),
                    "api_version": vlm_cfg.get("api_version", "2024-12-01-preview"),
                    "auth_mode": vlm_cfg.get("auth_mode", "auto"),
                    "priority": 20 + idx,
                    **ep,
                }
                if not str(merged.get("base_url") or "").strip():
                    continue
                merged["_mesh_id"] = self._node_id(merged, idx)
                candidates.append(merged)

        # Always include scalar primary `vlm` if configured and not already in `endpoints`
        scalar_base = str(vlm_cfg.get("base_url") or "").strip()
        if scalar_base:
            scalar_node = {
                **vlm_cfg,
                "priority": int(vlm_cfg.get("priority") or 10),
            }
            sid = self._node_id(scalar_node, 0)
            if not any(c.get("_mesh_id") == sid for c in candidates):
                scalar_node["_mesh_id"] = sid
                candidates.insert(0, scalar_node)

        healthy: List[Tuple[int, float, Dict[str, Any]]] = []
        with self._lock:
            for node in candidates:
                nid = node["_mesh_id"]
                st = self._circuits.get(nid)
                if st and now < float(st.get("cooldown_until", 0.0)):
                    continue
                prio = int(node.get("priority") or 10)
                ewma = float(st.get("ewma_ms", 500.0)) if st else 500.0
                healthy.append((prio, ewma, node))

        healthy.sort(key=lambda item: (item[0], item[1]))
        return [item[2] for item in healthy]

    def mark_node_success(self, mesh_id: str, latency_ms: float) -> None:
        with self._lock:
            prev = self._circuits.get(mesh_id) or {}
            prev_ewma = float(prev.get("ewma_ms", latency_ms))
            self._circuits[mesh_id] = {
                "state": "CLOSED",
                "failures": 0,
                "cooldown_until": 0.0,
                "ewma_ms": round(prev_ewma * 0.7 + float(latency_ms) * 0.3, 1),
                "last_ok_at": time.time(),
            }

    def mark_node_failure(
        self,
        mesh_id: str,
        reason: str,
        cooldown_sec: float = 60.0,
        now_mono: Optional[float] = None,
    ) -> None:
        now = time.monotonic() if now_mono is None else float(now_mono)
        with self._lock:
            prev = self._circuits.get(mesh_id) or {}
            fails = int(prev.get("failures", 0)) + 1
            self._circuits[mesh_id] = {
                "state": "OPEN",
                "failures": fails,
                "cooldown_until": now + max(5.0, float(cooldown_sec)),
                "ewma_ms": float(prev.get("ewma_ms", 2500.0)),
                "last_error": str(reason or "")[:160],
                "last_fail_at": time.time(),
            }

    def get_mesh_status(self) -> Dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            nodes = {}
            for nid, st in self._circuits.items():
                rem = max(0.0, float(st.get("cooldown_until", 0.0)) - now)
                nodes[nid] = {
                    "state": "OPEN" if rem > 0 else "CLOSED",
                    "cooldown_remaining_sec": round(rem, 1),
                    "failures": int(st.get("failures", 0)),
                    "ewma_ms": float(st.get("ewma_ms", 0.0)),
                    "last_error": st.get("last_error", ""),
                }
            return {"nodes": nodes}

    def reset_circuits(self) -> None:
        with self._lock:
            self._circuits.clear()

    def transcribe_audio_ram(
        self,
        audio_bytes: bytes,
        mime_type: str = "audio/webm",
        language_hint: str = "zh",
        vlm_cfg: Optional[Dict[str, Any]] = None,
        asr_model: str = "",
        workspace_id: str = "default",
        telemetry_store: Optional[Any] = None,
        post_fn: Optional[Callable[..., Any]] = None,
    ) -> Dict[str, Any]:
        """
        Transcribe short in-cabin voice audio in RAM using `gpt-4o-transcribe` across
        configured AI Mesh nodes (`0` bytes written to disk), with PII scrubbing & FinOps guard.
        """
        t0 = time.perf_counter()
        if not audio_bytes:
            return {"ok": False, "error": "未检测到有效语音音频数据"}
        if len(audio_bytes) > MAX_AUDIO_TRANSCRIBE_BYTES:
            return {"ok": False, "error": "单次语音时长超限（请控制在 10 秒以内简短提问）"}

        cfg = config_manager.get()
        eff_vlm = dict(vlm_cfg or cfg.get("vlm") or {})
        vg_cfg = cfg.get("voice_gateway") or {}
        eff_asr_model = str(asr_model or vg_cfg.get("asr_model") or eff_vlm.get("asr_model") or "gpt-4o-transcribe").strip()
        cooldown_s = float(eff_vlm.get("cooldown_seconds") or 60.0)

        nodes = self.resolve_candidate_nodes(eff_vlm, role="asr")
        if not nodes:
            nodes = self.resolve_candidate_nodes(eff_vlm, role="llm")
        if not nodes:
            return {
                "ok": False,
                "error": "尚未配置模型端 Endpoint（请在 :8790 配置 Azure AI Foundry / OpenAI 后启用 gpt-4o-transcribe）",
            }

        ext = "wav" if "wav" in mime_type.lower() else ("mp4" if "mp4" in mime_type.lower() or "m4a" in mime_type.lower() else "webm")
        clean_lang = "en" if str(language_hint or "").lower().startswith("en") else "zh"
        http_post = post_fn or requests.post
        last_err = "所有语音识别节点暂不可用"

        if not self._asr_sem.acquire(timeout=0.25):
            return {"ok": False, "error": "语音识别通道繁忙，请稍候重试"}

        try:
            for node in nodes[:3]:
                nid = node["_mesh_id"]
                url, model_used, pri_h, fb_h = resolve_asr_transcription_target(node, eff_asr_model)
                parsed = urlparse(url)
                host = (parsed.hostname or "").lower()
                if (parsed.scheme or "").lower() not in ("http", "https") or _is_blocked_imds_host(host):
                    last_err = "安全拦截：非法的语音模型服务地址"
                    continue

                auth_mode = str(node.get("auth_mode") or "auto").lower()
                is_loopback = host in ("127.0.0.1", "localhost", "::1")
                if auth_mode != "none" and not is_loopback and not (pri_h or fb_h):
                    last_err = "未填写模型 API Key"
                    continue

                if not is_loopback:
                    has_budget, fin_st = config_manager.has_finops_headroom("asr", workspace_id=workspace_id)
                    if not has_budget:
                        return {
                            "ok": False,
                            "error": f"本小区今日 AI 语音算力预算已达上限 (¥{fin_st['daily_budget_cny']:.2f})",
                        }

                files_payload = {"file": (f"voice.{ext}", audio_bytes, mime_type or "audio/webm")}
                form_data = {
                    "model": model_used,
                    "language": clean_lang,
                    "prompt": "小区停车寻位、楼栋单元门、新能源充电桩、剩余空车位查询",
                }
                node_t0 = time.perf_counter()
                try:
                    resp = http_post(url, headers=pri_h, files=files_payload, data=form_data, timeout=(1.5, 5.5))
                    if resp.status_code == 401 and fb_h and fb_h != pri_h:
                        resp = http_post(url, headers=fb_h, files=files_payload, data=form_data, timeout=(1.5, 5.5))

                    lat_ms = (time.perf_counter() - node_t0) * 1000.0
                    if resp.status_code in (429, 500, 502, 503, 504):
                        self.mark_node_failure(nid, f"HTTP {resp.status_code}", cooldown_sec=cooldown_s)
                        last_err = f"节点 {nid} 繁忙 (HTTP {resp.status_code})"
                        continue
                    if not (200 <= resp.status_code < 300):
                        last_err = f"HTTP {resp.status_code}: {resp.text[:140]}"
                        continue

                    body = resp.json() if hasattr(resp, "json") else {}
                    raw_text = str(body.get("text") or "").strip()
                    self.mark_node_success(nid, lat_ms)

                    # Commit FinOps budget ONLY after 200 OK!
                    est_audio_sec = max(1, min(12, int(round(len(audio_bytes) / 16000.0)) or 3))
                    if not is_loopback:
                        config_manager.check_and_consume_finops_budget(
                            "asr",
                            cost_cny=round(est_audio_sec * 0.0008, 4),
                            workspace_id=workspace_id,
                        )
                    if telemetry_store is not None:
                        try:
                            telemetry_store.record_ai_cost(
                                feature_key="voice_asr_transcribe",
                                model_name=model_used,
                                prompt_tokens=est_audio_sec * 25,
                                cached_tokens=0,
                                completion_tokens=max(1, len(raw_text)),
                                provider="azure_foundry_asr",
                            )
                        except Exception:
                            pass

                    scrubbed_txt, pii_cnt = scrub_outbound_voice_pii(raw_text)
                    return {
                        "ok": True,
                        "text": scrubbed_txt,
                        "pii_redacted": pii_cnt,
                        "model": model_used,
                        "node_id": nid,
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                    }
                except Exception as exc:
                    self.mark_node_failure(nid, str(exc), cooldown_sec=cooldown_s)
                    last_err = str(exc)[:140]
                    continue
        finally:
            self._asr_sem.release()

        return {
            "ok": False,
            "error": last_err,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        }


ai_mesh = AIMeshRouter()
