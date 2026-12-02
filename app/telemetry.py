"""Split Sidecar SQLite Telemetry, 4-Layer FinOps Cost Ledger & Property Governance Flywheel.

Physically isolates high-frequency observability, 0.0001-CNY AI token accounting, saved-seconds ROI,
and offline property clearance tickets (`governance_tickets`) into `telemetry.db` so public/telemetry
writes NEVER contend with `parking.db` OLTP spot state transitions.
"""

from __future__ import annotations

import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sqlite3
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple


# Model unit pricing in CNY per 1M tokens (conservative production estimates; cached input = 10% rate)
MODEL_PRICING_CNY_PER_1M: Dict[str, Dict[str, Decimal]] = {
    "gpt-4o": {"input": Decimal("18.00"), "output": Decimal("72.00")},
    "gpt-4o-mini": {"input": Decimal("1.10"), "output": Decimal("4.40")},
    "gpt-4.1-mini": {"input": Decimal("2.90"), "output": Decimal("11.60")},
    "qwen-vl-plus": {"input": Decimal("1.60"), "output": Decimal("4.80")},
    "gemini-2.0-flash": {"input": Decimal("0.75"), "output": Decimal("3.00")},
    "default": {"input": Decimal("10.00"), "output": Decimal("36.00")},
}


def estimate_llm_call_cost_cny(
    model_name: str,
    prompt_tokens: int,
    cached_tokens: int = 0,
    completion_tokens: int = 0,
) -> Decimal:
    """Compute exact CNY cost quantized to 0.0001 yuan, applying 90% discount to cached prompt tokens."""
    m_low = str(model_name or "").strip().lower()
    rates = MODEL_PRICING_CNY_PER_1M["default"]
    for key, val in MODEL_PRICING_CNY_PER_1M.items():
        if key != "default" and key in m_low:
            rates = val
            break
    p_tok = max(0, int(prompt_tokens or 0))
    c_tok = max(0, min(p_tok, int(cached_tokens or 0)))
    uncached_tok = max(0, p_tok - c_tok)
    out_tok = max(0, int(completion_tokens or 0))

    in_cost = (Decimal(uncached_tok) * rates["input"] + Decimal(c_tok) * rates["input"] * Decimal("0.10")) / Decimal(1_000_000)
    out_cost = (Decimal(out_tok) * rates["output"]) / Decimal(1_000_000)
    return (in_cost + out_cost).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def extract_token_usage_from_response(data: Any) -> Dict[str, int]:
    """Normalize token usage across OpenAI/Azure Chat Completions and Responses APIs."""
    if not isinstance(data, dict):
        return {"prompt_tokens": 0, "cached_tokens": 0, "completion_tokens": 0}
    usage = data.get("usage")
    if not isinstance(usage, dict):
        return {"prompt_tokens": 0, "cached_tokens": 0, "completion_tokens": 0}

    prompt_tok = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    comp_tok = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details") or {}
    cached_tok = int(details.get("cached_tokens") or usage.get("cached_tokens") or 0) if isinstance(details, dict) else 0
    return {
        "prompt_tokens": max(0, prompt_tok),
        "cached_tokens": max(0, min(prompt_tok, cached_tok)),
        "completion_tokens": max(0, comp_tok),
    }


class SplitTelemetryStore:
    """Sidecar SQLite store (`telemetry.db`) for 4-Layer Telemetry, FinOps Ledger & Governance Tickets."""

    def __init__(self, db_path: str | Path, workspace_id_getter: Optional[Any] = None) -> None:
        self.db_path = str(db_path)
        self._ws_id_getter = workspace_id_getter
        self._lock = threading.RLock()
        self._conn_lock = threading.Lock()
        self._tls = threading.local()
        self._conn_gen = 0
        self._all_conns: set[sqlite3.Connection] = set()
        self._write_ops_since_gc = 0
        self._init_schema()

    def _ws_id(self) -> str:
        if callable(self._ws_id_getter):
            return str(self._ws_id_getter() or "default")
        return "default"

    def _connect(self) -> sqlite3.Connection:
        cached = getattr(self._tls, "conn_pair", None)
        if cached is not None and cached[0] == self._conn_gen:
            return cached[1]
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=5.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        self._tls.conn_pair = (self._conn_gen, conn)
        with self._conn_lock:
            self._all_conns.add(conn)
        return conn

    def close(self) -> None:
        with self._conn_lock:
            self._conn_gen += 1
            conns = list(self._all_conns)
            self._all_conns.clear()
        for c in conns:
            try:
                c.close()
            except Exception:
                pass

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def checkpoint_wal(self, mode: str = "TRUNCATE") -> None:
        clean_m = mode if mode in ("PASSIVE", "FULL", "RESTART", "TRUNCATE") else "TRUNCATE"
        with self._lock:
            if clean_m == "TRUNCATE":
                self.close()
            with self._connect() as conn:
                conn.execute(f"PRAGMA wal_checkpoint({clean_m})")

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS telemetry_business_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    workspace_id TEXT NOT NULL DEFAULT 'default',
                    actor_role TEXT NOT NULL DEFAULT 'consumer_c',
                    actor_id TEXT NOT NULL DEFAULT '',
                    event_name TEXT NOT NULL,
                    entity_id TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS telemetry_ops_reach (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workspace_id TEXT NOT NULL DEFAULT 'default',
                    channel TEXT NOT NULL,
                    template_key TEXT NOT NULL DEFAULT '',
                    sent_at REAL NOT NULL,
                    acted_at REAL,
                    saved_seconds_est INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS telemetry_system_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    workspace_id TEXT NOT NULL DEFAULT 'default',
                    endpoint TEXT NOT NULL,
                    status_code INTEGER NOT NULL DEFAULT 200,
                    latency_ms REAL NOT NULL DEFAULT 0.0,
                    engine_tier TEXT NOT NULL DEFAULT 'L2_rule',
                    error_code TEXT NOT NULL DEFAULT '',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS finops_cost_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    workspace_id TEXT NOT NULL DEFAULT 'default',
                    feature_key TEXT NOT NULL,
                    provider TEXT NOT NULL DEFAULT 'azure_foundry_llm',
                    model_or_sku TEXT NOT NULL DEFAULT '',
                    prompt_tokens INTEGER NOT NULL DEFAULT 0,
                    cached_tokens INTEGER NOT NULL DEFAULT 0,
                    completion_tokens INTEGER NOT NULL DEFAULT 0,
                    estimated_cost_milli_fen INTEGER NOT NULL DEFAULT 0,
                    estimated_cost_cny TEXT NOT NULL DEFAULT '0.0000',
                    is_revenue_backed INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS governance_tickets (
                    ticket_id TEXT PRIMARY KEY,
                    workspace_id TEXT NOT NULL DEFAULT 'default',
                    ticket_type TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    zone_id TEXT NOT NULL DEFAULT '',
                    summary TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    first_detected_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    resolved_at REAL,
                    resolution_note TEXT NOT NULL DEFAULT ''
                );

                CREATE INDEX IF NOT EXISTS idx_tel_biz_ws_ts ON telemetry_business_events (workspace_id, created_at);
                CREATE INDEX IF NOT EXISTS idx_tel_reach_ws_ts ON telemetry_ops_reach (workspace_id, sent_at);
                CREATE INDEX IF NOT EXISTS idx_tel_sys_ws_ts ON telemetry_system_logs (workspace_id, created_at);
                CREATE INDEX IF NOT EXISTS idx_finops_ws_ts ON finops_cost_ledger (workspace_id, created_at);
                """
            )

    def maybe_run_ttl_gc(self, now_ts: Optional[float] = None) -> None:
        with self._lock:
            self._write_ops_since_gc += 1
            if self._write_ops_since_gc < 500:
                return
            self._write_ops_since_gc = 0
            now = float(now_ts if now_ts is not None else time.time())
            with self._connect() as conn:
                conn.execute("DELETE FROM telemetry_system_logs WHERE created_at < ?", (now - 14 * 86400.0,))
                conn.execute("DELETE FROM telemetry_business_events WHERE created_at < ?", (now - 90 * 86400.0,))
                conn.execute("DELETE FROM telemetry_ops_reach WHERE sent_at < ?", (now - 90 * 86400.0,))
                conn.execute("DELETE FROM governance_tickets WHERE status = 'resolved' AND resolved_at < ?", (now - 30 * 86400.0,))

    # ------------------------------------------------------------------
    # Layer 1-4 Recording APIs
    # ------------------------------------------------------------------

    def record_business_event(
        self,
        event_name: str,
        actor_role: str = "consumer_c",
        actor_id: str = "",
        entity_id: str = "",
        trace_id: str = "",
        saved_seconds_est: int = 0,
        reach_channel: str = "",
    ) -> str:
        tid = trace_id or uuid.uuid4().hex[:12]
        now = time.time()
        ws = self._ws_id()
        try:
            with self._lock, self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO telemetry_business_events
                    (trace_id, workspace_id, actor_role, actor_id, event_name, entity_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (tid, ws, actor_role[:24], str(actor_id or "")[:64], event_name[:48], str(entity_id or "")[:48], now),
                )
                if saved_seconds_est > 0 or reach_channel:
                    conn.execute(
                        """
                        INSERT INTO telemetry_ops_reach
                        (workspace_id, channel, template_key, sent_at, acted_at, saved_seconds_est)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (ws, (reach_channel or event_name)[:32], event_name[:48], now, now, max(0, int(saved_seconds_est))),
                    )
        except Exception:
            pass
        return tid

    def record_system_log(
        self,
        endpoint: str,
        latency_ms: float = 0.0,
        engine_tier: str = "L2_rule",
        status_code: int = 200,
        error_code: str = "",
        trace_id: str = "",
    ) -> None:
        tid = trace_id or uuid.uuid4().hex[:12]
        now = time.time()
        try:
            with self._lock, self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO telemetry_system_logs
                    (trace_id, workspace_id, endpoint, status_code, latency_ms, engine_tier, error_code, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        tid,
                        self._ws_id(),
                        endpoint[:80],
                        int(status_code),
                        round(float(latency_ms or 0.0), 2),
                        engine_tier[:24],
                        str(error_code or "")[:64],
                        now,
                    ),
                )
        except Exception:
            pass

    def record_ai_cost(
        self,
        feature_key: str,
        model_name: str,
        prompt_tokens: int = 0,
        cached_tokens: int = 0,
        completion_tokens: int = 0,
        provider: str = "azure_foundry_llm",
        is_revenue_backed: bool = False,
        trace_id: str = "",
    ) -> Dict[str, Any]:
        tid = trace_id or uuid.uuid4().hex[:12]
        cost_dec = estimate_llm_call_cost_cny(
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            cached_tokens=cached_tokens,
            completion_tokens=completion_tokens,
        )
        # Store exact 0.0001 CNY integer units (1 yuan = 10,000 units) to eliminate float drift!
        cost_units_1e4 = int((cost_dec * Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        cost_str = f"{cost_dec:.4f}"
        now = time.time()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO finops_cost_ledger (
                    trace_id, workspace_id, feature_key, provider, model_or_sku,
                    prompt_tokens, cached_tokens, completion_tokens,
                    estimated_cost_milli_fen, estimated_cost_cny, is_revenue_backed, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tid,
                    self._ws_id(),
                    feature_key[:40],
                    provider[:32],
                    str(model_name or "unknown")[:48],
                    max(0, int(prompt_tokens)),
                    max(0, int(cached_tokens)),
                    max(0, int(completion_tokens)),
                    cost_units_1e4,
                    cost_str,
                    1 if is_revenue_backed else 0,
                    now,
                ),
            )
        return {
            "trace_id": tid,
            "estimated_cost_cny": float(cost_dec),
            "estimated_cost_cny_str": cost_str,
            "prompt_tokens": int(prompt_tokens),
            "cached_tokens": int(cached_tokens),
            "completion_tokens": int(completion_tokens),
        }

    # ------------------------------------------------------------------
    # Offline Property Manager Clearance & Camera Health Flywheel
    # ------------------------------------------------------------------

    def sync_governance_tickets(
        self,
        spots: List[Dict[str, Any]],
        cameras: List[Dict[str, Any]],
        blocked_threshold_sec: float = 900.0,
        violation_threshold_sec: Optional[float] = None,
        now_ts: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Quietly escalate:
        1) Sustained BLOCKED spots (cones/locks >= 15 min)
        2) Sustained `no_parking_zone` illegal parking (>= 3 min)
        3) Sustained `multi_stall_straddle` cross-line parking (>= 3 min, ignoring maneuvering)
        4) Drifted cameras
        into property manager action tickets + optional webhook push without public shaming.
        """
        from app.config import config_manager
        from app.visitor_pass import dispatch_property_alert_webhook

        now = float(now_ts if now_ts is not None else time.time())
        cfg_pn = (config_manager.get().get("property_notify") or {})
        vio_thr = float(
            violation_threshold_sec
            if violation_threshold_sec is not None
            else cfg_pn.get("violation_debounce_seconds", 180.0)
        )
        webhook_url = str(cfg_pn.get("webhook_url") or "").strip()
        ws = self._ws_id()
        active_ticket_ids: set[str] = set()
        newly_opened_alerts: List[Tuple[str, List[str]]] = []

        with self._lock, self._connect() as conn:
            existing_open = {
                r["ticket_id"]
                for r in conn.execute(
                    "SELECT ticket_id FROM governance_tickets WHERE workspace_id = ? AND status = 'open'",
                    (ws,),
                ).fetchall()
            }

            for sp in spots or []:
                sid = str(sp.get("spot_id") or "").strip()
                if not sid or str(sp.get("camera_id") or "UNASSIGNED") == "UNASSIGNED":
                    continue
                st = str(sp.get("status") or "").upper()
                sp_type = str(sp.get("spot_type") or "standard")
                changed_at = float(sp.get("last_changed_at") or now)
                dwell_sec = max(0.0, now - changed_at)
                loc_lbl = f"{sp.get('group_name') or sp.get('zone_id')} #{sp.get('label')}"
                reason_blob = f"{sp.get('last_reason') or ''} {sp.get('action_hint') or ''}"

                # 1) Non-parking / Fire-lane Zone Violation (`spot_type == 'no_parking_zone'`)
                if sp_type == "no_parking_zone":
                    if st in ("OCCUPIED", "BLOCKED") and dwell_sec >= vio_thr:
                        tid_np = f"GOV_NOPARK_{sid}"
                        active_ticket_ids.add(tid_np)
                        summary_np = f"🚨 非停车区/消防通道违停：{loc_lbl} 已违停驻留 {max(1, int(dwell_sec // 60))} 分钟，请立即前往劝离"
                        conn.execute(
                            """
                            INSERT INTO governance_tickets
                            (ticket_id, workspace_id, ticket_type, target_id, zone_id, summary, status, first_detected_at, updated_at)
                            VALUES (?, ?, 'no_parking_violation', ?, ?, ?, 'open', ?, ?)
                            ON CONFLICT(ticket_id) DO UPDATE SET
                                summary = excluded.summary, status = 'open', updated_at = excluded.updated_at, resolved_at = NULL
                            """,
                            (tid_np, ws, sid, str(sp.get("zone_id") or ""), summary_np, changed_at, now),
                        )
                        if tid_np not in existing_open:
                            newly_opened_alerts.append(("非停车区违停告警", [summary_np]))
                    continue

                # 2) Multi-Stall Straddle (`一车跨占多位`, after >=180s stationary debounce)
                is_maneuvering = "maneuver" in reason_blob.lower() or "揉库" in reason_blob or "倒库" in reason_blob
                is_straddle = ("跨线" in reason_blob or "占多位" in reason_blob or "cross_line" in reason_blob.lower())
                if st == "OCCUPIED" and is_straddle and (not is_maneuvering) and dwell_sec >= vio_thr:
                    tid_st = f"GOV_STRADDLE_{sid}"
                    active_ticket_ids.add(tid_st)
                    summary_st = f"⚠️ 停车不规范（一车占多位）：{loc_lbl} 持续跨线占格 {max(1, int(dwell_sec // 60))} 分钟，建议巡检引导"
                    conn.execute(
                        """
                        INSERT INTO governance_tickets
                        (ticket_id, workspace_id, ticket_type, target_id, zone_id, summary, status, first_detected_at, updated_at)
                        VALUES (?, ?, 'multi_stall_straddle', ?, ?, ?, 'open', ?, ?)
                        ON CONFLICT(ticket_id) DO UPDATE SET
                            summary = excluded.summary, status = 'open', updated_at = excluded.updated_at, resolved_at = NULL
                        """,
                        (tid_st, ws, sid, str(sp.get("zone_id") or ""), summary_st, changed_at, now),
                    )
                    if tid_st not in existing_open:
                        newly_opened_alerts.append(("停车不规范巡检提醒", [summary_st]))

                # 3) Sustained E-Bike / Non-Motorized or Cone/Lock Occupation (`ebike_occupying_stall` / `spot_blocked`)
                is_ebike = any(k in reason_blob.lower() for k in ("电瓶车", "电动车", "ebike", "scooter", "三轮", "摩托"))
                if is_ebike and dwell_sec >= min(600.0, blocked_threshold_sec):
                    tid_eb = f"GOV_EBIKE_{sid}"
                    active_ticket_ids.add(tid_eb)
                    summary_eb = f"🛵 电瓶车/非机动车占机动车位：{loc_lbl} 滞留超 {max(1, int(dwell_sec // 60))} 分钟，请管家挪至非机动车区释放车位"
                    conn.execute(
                        """
                        INSERT INTO governance_tickets
                        (ticket_id, workspace_id, ticket_type, target_id, zone_id, summary, status, first_detected_at, updated_at)
                        VALUES (?, ?, 'ebike_occupying_stall', ?, ?, ?, 'open', ?, ?)
                        ON CONFLICT(ticket_id) DO UPDATE SET
                            summary = excluded.summary, status = 'open', updated_at = excluded.updated_at, resolved_at = NULL
                        """,
                        (tid_eb, ws, sid, str(sp.get("zone_id") or ""), summary_eb, changed_at, now),
                    )
                    if tid_eb not in existing_open:
                        newly_opened_alerts.append(("非机动车占车位提醒", [summary_eb]))

                tid = f"GOV_BLOCKED_{sid}"
                if st == "BLOCKED" and (not is_ebike) and dwell_sec >= blocked_threshold_sec:
                    active_ticket_ids.add(tid)
                    summary = f"车位 {loc_lbl} 疑似锥桶/地锁/异物占道超 {int(dwell_sec // 60)} 分钟，请管家顺路核查清理"
                    conn.execute(
                        """
                        INSERT INTO governance_tickets
                        (ticket_id, workspace_id, ticket_type, target_id, zone_id, summary, status, first_detected_at, updated_at)
                        VALUES (?, ?, 'spot_blocked', ?, ?, ?, 'open', ?, ?)
                        ON CONFLICT(ticket_id) DO UPDATE SET
                            summary = excluded.summary,
                            status = 'open',
                            updated_at = excluded.updated_at,
                            resolved_at = NULL
                        """,
                        (tid, ws, sid, str(sp.get("zone_id") or ""), summary, changed_at, now),
                    )

            for cam in cameras or []:
                cid = str(cam.get("camera_id") or "").strip()
                if not cid:
                    continue
                health_st = str((cam.get("calib_health") or {}).get("status") or "").lower()
                if health_st == "drifted":
                    tid_c = f"GOV_DRIFT_{cid}"
                    active_ticket_ids.add(tid_c)
                    summary_c = f"机位「{cam.get('name') or cid}」检测到支架/视角偏移，已自动熔断防误报，请联系志愿者/物业扶正复核"
                    conn.execute(
                        """
                        INSERT INTO governance_tickets
                        (ticket_id, workspace_id, ticket_type, target_id, zone_id, summary, status, first_detected_at, updated_at)
                        VALUES (?, ?, 'camera_drifted', ?, ?, ?, 'open', ?, ?)
                        ON CONFLICT(ticket_id) DO UPDATE SET
                            summary = excluded.summary,
                            status = 'open',
                            updated_at = excluded.updated_at,
                            resolved_at = NULL
                        """,
                        (tid_c, ws, cid, str(cam.get("zone_id") or ""), summary_c, now, now),
                    )

            # Auto-resolve camera-driven tickets whose underlying condition has cleared naturally
            open_rows = conn.execute(
                "SELECT ticket_id FROM governance_tickets WHERE workspace_id = ? AND status = 'open'",
                (ws,),
            ).fetchall()
            for r in open_rows:
                tid_open = str(r["ticket_id"])
                if tid_open.startswith(("GOV_MANUAL_", "GOV_FALSE_FREE_")):
                    continue
                if tid_open not in active_ticket_ids:
                    conn.execute(
                        """
                        UPDATE governance_tickets
                        SET status = 'resolved', resolved_at = ?, resolution_note = '视觉巡检确认已自动恢复'
                        WHERE ticket_id = ?
                        """,
                        (now, tid_open),
                    )

        if webhook_url and newly_opened_alerts:
            for ttl, lns in newly_opened_alerts[:3]:
                threading.Thread(
                    target=dispatch_property_alert_webhook,
                    args=(webhook_url, ttl, lns),
                    daemon=True,
                ).start()

        return self.list_governance_tickets(only_open=True)

    def create_manual_inspection_ticket(
        self,
        ticket_type: str,
        zone_id: str,
        summary: str,
        target_id: str = "",
    ) -> Dict[str, Any]:
        """Create a guard-reported violation ticket (`no_parking_violation` | `multi_stall_straddle`) and notify property."""
        from app.config import config_manager
        from app.visitor_pass import dispatch_property_alert_webhook

        now = time.time()
        ws = self._ws_id()
        tid = f"GOV_MANUAL_{uuid.uuid4().hex[:8].upper()}"
        clean_type = ticket_type if ticket_type in ("no_parking_violation", "multi_stall_straddle", "spot_blocked") else "no_parking_violation"
        clean_sum = str(summary or "巡逻上报违停待处置").strip()[:180]
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO governance_tickets
                (ticket_id, workspace_id, ticket_type, target_id, zone_id, summary, status, first_detected_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?)
                """,
                (tid, ws, clean_type, str(target_id or "")[:40], str(zone_id or "")[:40], clean_sum, now, now),
            )
            row = dict(conn.execute("SELECT * FROM governance_tickets WHERE ticket_id = ?", (tid,)).fetchone())

        webhook_url = str((config_manager.get().get("property_notify") or {}).get("webhook_url") or "").strip()
        if webhook_url:
            threading.Thread(
                target=dispatch_property_alert_webhook,
                args=(webhook_url, "物业巡检违停上报", [clean_sum]),
                daemon=True,
            ).start()
        return row

    def list_governance_tickets(self, only_open: bool = False) -> List[Dict[str, Any]]:
        ws = self._ws_id()
        sql = "SELECT * FROM governance_tickets WHERE workspace_id = ?"
        if only_open:
            sql += " AND status = 'open'"
        sql += " ORDER BY status ASC, updated_at DESC LIMIT 50"
        with self._lock, self._connect() as conn:
            return [dict(r) for r in conn.execute(sql, (ws,)).fetchall()]

    def resolve_governance_ticket(
        self,
        ticket_id: str,
        note: str = "物业管家现场清障恢复",
        core_db: Optional[Any] = None,
    ) -> Optional[Dict[str, Any]]:
        tid = str(ticket_id or "").strip()
        if not tid:
            return None
        now = time.time()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM governance_tickets WHERE ticket_id = ?", (tid,)
            ).fetchone()
            if not row:
                return None
            ticket_info = dict(row)

        # Update `core_db` FIRST so concurrent `sync_governance_tickets` never resurrects a resolved ticket!
        if core_db is not None:
            t_type = str(ticket_info.get("ticket_type") or "")
            target_id = str(ticket_info.get("target_id") or "")
            if t_type == "spot_blocked" and target_id:
                sp = next((s for s in (core_db.list_spots() or []) if s.get("spot_id") == target_id), None)
                if sp:
                    core_db.update_spot_state(
                        target_id,
                        {
                            "status": "FREE",
                            "free_units": max(1, int(sp.get("capacity") or 1)),
                            "occupied_units": 0,
                            "obstacle_type": "none",
                            "action_hint": "",
                            "pending_status": None,
                            "pending_free_units": None,
                            "pending_since": None,
                            "last_reason": "物业管家清障完成，恢复空闲可停",
                            "last_changed_at": now,
                            "last_seen_at": now,
                        },
                    )
            elif t_type == "camera_drifted" and target_id and hasattr(core_db, "save_camera_calib_health"):
                core_db.save_camera_calib_health(
                    target_id,
                    {
                        "status": "OK",
                        "checked_at": now,
                        "note": "物业巡检已扶正复核",
                    },
                )

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE governance_tickets
                SET status = 'resolved', resolved_at = ?, updated_at = ?, resolution_note = ?
                WHERE ticket_id = ?
                """,
                (now, now, str(note or "物业管家已处理")[:120], tid),
            )
            updated = dict(
                conn.execute("SELECT * FROM governance_tickets WHERE ticket_id = ?", (tid,)).fetchone()
            )
        return updated

    def build_4layer_summary(self, days: int = 30, privacy_stats: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        cutoff = time.time() - max(1, int(days or 30)) * 86400.0
        ws = self._ws_id()
        with self._lock, self._connect() as conn:
            ev_rows = conn.execute(
                """
                SELECT event_name, COUNT(*) AS cnt
                FROM telemetry_business_events
                WHERE workspace_id = ? AND created_at >= ?
                GROUP BY event_name
                """,
                (ws, cutoff),
            ).fetchall()
            funnel = {r["event_name"]: int(r["cnt"]) for r in ev_rows}

            reach_row = conn.execute(
                """
                SELECT COUNT(*) AS reach_cnt, COALESCE(SUM(saved_seconds_est), 0) AS saved_sec
                FROM telemetry_ops_reach
                WHERE workspace_id = ? AND sent_at >= ?
                """,
                (ws, cutoff),
            ).fetchone()
            saved_sec = int(reach_row["saved_sec"] or 0) if reach_row else 0

            sys_rows = conn.execute(
                """
                SELECT engine_tier, COUNT(*) AS cnt, AVG(latency_ms) AS avg_lat
                FROM telemetry_system_logs
                WHERE workspace_id = ? AND created_at >= ?
                GROUP BY engine_tier
                """,
                (ws, cutoff),
            ).fetchall()
            tiers = {
                r["engine_tier"]: {"count": int(r["cnt"]), "avg_latency_ms": round(float(r["avg_lat"] or 0.0), 2)}
                for r in sys_rows
            }

            cost_row = conn.execute(
                """
                SELECT COUNT(*) AS calls,
                       COALESCE(SUM(prompt_tokens), 0) AS p_tok,
                       COALESCE(SUM(cached_tokens), 0) AS c_tok,
                       COALESCE(SUM(completion_tokens), 0) AS o_tok,
                       COALESCE(SUM(estimated_cost_milli_fen), 0) AS units_1e4
                FROM finops_cost_ledger
                WHERE workspace_id = ? AND created_at >= ?
                """,
                (ws, cutoff),
            ).fetchone()

            open_tickets = self.list_governance_tickets(only_open=True)

        p_tok = int(cost_row["p_tok"] or 0) if cost_row else 0
        c_tok = int(cost_row["c_tok"] or 0) if cost_row else 0
        o_tok = int(cost_row["o_tok"] or 0) if cost_row else 0
        units_1e4 = int(cost_row["units_1e4"] or 0) if cost_row else 0
        cost_dec = (Decimal(units_1e4) / Decimal(10000)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        cache_hit_pct = round((c_tok / float(p_tok) * 100.0), 1) if p_tok > 0 else 0.0

        ps = privacy_stats or {}
        skipped = int(ps.get("spots_skipped_by_framediff") or 0)
        fast = int(ps.get("fast_lane_inferences") or 0)
        slow = int(ps.get("slow_lane_vlm_calls") or 0)
        total_eval = skipped + fast
        zero_compute_pct = round(((total_eval - slow) / float(total_eval) * 100.0), 1) if total_eval > 0 else 100.0

        return {
            "ok": True,
            "workspace_id": ws,
            "telemetry_db_isolated": True,
            "days": int(days or 30),
            "layer1_funnel": funnel,
            "layer2_ops_roi": {
                "reach_events": int(reach_row["reach_cnt"] or 0) if reach_row else 0,
                "saved_seconds_total": saved_sec,
                "saved_hours_total": round(saved_sec / 3600.0, 2),
            },
            "layer3_system_tiers": {
                "by_tier": tiers,
                "zero_paid_compute_ratio_pct": max(0.0, zero_compute_pct),
            },
            "layer4_finops_ledger": {
                "api_calls": int(cost_row["calls"] or 0) if cost_row else 0,
                "prompt_tokens": p_tok,
                "cached_tokens": c_tok,
                "completion_tokens": o_tok,
                "prompt_cache_hit_pct": cache_hit_pct,
                "total_cost_cny": float(cost_dec),
                "total_cost_cny_str": f"{cost_dec:.4f}",
            },
            "governance_open_tickets": open_tickets,
        }

    def purge_all(self) -> None:
        with self._lock, self._connect() as conn:
            for tbl in (
                "telemetry_business_events",
                "telemetry_ops_reach",
                "telemetry_system_logs",
                "finops_cost_ledger",
                "governance_tickets",
            ):
                conn.execute(f"DELETE FROM {tbl}")
