import datetime
import json
import os
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("PARKING_DATA_DIR") or (BASE_DIR / "data")).resolve()
if os.environ.get("IGNORE_RUNTIME_SETTINGS", "").strip().lower() not in ("1", "true", "yes"):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "parking.db"
RUNTIME_CONFIG_PATH = DATA_DIR / "runtime_config.json"

VLM_PRESETS: Dict[str, Dict[str, str]] = {
    "azure_foundry": {
        "label": "Azure AI Foundry (支持粘贴完整 Target URI 或 Endpoint)",
        "base_url": "https://<your-resource>.openai.azure.com",
        "model": "gpt-4o",
        "api_version": "2024-12-01-preview",
        "auth_mode": "auto",
    },
    "azure_ai_services": {
        "label": "Azure AI Foundry Serverless (services.ai.azure.com)",
        "base_url": "https://<your-resource>.services.ai.azure.com/models",
        "model": "Phi-4-multimodal-instruct",
        "api_version": "2024-05-01-preview",
        "auth_mode": "auto",
    },
    "openai": {
        "label": "OpenAI (gpt-4o / gpt-4.1-mini)",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "api_version": "",
        "auth_mode": "bearer",
    },
    "qwen": {
        "label": "阿里云百炼 Qwen-VL",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-vl-plus",
        "api_version": "",
        "auth_mode": "bearer",
    },
    "gemini": {
        "label": "Google Gemini Flash",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.0-flash",
        "api_version": "",
        "auth_mode": "bearer",
    },
    "ollama": {
        "label": "本地 Ollama (qwen2.5vl / llava)",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5vl:7b",
        "api_version": "",
        "auth_mode": "none",
    },
}

DEFAULT_CONFIG: Dict[str, Any] = {
    "community_name": "邻里停",
    "admin_token": os.environ.get("PARKING_ADMIN_TOKEN", ""),
    "debounce_seconds": 3.0,
    "instant_confirm_mode": False,
    "first_frame_vlm_anchor": False,
    "hybrid_vlm_confidence_threshold": 0.85,
    "dynamic_roi_enabled": True,
    "soft_lock_ttl_seconds": 40,
    "offline_timeout_seconds": 600,
    "ssim_change_threshold": 0.035,
    "cache_budget_mb": 64,
    "vlm_cache_ttl_seconds": 900,
    "standard_car_length_m": 5.2,
    "http_port": int(os.environ.get("PORT", "8790")),
    "mobile_http_host": os.environ.get("MOBILE_HOST", "0.0.0.0"),
    "mobile_http_port": int(os.environ.get("MOBILE_PORT", "18790")),
    "voice_http_host": os.environ.get("VOICE_HOST", "0.0.0.0"),
    "voice_http_port": int(os.environ.get("VOICE_PORT", "18791")),
    "ftp_port": int(os.environ.get("FTP_PORT", "2121")),
    "ftp_user": os.environ.get("FTP_USER", "camera"),
    "ftp_password": os.environ.get("FTP_PASSWORD", "parking2026"),
    "finops": {
        "daily_budget_cny": float(os.environ.get("FINOPS_DAILY_BUDGET_CNY", "5.0")),
        "per_workspace_daily_budget_cny": float(os.environ.get("FINOPS_WS_DAILY_BUDGET_CNY", "2.0")),
        "vlm_call_cost_cny": 0.035,
        "llm_call_cost_cny": 0.01,
        "asr_call_cost_cny": 0.004,
    },
    "property_notify": {
        "webhook_url": os.environ.get("PROPERTY_ALERT_WEBHOOK_URL", ""),
        "family_long_cap_per_unit": 2,
        "daily_short_cap_per_unit": 6,
        "violation_debounce_seconds": 180,
    },
    "voice_gateway": {
        "enabled": True,
        "access_token": os.environ.get("VOICE_GATEWAY_TOKEN", ""),
        "default_unit_id": os.environ.get("VOICE_DEFAULT_UNIT", "8-1"),
        "default_voice_lang": os.environ.get("VOICE_DEFAULT_LANG", "zh-CN"),
        "geo_region": os.environ.get("VOICE_GEO_REGION", "auto"),
        "enabled_voice_langs": ["zh-CN", "zh-HK", "en-US", "zh-SC", "zh-NE"],
        "default_repeat": 2,
        "public_mobile_url": os.environ.get("PUBLIC_MOBILE_URL", ""),
        "public_voice_url": os.environ.get("PUBLIC_VOICE_URL", ""),
        "icloud_shortcut_url": os.environ.get("VOICE_ICLOUD_SHORTCUT_URL", ""),
        "arrival_city": os.environ.get("VOICE_ARRIVAL_CITY", "武汉"),
        "arrival_place": os.environ.get("VOICE_ARRIVAL_PLACE", ""),
        "arrival_radius_m": int(os.environ.get("VOICE_ARRIVAL_RADIUS_M", "200")),
        "llm_qa_enabled": True,
        "asr_enabled": True,
        "asr_mode": os.environ.get("VOICE_ASR_MODE", "hybrid"),  # local_first | hybrid | cloud_first
        "asr_model": os.environ.get("AZURE_ASR_MODEL", "gpt-4o-transcribe"),
        "rate_limit_per_minute": int(os.environ.get("VOICE_RATE_LIMIT_PER_MIN", "12")),
        "daily_llm_call_limit": int(os.environ.get("VOICE_DAILY_LLM_LIMIT", "300")),
        "max_question_chars": 300,
        "weixin_enabled": os.environ.get("OPENCLAW_WEIXIN_ENABLED", "").lower() in ("1", "true", "yes"),
        "weixin_api_base": os.environ.get("OPENCLAW_WEIXIN_BASE", "https://ilinkai.weixin.qq.com"),
        "weixin_bot_token": os.environ.get("OPENCLAW_WEIXIN_TOKEN", ""),
        "weixin_account_name": "",
    },
    "vlm": {
        "mode": "hybrid",  # hybrid | always_vlm | local_only
        "preset": "azure_foundry",
        "base_url": os.environ.get("AZURE_AI_ENDPOINT", os.environ.get("VLM_BASE_URL", "")),
        "api_key": os.environ.get("AZURE_AI_API_KEY", os.environ.get("VLM_API_KEY", "")),
        "model": os.environ.get("AZURE_AI_MODEL", os.environ.get("VLM_MODEL", "gpt-4o")),
        "asr_model": os.environ.get("AZURE_ASR_MODEL", "gpt-4o-transcribe"),
        "api_version": os.environ.get("AZURE_API_VERSION", "2024-12-01-preview"),
        "auth_mode": "auto",  # auto | api-key | bearer | none
        "timeout_seconds": 6,
        "cooldown_seconds": 60,
        "endpoints": [],
    },
}


def strict_mode() -> bool:
    return os.environ.get("PARKING_STRICT_MODE") == "1"


def release_tokens() -> Tuple[str, str]:
    admin = os.environ.get("PARKING_ADMIN_TOKEN", "").strip()
    viewer = os.environ.get("VOICE_GATEWAY_TOKEN", "").strip()
    if min(len(admin), len(viewer)) < 16 or admin == viewer:
        raise ValueError("正式发布需要两个不同的管理与查看口令，每个至少 16 个字符")
    if os.environ.get("PARKING_DEMO_MODE") == "1":
        raise ValueError("正式发布不允许使用演示库")
    return admin, viewer


class ConfigManager:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._config: Dict[str, Any] = json.loads(json.dumps(DEFAULT_CONFIG))
        self._finops_state: Dict[str, Any] = {
            "date": "",
            "spent_cny": 0.0,
            "vlm_calls": 0,
            "llm_calls": 0,
            "blocked_calls": 0,
            "by_workspace": {},
        }
        self._load()
        if strict_mode():
            # The release environment owns the platform credentials, even after a volume restore.
            admin, viewer = release_tokens()
            self._config["admin_token"] = admin
            self._config["voice_gateway"]["access_token"] = viewer

    @staticmethod
    def _ignore_runtime_disk() -> bool:
        return os.environ.get("IGNORE_RUNTIME_SETTINGS", "").strip().lower() in ("1", "true", "yes")

    @staticmethod
    def _finops_ledger_path() -> Path:
        return RUNTIME_CONFIG_PATH.parent / "finops_daily_ledger.json"

    def _load(self) -> None:
        if self._ignore_runtime_disk():
            return
        if RUNTIME_CONFIG_PATH.exists():
            try:
                saved = json.loads(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))
                # Clamp legacy 86400s (24h) offline timeout back to safe 600s default
                if int(saved.get("offline_timeout_seconds", 600)) >= 86400:
                    saved["offline_timeout_seconds"] = 600
                self._deep_merge(self._config, saved)
            except Exception as exc:
                if strict_mode():
                    raise RuntimeError("无法读取正式环境运行配置，请检查挂载或恢复备份") from exc
        ledger_fp = self._finops_ledger_path()
        if ledger_fp.exists():
            try:
                saved_ledger = json.loads(ledger_fp.read_text(encoding="utf-8"))
                if isinstance(saved_ledger, dict):
                    self._finops_state.update(saved_ledger)
            except Exception:
                pass

    def _deep_merge(self, base: Dict[str, Any], updates: Dict[str, Any]) -> None:
        for k, v in updates.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                self._deep_merge(base[k], v)
            else:
                base[k] = v

    def get(self) -> Dict[str, Any]:
        with self._lock:
            return json.loads(json.dumps(self._config))

    def get_public(self) -> Dict[str, Any]:
        cfg = self.get()
        raw_adm = str(cfg.get("admin_token") or "")
        cfg["has_admin_token"] = bool(raw_adm)
        cfg["admin_token_masked"] = (
            raw_adm[:2] + "****" + raw_adm[-2:] if len(raw_adm) > 4 else ("****" if raw_adm else "")
        )
        cfg.pop("admin_token", None)

        raw_ftp_pw = str(cfg.get("ftp_password") or "")
        cfg["has_ftp_password"] = bool(raw_ftp_pw)
        cfg.pop("ftp_password", None)

        raw_key = cfg.get("vlm", {}).get("api_key", "")
        cfg["vlm"]["has_api_key"] = bool(raw_key)
        if raw_key:
            cfg["vlm"]["api_key_masked"] = (
                raw_key[:4] + "****" + raw_key[-4:] if len(raw_key) > 8 else "****"
            )
        else:
            cfg["vlm"]["api_key_masked"] = ""
        cfg["vlm"].pop("api_key", None)
        if isinstance(cfg["vlm"].get("endpoints"), list):
            masked_eps = []
            for ep in cfg["vlm"]["endpoints"]:
                if not isinstance(ep, dict):
                    continue
                ep_c = dict(ep)
                ek = str(ep_c.pop("api_key", "") or "")
                ep_c["has_api_key"] = bool(ek)
                ep_c["api_key_masked"] = (ek[:4] + "****" + ek[-4:] if len(ek) > 8 else ("****" if ek else ""))
                masked_eps.append(ep_c)
            cfg["vlm"]["endpoints"] = masked_eps
        vg = cfg.get("voice_gateway")
        if isinstance(vg, dict):
            raw_vt = str(vg.get("access_token") or "")
            vg["has_access_token"] = bool(raw_vt)
            vg["access_token_masked"] = (
                raw_vt[:2] + "****" + raw_vt[-2:] if len(raw_vt) > 4 else ("****" if raw_vt else "")
            )
            vg.pop("access_token", None)
            raw_wx = str(vg.get("weixin_bot_token") or "")
            vg["has_weixin_bot_token"] = bool(raw_wx)
            vg.pop("weixin_bot_token", None)
        cfg["finops_status"] = self.get_finops_status()
        cfg["vlm_presets"] = VLM_PRESETS
        return cfg

    @staticmethod
    def _atomic_write_json(target: Path, data: Dict[str, Any]) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_fp = target.with_suffix(target.suffix + ".tmp")
        tmp_fp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_fp, target)

    def _persist_finops_locked(self) -> None:
        if self._ignore_runtime_disk():
            return
        try:
            self._atomic_write_json(self._finops_ledger_path(), self._finops_state)
        except Exception:
            pass

    def reset_finops_ledger(self) -> None:
        with self._lock:
            self._finops_state = {
                "date": datetime.date.today().isoformat(),
                "spent_cny": 0.0,
                "vlm_calls": 0,
                "llm_calls": 0,
                "asr_calls": 0,
                "blocked_calls": 0,
                "by_workspace": {},
            }
            self._persist_finops_locked()

    def get_finops_status(self, workspace_id: str = "default") -> Dict[str, Any]:
        today = datetime.date.today().isoformat()
        with self._lock:
            if self._finops_state.get("date") != today:
                self._finops_state = {
                    "date": today,
                    "spent_cny": 0.0,
                    "vlm_calls": 0,
                    "llm_calls": 0,
                    "asr_calls": 0,
                    "blocked_calls": 0,
                    "by_workspace": {},
                }
            fin_cfg = self._config.get("finops") or {}
            budget = max(0.0, float(fin_cfg.get("daily_budget_cny", 5.0)))
            ws_budget = max(0.0, float(fin_cfg.get("per_workspace_daily_budget_cny", budget)))
            vlm_step = max(0.0, float(fin_cfg.get("vlm_call_cost_cny", 0.035)))
            spent = round(float(self._finops_state.get("spent_cny", 0.0)), 4)
            ws_key = str(workspace_id or "default")[:40]
            ws_spent = round(float((self._finops_state.get("by_workspace") or {}).get(ws_key, 0.0)), 4)
            tripped_b = self._finops_state.get("tripped_at_budget")
            is_open = bool(
                budget <= 0.0
                or (spent + vlm_step > budget + 1e-9 and spent > 0)
                or (tripped_b is not None and budget <= float(tripped_b) + 1e-9)
                or (ws_key != "default" and ws_budget > 0.0 and (ws_spent + vlm_step > ws_budget + 1e-9) and ws_spent > 0)
            )
            return {
                "date": today,
                "daily_budget_cny": budget,
                "workspace_daily_budget_cny": ws_budget,
                "spent_cny": spent,
                "workspace_spent_cny": ws_spent,
                "remaining_cny": round(max(0.0, budget - spent), 4),
                "circuit_open": is_open,
                "vlm_calls": int(self._finops_state.get("vlm_calls", 0)),
                "llm_calls": int(self._finops_state.get("llm_calls", 0)),
                "asr_calls": int(self._finops_state.get("asr_calls", 0)),
                "blocked_calls": int(self._finops_state.get("blocked_calls", 0)),
            }

    def has_finops_headroom(
        self,
        kind: str = "vlm",
        cost_cny: Optional[float] = None,
        workspace_id: str = "default",
    ) -> Tuple[bool, Dict[str, Any]]:
        """Read-only budget pre-check before network I/O so upstream 429/5xx errors never burn quota."""
        today = datetime.date.today().isoformat()
        with self._lock:
            if self._finops_state.get("date") != today:
                self.reset_finops_ledger()
            fin_cfg = self._config.get("finops") or {}
            budget = max(0.0, float(fin_cfg.get("daily_budget_cny", 5.0)))
            ws_budget = max(0.0, float(fin_cfg.get("per_workspace_daily_budget_cny", budget)))
            default_unit_cost = float(
                fin_cfg.get("asr_call_cost_cny", 0.004)
                if kind == "asr"
                else (
                    fin_cfg.get("llm_call_cost_cny", 0.01)
                    if kind == "llm"
                    else fin_cfg.get("vlm_call_cost_cny", 0.035)
                )
            )
            est_cost = max(0.0, float(cost_cny if cost_cny is not None else default_unit_cost))
            cur_spent = float(self._finops_state.get("spent_cny", 0.0))
            ws_key = str(workspace_id or "default")[:40]
            ws_spent = float((self._finops_state.get("by_workspace") or {}).get(ws_key, 0.0))
            if budget <= 0.0 or (cur_spent + est_cost > budget + 1e-9):
                return False, self.get_finops_status(workspace_id=ws_key)
            if ws_key != "default" and ws_budget > 0.0 and (ws_spent + est_cost > ws_budget + 1e-9):
                return False, self.get_finops_status(workspace_id=ws_key)
            return True, self.get_finops_status(workspace_id=ws_key)

    def check_and_consume_finops_budget(
        self,
        kind: str = "vlm",
        cost_cny: Optional[float] = None,
        workspace_id: str = "default",
    ) -> Tuple[bool, Dict[str, Any]]:
        with self._lock:
            ok_head, _ = self.has_finops_headroom(kind=kind, cost_cny=cost_cny, workspace_id=workspace_id)
            fin_cfg = self._config.get("finops") or {}
            default_unit_cost = float(
                fin_cfg.get("asr_call_cost_cny", 0.004)
                if kind == "asr"
                else (
                    fin_cfg.get("llm_call_cost_cny", 0.01)
                    if kind == "llm"
                    else fin_cfg.get("vlm_call_cost_cny", 0.035)
                )
            )
            est_cost = max(0.0, float(cost_cny if cost_cny is not None else default_unit_cost))
            ws_key = str(workspace_id or "default")[:40]
            if not ok_head:
                self._finops_state["blocked_calls"] = int(self._finops_state.get("blocked_calls", 0)) + 1
                self._finops_state["tripped_at_budget"] = float(fin_cfg.get("daily_budget_cny", 5.0))
                self._persist_finops_locked()
                st_rej = self.get_finops_status(workspace_id=ws_key)
                st_rej["circuit_open"] = True
                return False, st_rej

            cur_spent = float(self._finops_state.get("spent_cny", 0.0))
            self._finops_state["spent_cny"] = round(cur_spent + est_cost, 6)
            if kind == "llm":
                self._finops_state["llm_calls"] = int(self._finops_state.get("llm_calls", 0)) + 1
            elif kind == "asr":
                self._finops_state["asr_calls"] = int(self._finops_state.get("asr_calls", 0)) + 1
            else:
                self._finops_state["vlm_calls"] = int(self._finops_state.get("vlm_calls", 0)) + 1
            by_ws = self._finops_state.setdefault("by_workspace", {})
            by_ws[ws_key] = round(float(by_ws.get(ws_key, 0.0)) + est_cost, 6)
            self._persist_finops_locked()
            return True, self.get_finops_status(workspace_id=ws_key)

    def update(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            patch = dict(patch)
            if patch.get("clear_admin_token"):
                patch["admin_token"] = ""
                patch.pop("clear_admin_token", None)
            elif "admin_token" in patch and patch["admin_token"] == "":
                patch.pop("admin_token", None)
            if patch.get("clear_ftp_password"):
                patch["ftp_password"] = ""
                patch.pop("clear_ftp_password", None)
            elif "ftp_password" in patch and patch["ftp_password"] == "":
                patch.pop("ftp_password", None)
            if "vlm" in patch and isinstance(patch["vlm"], dict):
                vlm_patch = dict(patch["vlm"])
                # Preserve existing api_key if empty/omitted unless clear_api_key is True
                if vlm_patch.get("clear_api_key"):
                    vlm_patch["api_key"] = ""
                    vlm_patch.pop("clear_api_key", None)
                elif "api_key" in vlm_patch and vlm_patch["api_key"] == "":
                    vlm_patch.pop("api_key", None)
                if isinstance(vlm_patch.get("endpoints"), list):
                    prev_by_id = {
                        str(e.get("id")): str(e.get("api_key") or "")
                        for e in (self._config.get("vlm", {}).get("endpoints") or [])
                        if isinstance(e, dict) and e.get("id")
                    }
                    norm_eps = []
                    for ep in vlm_patch["endpoints"]:
                        if not isinstance(ep, dict):
                            continue
                        ep_c = dict(ep)
                        eid = str(ep_c.get("id") or "").strip()
                        if not str(ep_c.get("api_key") or "").strip() and eid in prev_by_id and not ep_c.get("clear_api_key"):
                            ep_c["api_key"] = prev_by_id[eid]
                        ep_c.pop("clear_api_key", None)
                        norm_eps.append(ep_c)
                    vlm_patch["endpoints"] = norm_eps
                patch["vlm"] = vlm_patch
            if "voice_gateway" in patch and isinstance(patch["voice_gateway"], dict):
                vg_patch = dict(patch["voice_gateway"])
                if vg_patch.get("clear_access_token"):
                    vg_patch["access_token"] = ""
                    vg_patch.pop("clear_access_token", None)
                elif "access_token" in vg_patch and vg_patch["access_token"] == "":
                    vg_patch.pop("access_token", None)
                if vg_patch.get("clear_weixin_bot_token"):
                    vg_patch["weixin_bot_token"] = ""
                    vg_patch.pop("clear_weixin_bot_token", None)
                elif "weixin_bot_token" in vg_patch and vg_patch["weixin_bot_token"] == "":
                    vg_patch.pop("weixin_bot_token", None)
                patch["voice_gateway"] = vg_patch
            updated = self.get()
            self._deep_merge(updated, patch)
            persisted = updated
            if strict_mode():
                gateway = updated.get("voice_gateway")
                if not isinstance(gateway, dict) or (updated.get("admin_token"), gateway.get("access_token")) != release_tokens():
                    raise ValueError("正式环境的主站口令只能通过部署环境更新")
                persisted = {**updated, "voice_gateway": dict(gateway)}
                persisted.pop("admin_token", None)
                persisted["voice_gateway"].pop("access_token", None)
            if not self._ignore_runtime_disk():
                self._atomic_write_json(RUNTIME_CONFIG_PATH, persisted)
            self._config = updated
            return self.get_public()


config_manager = ConfigManager()
