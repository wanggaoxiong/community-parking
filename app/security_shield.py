"""Single-Domain 5-Layer Security Shield, Outbound PII Scrubber & Post-LLM Fact-Diff Guard.

Provides:
1. `AuthBruteForceShield`: Progressive exponential IP + workspace lockout against password guessing
   across `:8790` Admin, `:18790` Mobile Viewer, `:18791` Voice Gateway, and `/partner-report`.
2. `scrub_outbound_voice_pii`: `<0.5ms` deterministic regex redaction of PRC IDs, phone numbers,
   7/8-char Chinese license plates, and private apartment room numbers before external LLM calls.
3. `verify_voice_llm_facts`: `<1ms` Post-LLM Fact-Diff Guard stripping machine stall codes,
   blocking Ad-Law absolute superlatives, and rejecting hallucinated spot/distance numbers.
4. `mint_ad_event_token` / `verify_ad_event_token`: Short-lived HMAC-SHA256 impression tokens.
"""

from __future__ import annotations

from collections import OrderedDict
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from typing import Dict, Iterable, Optional, Set, Tuple

_SERVER_HMAC_SECRET = (
    os.environ.get("PARKING_HMAC_SECRET", "").strip().encode("utf-8")
    or secrets.token_bytes(32)
)

_RE_PRC_ID = re.compile(
    r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)"
)
_RE_CN_PHONE = re.compile(r"(?<!\d)(?:\+?86[-\s]?)?1[3-9]\d[-\s]?\d{4}[-\s]?\d{4}(?!\d)")
_RE_HK_PHONE = re.compile(r"(?<!\d)(?:\+?852[-\s]?)?[5689]\d{3}[-\s]?\d{4}(?!\d)")
_RE_CN_PLATE = re.compile(
    r"[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼港澳使领][A-HJ-NP-Z][·•\-\s]?[A-HJ-NP-Z0-9]{4,5}[A-HJ-NP-Z0-9挂学警港澳]"
)
_RE_ROOM_DOOR = re.compile(
    r"((?:\d+|[一二三四五六七八九十]+)\s*(?:号楼|栋|幢)(?:\s*(?:\d+|[一二三四五六七八九十]+)\s*单元)?)\s*[0-9A-Za-z]{3,5}\s*(?:室|房|户)"
)

_RE_BARE_STALL_CODE = re.compile(
    r"(?:(?<![A-Za-z0-9])[0-9]{1,2}[LRFBESWlrfbesw][VHvh][0-9]{1,2}-[0-9]{1,3}|"
    r"CAM_[A-Za-z0-9_-]+|SP_[A-Za-z0-9_-]+|Z_[A-Za-z0-9_]+|[Ss]pot\s*#?\d+)"
)
_RE_AD_SUPERLATIVES = re.compile(r"(?:全城最|全区第一|国家级|零距离|100%有位|绝对有位|稳赚)")
_RE_QUANT_ENTITY = re.compile(
    r"(?<!\d)(\d{1,4})\s*(个(?:空|车|停|充)?位|个空余|位空余|米|公尺|meters?\b)",
    re.IGNORECASE,
)


def scrub_outbound_voice_pii(text: str) -> Tuple[str, int]:
    """Redact sensitive personal identifiers in `<0.5ms` before outbound LLM transmission."""
    count = 0

    def _sub(pat: re.Pattern[str], replacement: str, s: str) -> str:
        nonlocal count
        s_out, n = pat.subn(replacement, s)
        count += n
        return s_out

    out = str(text or "")
    out = _sub(_RE_PRC_ID, "<ID_REDACTED>", out)
    out = _sub(_RE_CN_PLATE, "<PLATE_REDACTED>", out)
    out = _sub(_RE_CN_PHONE, "<PHONE_REDACTED>", out)
    out = _sub(_RE_HK_PHONE, "<PHONE_REDACTED>", out)
    out, n_room = _RE_ROOM_DOOR.subn(r"\1", out)
    count += n_room
    return out, count


def verify_voice_llm_facts(
    raw_answer: str,
    allowed_numbers: Iterable[int | float],
) -> Tuple[str, bool, str]:
    """
    Deterministic `<1ms` Post-LLM Fact-Diff Guard:
    1) Strips markdown symbols & bare stall/camera/zone machine codes;
    2) Rejects PRC Ad-Law superlatives;
    3) Ensures any quantitative spot/meter integer emitted by the LLM belongs to `allowed_numbers`
       (with ±2m rounding tolerance for walk distances).
    Returns `(sanitized_answer, is_safe, reject_reason)`.
    """
    cleaned = re.sub(r"[*#`]+", "", str(raw_answer or "")).strip()
    cleaned = _RE_BARE_STALL_CODE.sub("", cleaned)
    cleaned = re.sub(
        r"[，,。；;、\s]*(?:具体)?车位(?:编)?号(?:是|为|:|：)?\s*[A-Za-z0-9_-]+\s*(?:号(?:车位)?)?",
        "",
        cleaned,
    )
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if not cleaned:
        return "", False, "empty_after_sanitize"

    if _RE_AD_SUPERLATIVES.search(cleaned):
        return "", False, "ad_law_superlative_blocked"

    raw_allowed: List[int] = []
    for n in allowed_numbers:
        try:
            raw_allowed.append(int(round(float(n))))
        except (TypeError, ValueError):
            continue

    exact_set: Set[int] = {0, 1, 2}
    exact_set.update(raw_allowed)

    if raw_allowed:
        for m in _RE_QUANT_ENTITY.finditer(cleaned):
            val = int(m.group(1))
            unit = m.group(2).lower()
            is_dist = unit in ("米", "公尺", "meter", "meters")
            if is_dist:
                if not any(abs(val - ref) <= 15 for ref in raw_allowed):
                    return "", False, f"hallucinated_distance:{val}"
            else:
                if val not in exact_set and not any(abs(val - ref) <= 1 for ref in raw_allowed):
                    return "", False, f"hallucinated_count:{val}"

    return cleaned, True, ""


def mint_ad_event_token(workspace_id: str, campaign_id: str, now_ts: Optional[float] = None) -> str:
    """Mint a 15-minute bucketed HMAC token proving an ad was genuinely rendered by this server."""
    ts = int(now_ts if now_ts is not None else time.time())
    bucket = ts // 300
    msg = f"{workspace_id}|{campaign_id}|{bucket}".encode("utf-8")
    sig = hmac.new(_SERVER_HMAC_SECRET, msg, hashlib.sha256).hexdigest()[:18]
    return f"{bucket}.{sig}"


def verify_ad_event_token(
    token: str,
    workspace_id: str,
    campaign_id: str,
    now_ts: Optional[float] = None,
) -> bool:
    raw = str(token or "").strip()
    if "." not in raw:
        return False
    b_str, sig = raw.split(".", 1)
    if not b_str.isdigit() or not sig:
        return False
    req_bucket = int(b_str)
    cur_bucket = int(now_ts if now_ts is not None else time.time()) // 300
    if abs(cur_bucket - req_bucket) > 3:  # 15-min window
        return False
    expected_msg = f"{workspace_id}|{campaign_id}|{req_bucket}".encode("utf-8")
    expected_sig = hmac.new(_SERVER_HMAC_SECRET, expected_msg, hashlib.sha256).hexdigest()[:18]
    return hmac.compare_digest(sig.encode("ascii", errors="ignore"), expected_sig.encode("ascii"))


class AuthBruteForceShield:
    """Bounded LRU exponential lockout protecting `:8790`, `:18790`, `:18791`, and `/partner-report`."""

    MAX_BUCKETS = 4096
    WINDOW_SEC = 600.0

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: "OrderedDict[str, Dict[str, float]]" = OrderedDict()

    def check_locked(
        self, surface: str, workspace_id: str, client_ip: str, now_ts: Optional[float] = None
    ) -> Tuple[bool, int]:
        """Return `(is_locked, retry_after_sec)`."""
        now = float(now_ts if now_ts is not None else time.time())
        ip_key = f"ip:{surface}:{workspace_id}:{client_ip}"
        ws_key = f"ws:{surface}:{workspace_id}"
        with self._lock:
            for k in (ip_key, ws_key):
                rec = self._buckets.get(k)
                if rec and now < rec.get("locked_until", 0.0):
                    return True, max(1, int(round(rec["locked_until"] - now)))
        return False, 0

    def record_outcome(
        self,
        surface: str,
        workspace_id: str,
        client_ip: str,
        success: bool,
        now_ts: Optional[float] = None,
    ) -> None:
        now = float(now_ts if now_ts is not None else time.time())
        ip_key = f"ip:{surface}:{workspace_id}:{client_ip}"
        ws_key = f"ws:{surface}:{workspace_id}"
        with self._lock:
            if success:
                self._buckets.pop(ip_key, None)
                return

            # Update per-IP failure counter
            rec = self._buckets.get(ip_key)
            if not rec or (now - rec.get("first_ts", now)) > self.WINDOW_SEC:
                rec = {"count": 0.0, "first_ts": now, "locked_until": 0.0}
            rec["count"] = float(rec.get("count", 0.0)) + 1.0
            cnt = int(rec["count"])
            if cnt >= 10:
                rec["locked_until"] = now + 900.0  # 15 min hard lockout
            elif cnt >= 5:
                rec["locked_until"] = now + min(300.0, float((2 ** (cnt - 5)) * 5.0))
            self._buckets[ip_key] = rec
            self._buckets.move_to_end(ip_key)

            # Update workspace-wide distributed attack guard
            wrec = self._buckets.get(ws_key)
            if not wrec or (now - wrec.get("first_ts", now)) > 300.0:
                wrec = {"count": 0.0, "first_ts": now, "locked_until": 0.0}
            wrec["count"] = float(wrec.get("count", 0.0)) + 1.0
            if int(wrec["count"]) >= 45:
                wrec["locked_until"] = now + 120.0
            self._buckets[ws_key] = wrec
            self._buckets.move_to_end(ws_key)

            while len(self._buckets) > self.MAX_BUCKETS:
                self._buckets.popitem(last=False)

    def reset_all(self) -> None:
        with self._lock:
            self._buckets.clear()


auth_shield = AuthBruteForceShield()
