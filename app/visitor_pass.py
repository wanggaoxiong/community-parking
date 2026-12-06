"""Visitor Reservation, Dual-Credential Verification, RAM Plate OCR & Gate Adapter Module.

Covers:
1. Multi-tier visitor pass lifecycle (`short_visit`, `overnight`, `service`, `family_long` 7d/30d/90d)
2. Dual-credential security: 16-char unguessable `invite_token` (visitor WeChat link) + 4-digit `pass_code` (gate keypad/voice)
3. Dual-path gate admission:
   - Bound plate -> 1-tap `📷 拍车牌` auto-match & admit (`<=3s`)
   - Unbound short-visit -> admit by 4-digit code directly OR `📷 顺手拍车牌补绑并放行`
4. Yard move-car lookup (`patrol_token` / `admin_token` scoped) + 7-day automatic PII scrubbing
5. Pluggable `GateAdapterHook` (future barrier-gate webhook interface) & WeCom/DingTalk/Feishu property alerts.
"""

from __future__ import annotations

import base64
import csv
import datetime
import hashlib
import hmac
import io
import ipaddress
import json
import math
import random
import re
import secrets
import threading
import time
import xml.etree.ElementTree as ET
import zipfile
from collections import OrderedDict
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import cv2
import numpy as np
import requests

from app.ai_mesh import ai_mesh
from app.config import config_manager
from app.vision_pipeline import VisionPipeline

MAX_PLATE_IMAGE_BYTES = 4 * 1024 * 1024  # 4 MB RAM safety cap

VISITOR_PASS_KINDS: Dict[str, Dict[str, Any]] = {
    "short_visit": {
        "kind": "short_visit",
        "label": "亲友来访",
        "durations": [
            {"key": "4h", "label": "4 小时（聚餐/串门）", "hours": 4},
            {"key": "8h", "label": "8 小时（半天做客）", "hours": 8},
            {"key": "12h", "label": "12 小时（全天来访）", "hours": 12},
            {"key": "2h", "label": "2 小时（短时接送）", "hours": 2},
            {"key": "today", "label": "今日有效 (至23:59)", "hours": 0},
        ],
        "require_plate_for_entry": False,
        "pedestrian_only": False,
        "multi_entry": True,
        "unit_active_cap": 6,
    },
    "courier": {
        "kind": "courier",
        "label": "外卖/快递",
        "durations": [
            {"key": "60m", "label": "60 分钟单次寻楼", "minutes": 60},
            {"key": "45m", "label": "45 分钟外卖寻楼", "minutes": 45},
            {"key": "30m", "label": "30 分钟极速达", "minutes": 30},
        ],
        "require_plate_for_entry": False,
        "pedestrian_only": True,
        "multi_entry": False,
        "unit_active_cap": 8,
    },
    "overnight": {
        "kind": "overnight",
        "label": "过夜小住",
        "durations": [
            {"key": "24h", "label": "24 小时（留宿1晚）", "hours": 24},
            {"key": "48h", "label": "48 小时（2天小住）", "hours": 48},
            {"key": "72h", "label": "72 小时（3天周末）", "hours": 72},
        ],
        "require_plate_for_entry": False,
        "pedestrian_only": False,
        "multi_entry": True,
        "unit_active_cap": 4,
    },
    "service": {
        "kind": "service",
        "label": "送货/家政",
        "durations": [
            {"key": "2h", "label": "2 小时（送货/搬家即走）", "hours": 2},
            {"key": "6h", "label": "6 小时（装修/安装/保洁）", "hours": 6},
            {"key": "4h", "label": "4 小时临停服务", "hours": 4},
            {"key": "daytime", "label": "今日日间 (至18:30)", "hours": 10},
        ],
        "require_plate_for_entry": False,
        "pedestrian_only": False,
        "multi_entry": True,
        "unit_active_cap": 4,
    },
    "family_long": {
        "kind": "family_long",
        "label": "家人探亲",
        "durations": [
            {"key": "7d", "label": "7 天短期探亲", "hours": 24 * 7},
            {"key": "30d", "label": "30 天月度常住", "hours": 24 * 30},
            {"key": "90d", "label": "90 天季度亲情卡", "hours": 24 * 90},
        ],
        "require_plate_for_entry": True,
        "pedestrian_only": False,
        "multi_entry": True,
        "unit_active_cap": 2,
    },
}

_CN_PROVINCES = "京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼使领"
_RE_STRICT_PLATE = re.compile(rf"^([{_CN_PROVINCES}][A-Z][A-HJ-NP-Z0-9]{{5,6}})$")
_RE_EXTRACT_PLATE = re.compile(rf"([{_CN_PROVINCES}]\s*[A-Za-z]\s*[·•\- ]?[A-Za-z0-9]{{5,6}})")
_CN_DIGIT_MAP = str.maketrans("零〇洞欧一幺壹二两贰三叁四肆五伍六陆七拐柒八捌九勾玖", "00001112223344556677788999")
_HOMOPHONE_LETTER_PAIRS = (
    ("滴", "D"), ("弟", "D"), ("地", "D"),
    ("爱", "A"), ("艾", "A"),
    ("比", "B"), ("币", "B"), ("必", "B"),
    ("西", "C"), ("希", "C"),
    ("伊", "E"), ("衣", "E"),
    ("福", "F"), ("夫", "F"),
    ("吉", "J"), ("杰", "J"),
    ("凯", "K"), ("开", "K"),
    ("乐", "L"), ("艾尔", "L"),
    ("姆", "M"), ("恩", "N"),
    ("皮", "P"), ("秋", "Q"), ("阿", "R"),
    ("丝", "S"), ("思", "S"),
    ("替", "T"), ("提", "T"),
    ("优", "U"), ("维", "V"), ("微", "V"),
    ("达", "W"), ("克斯", "X"), ("歪", "Y"), ("贼", "Z"),
)
_OCR_CONFUSION_GROUPS = (
    frozenset({"0", "O", "D", "Q"}),
    frozenset({"8", "B"}),
    frozenset({"1", "I", "L", "7"}),
    frozenset({"2", "Z"}),
    frozenset({"5", "S"}),
    frozenset({"6", "G"}),
)


def _calibrate_spoken_alnum(raw: str) -> str:
    """Calibrate Chinese spoken digits/homophones (e.g. `幺洞拐八 -> 1078`, `鄂A八八九九洞 -> 鄂A88990`)."""
    s = str(raw or "").strip()
    if not s:
        return ""
    for src, dst in _HOMOPHONE_LETTER_PAIRS:
        # Only replace homophone letters when adjacent to a province char or inside plate context
        s = re.sub(rf"(?<=[{_CN_PROVINCES}A-Za-z0-9]){src}", dst, s)
    return s.translate(_CN_DIGIT_MAP)


_PROVINCE_HOMOPHONE_MAP = (
    ("饿", "鄂"), ("恶", "鄂"), ("鳄", "鄂"),
    ("月", "粤"), ("越", "粤"), ("乐", "粤"),
    ("护", "沪"), ("户", "沪"), ("胡", "沪"),
    ("金", "京"), ("精", "京"),
    ("玉", "豫"), ("雨", "豫"), ("鱼", "豫"),
    ("穿", "川"),
    ("书", "苏"), ("叔", "苏"),
    ("这", "浙"), ("哲", "浙"),
    ("路", "鲁"), ("鹿", "鲁"), ("陆", "鲁"),
    ("香", "湘"), ("乡", "湘"),
    ("晚", "皖"), ("碗", "皖"),
    ("敏", "闽"),
    ("干", "赣"),
    ("于", "渝"),
    ("闪", "陕"),
    ("记", "冀"), ("季", "冀"),
    ("斤", "津"),
    ("聊", "辽"),
    ("急", "吉"),
    ("嘿", "黑"),
    ("柜", "贵"),
)
_RE_TAIL_NO_PROV = re.compile(r"([A-HJ-NP-Z][A-HJ-NP-Z0-9]{5,6})")


def calibrate_plate_from_speech_context(raw: str, has_plate_keyword: bool = False, default_prov: str = "鄂") -> Tuple[str, str, bool]:
    """
    Smart Chinese speech plate calibrator:
    Returns `(full_plate, tail_candidate, uncertain_province)`.
    Handles browser ASR homophones such as `'车牌号是2A17345' -> ('鄂A17345', 'A17345', True)`,
    `'月BD12345' -> ('粤BD12345', 'BD12345', True)`, while blocking random non-plate strings like `'2A3Q7'`.
    """
    s0 = str(raw or "").strip()
    if not s0:
        return "", "", False
    direct = normalize_cn_plate(s0)
    if direct:
        return direct, direct[1:], False

    # 1) Try spoken Chinese province homophone right before `[A-Z][A-Z0-9]{5,6}`
    s_clean = re.sub(r"[\s·•\-_.,，。！？、!?:：;；]+", "", _calibrate_spoken_alnum(s0))
    for homo_ch, real_prov in _PROVINCE_HOMOPHONE_MAP:
        m_h = re.search(rf"{homo_ch}([A-Za-z][A-Za-z0-9]{{5,6}})", s_clean)
        if m_h:
            tail = m_h.group(1).upper()
            cand = f"{real_prov}{tail}"
            if _RE_STRICT_PLATE.match(cand):
                return cand, tail, True

    # 2) Browser ASR frequently transcribes Mandarin `鄂 (è)` as `2` or `二` (e.g. `2A17345`! Must have 6~7 chars after `2`!)
    has_kw = has_plate_keyword or any(k in s0 for k in ("车牌", "牌照", "号是", "车号", "来访", "开"))
    if has_kw:
        m_2prov = re.search(r"(?:车牌|牌照|号是|车号|是)?[2二]([A-HJ-NP-Za-hj-np-z][A-HJ-NP-Za-hj-np-z0-9]{5,6})", s_clean)
        if m_2prov:
            tail2 = m_2prov.group(1).upper()
            cand2 = f"{default_prov}{tail2}"
            if _RE_STRICT_PLATE.match(cand2):
                return cand2, tail2, True

        # 3) Tail without province (e.g. `车牌是A17345`) -> expose tail candidate for 1-tap province pill completion!
        m_tail = _RE_TAIL_NO_PROV.search(s_clean.upper())
        if m_tail:
            return "", m_tail.group(1), True

    return "", "", False


def normalize_cn_plate(raw: str) -> str:
    """Normalize Chinese 7-char / 8-char NEV license plate (requires real CN province char)."""
    raw_s = str(raw or "").strip()
    if not raw_s or not any(ch in _CN_PROVINCES for ch in raw_s):
        return ""
    calibrated = _calibrate_spoken_alnum(raw_s)
    s = re.sub(r"[\s·•\-_.,，。！？、!?:：;；]+", "", calibrated).upper()
    if not s:
        return ""
    m = _RE_EXTRACT_PLATE.search(s)
    if m:
        cand = re.sub(r"[\s·•\-]+", "", m.group(1)).upper()
        if 7 <= len(cand) <= 8 and _RE_STRICT_PLATE.match(cand):
            return cand
    if _RE_STRICT_PLATE.match(s):
        return s
    return ""


def mask_plate_public(plate: str) -> str:
    p = str(plate or "").strip()
    if len(p) < 5:
        return p
    return f"{p[:2]}***{p[-2:]}"


def mask_phone_public(phone: str) -> str:
    s = re.sub(r"\D+", "", str(phone or ""))
    if len(s) == 11:
        return f"{s[:3]}****{s[-4:]}"
    return s[:3] + "****" if len(s) > 4 else ""


_COMPOUND_SURNAMES = ("欧阳", "上官", "皇甫", "令狐", "司马", "诸葛", "东方", "南宫", "夏侯", "尉迟", "公孙", "慕容", "长孙", "宇文", "司徒", "司空")


def normalize_owner_name(raw: str) -> str:
    s = re.sub(r"[\s·•\-_.,，。！？、!?:：;；()（）\[\]【】\"'“”‘’]+", "", str(raw or "").strip())
    return s[:24]


def mask_owner_name(raw: str) -> str:
    clean = normalize_owner_name(raw)
    if not clean:
        return ""
    if len(clean) >= 3 and clean[:2] in _COMPOUND_SURNAMES:
        return clean[:2] + "*" * max(1, min(3, len(clean) - 2))
    if len(clean) == 1:
        return f"{clean}*"
    return clean[0] + "*" * max(1, min(3, len(clean) - 1))


def split_masked_surname(masked_str: str) -> Tuple[str, int]:
    s = str(masked_str or "").strip()
    if not s:
        return "", 1
    prefix = s.rstrip("*")
    stars = len(s) - len(prefix)
    return prefix, max(1, stars)


def _redact_full_phones_for_ai(raw_text: str) -> str:
    """Privacy redline: strip first 7 digits of any 11-digit mainland mobile number BEFORE sending text to external AI!"""
    return re.sub(r"(?<!\d)1[3-9]\d{5}(\d{4})(?!\d)", r"***\1", str(raw_text or ""))


def _extract_rows_from_xlsx_bytes(xlsx_bytes: bytes) -> List[List[str]]:
    """Zero-dependency pure-stdlib `.xlsx` worksheet reader (`zipfile` + `ElementTree`, RAM-only)."""
    rows_out: List[List[str]] = []
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
        shared: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root_ss = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root_ss.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    txt_parts = [t.text or "" for t in si.iter() if (t.tag.endswith("}t") or t.tag == "t")]
                    shared.append("".join(txt_parts))
        sheet_names = sorted(
            n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
        )
        for sname in sheet_names[:3]:
            root_ws = ET.fromstring(zf.read(sname))
            for row_el in root_ws.iter():
                if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
                    continue
                vals_by_col: Dict[int, str] = {}
                next_col = 0
                for c_el in row_el:
                    if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                        continue
                    ref = c_el.attrib.get("r", "")
                    m_col = re.match(r"^([A-Z]+)", ref)
                    if m_col:
                        col_idx = 0
                        for ch in m_col.group(1):
                            col_idx = col_idx * 26 + (ord(ch) - ord("A") + 1)
                        col_idx -= 1
                    else:
                        col_idx = next_col
                    next_col = col_idx + 1
                    ctype = c_el.attrib.get("t", "")
                    val_str = ""
                    if ctype == "inlineStr":
                        val_str = "".join(t.text or "" for t in c_el.iter() if (t.tag.endswith("}t") or t.tag == "t"))
                    else:
                        v_el = next((x for x in c_el if x.tag.endswith("}v") or x.tag == "v"), None)
                        if v_el is not None and v_el.text is not None:
                            if ctype == "s":
                                idx_s = int(v_el.text)
                                val_str = shared[idx_s] if 0 <= idx_s < len(shared) else ""
                            else:
                                val_str = v_el.text
                    vals_by_col[col_idx] = val_str.strip()
                if vals_by_col:
                    max_c = min(24, max(vals_by_col.keys()))
                    row_arr = [vals_by_col.get(i, "") for i in range(max_c + 1)]
                    if any(row_arr):
                        rows_out.append(row_arr)
    return rows_out


def _parse_building_unit_room_smart(raw_addr: str, known_unit_map: Dict[str, str]) -> Tuple[str, str]:
    """Parse messy Chinese address tokens like `'万科锦程8幢1单元1203室'` / `'8-1-302'` / `'5栋302'` -> `(unit_id, room_no)`."""
    s = str(raw_addr or "").strip()
    if not s:
        return "", ""
    if s in known_unit_map:
        return known_unit_map[s], ""
    # Pattern 1: `8-1-1203` or `8#1#302`
    m_dash3 = re.search(r"([A-Za-z0-9]+)[-#_](\d+)[-#_](\d{3,4}[A-Za-z]?)$", s)
    if m_dash3:
        cand_u = f"{m_dash3.group(1)}-{m_dash3.group(2)}"
        return known_unit_map.get(cand_u, cand_u), m_dash3.group(3)
    # Pattern 2: `...8栋/幢/号楼 (1单元)? (1203室)?`
    m_cn = re.search(r"(\d+|[A-Za-z]\d*)\s*(?:号楼|栋|幢|座)\s*(?:(\d+)\s*(?:单元|门))?\s*[-#·]?\s*(\d{3,4}[A-Za-z]?)?\s*(?:室|房|户)?", s)
    if m_cn:
        bldg = m_cn.group(1)
        uno = m_cn.group(2) or "1"
        rm = m_cn.group(3) or ""
        cand_u = f"{bldg}-{uno}"
        return known_unit_map.get(cand_u, cand_u), rm
    # Pattern 3: `8-1`
    m_dash2 = re.match(r"^([A-Za-z0-9]+)[-#](\d+)$", s)
    if m_dash2:
        cand_u = f"{m_dash2.group(1)}-{m_dash2.group(2)}"
        return known_unit_map.get(cand_u, cand_u), ""
    return "", ""


def extract_code_or_plate_from_speech(raw_query: str) -> Tuple[str, str]:
    """
    Deterministic `<0.5ms` `¥0` parser for guard keypad / voice input:
    Extracts `(pass_code_4digit, normalized_plate)` from inputs like:
    - `'8392'` / `'八三九二放行'` / `'验证码 8 3 9 2'`
    - `'鄂A88990'` / `'车牌鄂A·88990'`
    """
    raw = str(raw_query or "").strip()
    if not raw:
        return "", ""
    plate = normalize_cn_plate(raw)
    if plate:
        return "", plate
    norm_digits = _calibrate_spoken_alnum(raw)
    compact = re.sub(r"[\s·•\-_.,，。！？、!?:：;；]+", "", norm_digits)
    m4 = re.search(r"(?<!\d)(\d{4})(?!\d)", compact)
    if m4:
        return m4.group(1), ""
    # Tail 4~6 chars of plate spoken by guard (e.g. "88990")
    m_tail = re.search(r"([A-Za-z0-9]{5,7})", compact.upper())
    if m_tail:
        return "", m_tail.group(1)
    return "", ""


def parse_spoken_visitor_invite(raw_speech: str, units: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Deterministic `<0.5ms` `¥0` parser for host resident 1-sentence voice invitation:
    e.g. `'明天下午鄂A88990来5栋1单元探亲住7天'` or `'今天下午朋友过来访车牌号是2A17345'`
    """
    raw = str(raw_speech or "").strip()
    cal = _calibrate_spoken_alnum(raw)
    plate, tail_cand, uncertain_prov = calibrate_plate_from_speech_context(raw)

    # Remove the extracted plate / tail digits before matching building/unit numbers!
    text_no_plate = cal
    if plate or tail_cand:
        rem_tok = (plate or tail_cand)[-5:]
        for ch in (raw, cal):
            text_no_plate = re.sub(re.escape(rem_tok), " ", text_no_plate, flags=re.IGNORECASE)

    matched_unit_id = ""
    m_bu = re.search(r"([A-Za-z0-9]{1,3})\s*(?:号楼|栋|幢|座)\s*(?:(\d{1,2})\s*单元)?", text_no_plate)
    if not m_bu:
        m_bu = re.search(r"(?<!\d)(\d{1,2})\s*[-—]\s*(\d{1,2})(?!\d)", text_no_plate)
    if m_bu:
        bldg = str(m_bu.group(1)).upper()
        uno = str(m_bu.group(2) or "1")
        cand_exact = f"{bldg}-{uno}"
        for u in units or []:
            uid = str(u.get("unit_id") or "")
            if uid.upper() == cand_exact or uid.upper() == bldg:
                matched_unit_id = uid
                break
        if not matched_unit_id:
            for u in units or []:
                uid = str(u.get("unit_id") or "")
                if uid.upper().startswith(f"{bldg}-"):
                    matched_unit_id = uid
                    break

    # Infer scenario & duration (all rolling from issuance moment; tomorrow/day-after auto-expand!)
    pass_kind = "short_visit"
    duration_key = "4h"
    note = ""
    if any(k in raw for k in ("外卖", "闪送", "跑腿", "快递", "送餐", "美团", "饿了么", "骑手")):
        pass_kind = "courier"
        if "30分" in cal or "半小时" in raw or "15分" in cal:
            duration_key = "30m"
        elif "闪送" in raw or "45分" in cal:
            duration_key = "45m"
        else:
            duration_key = "60m"
        note = "外卖/快递寻楼"
        plate = ""
    elif any(k in raw for k in ("三个月", "90天", "一季度", "季度")):
        pass_kind, duration_key, note = "family_long", "90d", "家人季度常住"
    elif any(k in raw for k in ("一个月", "30天", "月度", "常住", "长住")):
        pass_kind, duration_key, note = "family_long", "30d", "家人月度探亲"
    elif any(k in raw for k in ("7天", "七天", "一周", "一星期", "爸妈", "父母", "岳父", "岳母", "老人", "探亲")):
        pass_kind, duration_key, note = "family_long", "7d", "家人探亲"
    elif any(k in raw for k in ("装修", "搬家", "送货", "拉货", "维修", "安装", "保洁", "家政", "师傅")):
        pass_kind = "service"
        if "6小时" in cal or "六小时" in raw or "半天" in raw or "一天" in raw:
            duration_key = "6h"
        elif "4小时" in cal or "四小时" in raw:
            duration_key = "4h"
        else:
            duration_key = "2h"
        note = "送货/家政临停"
    elif any(k in raw for k in ("后天", "周末", "三天", "3天", "小住")):
        pass_kind, duration_key, note = "overnight", "72h", "亲友周末小住"
    elif any(k in raw for k in ("明天", "明日", "明早", "明晚", "48小时", "两天", "2天")):
        pass_kind, duration_key, note = "overnight", "48h", "次日来访/小住"
    elif any(k in raw for k in ("过夜", "住一晚", "今晚住", "24小时")):
        pass_kind, duration_key, note = "overnight", "24h", "亲友过夜"
    elif "12小时" in cal or "十二小时" in raw or "全天" in raw:
        pass_kind, duration_key, note = "short_visit", "12h", "亲友全天来访"
    elif "8小时" in cal or "八小时" in raw or "半天" in raw:
        pass_kind, duration_key, note = "short_visit", "8h", "亲友半天做客"
    elif "2小时" in cal or "两小时" in raw or "二小时" in raw or "接人" in raw or "送人" in raw:
        pass_kind, duration_key, note = "short_visit", "2h", "短时接送来访"
    elif any(k in raw for k in ("4小时", "四小时", "吃个饭", "聚餐", "喝茶", "坐坐")):
        pass_kind = "short_visit"
        duration_key = "4h"
        note = "亲友聚餐探访" if ("聚餐" in raw or "吃" in raw) else "亲友短时来访"

    return {
        "ok": True,
        "raw_speech": raw,
        "unit_id": matched_unit_id,
        "plate_number": plate,
        "plate_tail_candidate": tail_cand,
        "plate_uncertain_province": uncertain_prov,
        "pass_kind": pass_kind,
        "duration_key": duration_key,
        "note": note,
    }


def build_auto_inspection_board(ctx: Any) -> Dict[str, Any]:
    """
    Build real-time Automatic Camera Yard Inspection Board:
    - Total capacity, net free, occupied, camera-covered count
    - 3-Light Anomaly Summary:
      * Red (`no_parking_violation`): `🚫 禁停区/消防道违停`
      * Yellow (`multi_stall_straddle`): `⚠️ 停车不规范（一车占多位）`
      * Orange (`ebike_or_blocked`): `🛵 电瓶车/锥桶/杂物霸位`
    - Connected entrance/yard cameras for 1-click camera frame verification.
    """
    spots = ctx.db.list_spots()
    cams = ctx.db.list_cameras()
    tickets = ctx.telemetry.sync_governance_tickets(spots, cams)
    zones = ctx.recommender.get_zone_summaries()

    red_items = [t for t in tickets if t.get("ticket_type") == "no_parking_violation"]
    yellow_items = [t for t in tickets if t.get("ticket_type") == "multi_stall_straddle"]
    orange_items = [
        t for t in tickets if t.get("ticket_type") in ("spot_blocked", "ebike_occupying_stall", "spot_false_free")
    ]

    # Live instant anomaly counts per zone (including active visual anomalies)
    zone_anomalies: Dict[str, Dict[str, int]] = {}
    for sp in spots:
        zid = str(sp.get("zone_id") or "")
        za = zone_anomalies.setdefault(zid, {"red": 0, "yellow": 0, "orange": 0})
        st = str(sp.get("status") or "").upper()
        sp_type = str(sp.get("spot_type") or "standard")
        blob = f"{sp.get('last_reason') or ''} {sp.get('action_hint') or ''}".lower()
        if sp_type == "no_parking_zone" and st in ("OCCUPIED", "BLOCKED"):
            za["red"] += 1
        elif st == "OCCUPIED" and ("跨线" in blob or "占多位" in blob or "cross_line" in blob):
            za["yellow"] += 1
        elif st == "BLOCKED" or any(k in blob for k in ("电瓶车", "电动车", "ebike", "三轮", "锥桶", "地锁")):
            za["orange"] += 1

    zone_cards = []
    for z in zones:
        zid = z["zone_id"]
        za = zone_anomalies.get(zid) or {"red": 0, "yellow": 0, "orange": 0}
        zone_cards.append(
            {
                "zone_id": zid,
                "name": z["name"],
                "effective_free": int(z["effective_free"]),
                "total_capacity": int(z["total_capacity"]),
                "occupied": int(z.get("occupied") or 0),
                "camera_covered": bool(z.get("is_calibrated") or z.get("cameras")),
                "red_no_parking": za["red"],
                "yellow_straddle": za["yellow"],
                "orange_ebike_blocked": za["orange"],
            }
        )

    gate_cams = []
    for c in cams:
        cid = str(c.get("camera_id") or "")
        if not cid or cid == "UNASSIGNED":
            continue
        icfg = c.get("ingest_config") or {}
        role = str(icfg.get("camera_role") or "yard_stall").strip().lower()
        if role in ("gate_entry", "both"):
            gate_cams.append(
                {
                    "camera_id": cid,
                    "name": c.get("name") or cid,
                    "camera_role": role,
                    "entry_gate_id": str(icfg.get("entry_gate_id") or ""),
                    "has_frame": bool(c.get("has_template") or c.get("last_seen_at")),
                }
            )

    active_all_cams = [c for c in cams if c.get("camera_id") and c["camera_id"] != "UNASSIGNED"]
    tot_cap = sum(z["total_capacity"] for z in zone_cards)
    tot_free = sum(z["effective_free"] for z in zone_cards)
    return {
        "total_capacity": tot_cap,
        "total_effective_free": tot_free,
        "total_occupied": max(0, tot_cap - tot_free),
        "monitored_cameras_count": len(active_all_cams),
        "gate_cameras_count": len(gate_cams),
        "lights": {
            "red_no_parking_count": max(len(red_items), sum(z["red_no_parking"] for z in zone_cards)),
            "yellow_straddle_count": max(len(yellow_items), sum(z["yellow_straddle"] for z in zone_cards)),
            "orange_ebike_blocked_count": max(len(orange_items), sum(z["orange_ebike_blocked"] for z in zone_cards)),
        },
        "zones": zone_cards,
        "gate_cameras": gate_cams,
    }


def solve_gps_to_floorplan_xy(
    user_lat: float,
    user_lon: float,
    accuracy_m: float,
    smap: Dict[str, Any],
    units: List[Dict[str, Any]],
    ws_prof: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Multi-Anchor Gate + Unit Door GPS-to-Floorplan Affine/Similarity Solver + Road Snap:
    - Collects all geo-anchored gates `(lat, lon -> x, y)` and unit doors `(door_lat, door_lon -> door_x, door_y)`.
    - With >=2 anchors: solves exact 4-DOF Least-Squares Similarity Transform (rotation + scale + translation).
    - With 1 anchor: uses span_meters local East/North projection.
    - Snaps estimated `(x, y)` onto nearest walkable road/footpath so blue dot never floats on roofs!
    """
    from app.database import build_road_walk_graph, resolve_unit_door_xy

    topo = smap.get("topology") or {}
    aspect = max(0.45, min(2.6, float(smap.get("aspect_ratio") or 1.45)))
    span_m = max(60.0, min(600.0, float((smap.get("meta") or {}).get("span_meters") or 185.0)))
    gates = topo.get("gates") or []

    anchors: List[Tuple[float, float, float, float, str]] = []
    for g in gates:
        if g.get("lat") not in (None, "") and g.get("lon") not in (None, ""):
            try:
                anchors.append((float(g["lat"]), float(g["lon"]), float(g.get("x", 47.0)), float(g.get("y", 96.5)), str(g.get("name") or "入口")))
            except (TypeError, ValueError):
                pass
    for u in units or []:
        if u.get("door_lat") not in (None, "") and u.get("door_lon") not in (None, ""):
            try:
                dx, dy = resolve_unit_door_xy(u, topo)
                anchors.append((float(u["door_lat"]), float(u["door_lon"]), dx, dy, str(u.get("name") or u["unit_id"])))
            except (TypeError, ValueError):
                pass

    # Fallback to workspace arrival_lat/lon on primary gate if no explicit per-node anchors yet
    if not anchors and ws_prof and ws_prof.get("arrival_lat") is not None and ws_prof.get("arrival_lon") is not None:
        g0 = gates[0] if gates else {"x": 47.0, "y": 96.5, "name": "小区大门"}
        anchors.append((float(ws_prof["arrival_lat"]), float(ws_prof["arrival_lon"]), float(g0.get("x", 47.0)), float(g0.get("y", 96.5)), str(g0.get("name") or "大门")))

    if not anchors:
        return {
            "ok": False,
            "reason": "no_geo_anchors",
            "message": "本小区暂未标定大门/单元经纬度，请直接轻触下方大门按钮或图上身边楼号校准位置",
        }

    lat0, lon0 = anchors[0][0], anchors[0][1]
    cos_lat = math.cos(math.radians(lat0))
    to_en_m = lambda la, lo: ((lo - lon0) * 111320.0 * cos_lat, (la - lat0) * 110540.0)

    u_e, u_n = to_en_m(user_lat, user_lon)
    min_dist_m = min(math.hypot(u_e - to_en_m(a[0], a[1])[0], u_n - to_en_m(a[0], a[1])[1]) for a in anchors)
    if min_dist_m > 320.0:
        return {
            "ok": False,
            "outside_compound": True,
            "distance_to_gate_m": int(round(min_dist_m)),
            "message": f"📍 您当前还在小区外（距最近入口约 {int(round(min_dist_m))}m），请先导航至大门",
        }

    # Map percentage to local metric plane `(mx_m, my_m)` where +y is downward
    m_per_x = span_m / 100.0
    m_per_y = (span_m / aspect) / 100.0
    if len(anchors) >= 2:
        # 4-DOF Least-Squares Similarity Fit: `[E, N] -> [X_map_m, Y_map_m]` (note Y_map_m is inverted vs North!)
        en_pts = [to_en_m(a[0], a[1]) for a in anchors]
        # Reflect North (`-N`) so `(E, -N)` and `(X_map_m, Y_map_m)` share right-handed orientation!
        src_pts = [(e, -n) for (e, n) in en_pts]
        dst_pts = [(a[2] * m_per_x, a[3] * m_per_y) for a in anchors]
        sc_x = sum(p[0] for p in src_pts) / len(src_pts)
        sc_y = sum(p[1] for p in src_pts) / len(src_pts)
        dc_x = sum(p[0] for p in dst_pts) / len(dst_pts)
        dc_y = sum(p[1] for p in dst_pts) / len(dst_pts)
        num_a = 0.0
        num_b = 0.0
        den = 0.0
        for (sx, sy), (dx_p, dy_p) in zip(src_pts, dst_pts):
            dsx, dsy = sx - sc_x, sy - sc_y
            ddx, ddy = dx_p - dc_x, dy_p - dc_y
            num_a += dsx * ddx + dsy * ddy
            num_b += dsx * ddy - dsy * ddx
            den += dsx * dsx + dsy * dsy
        if den > 1.0:
            a_coef = num_a / den
            b_coef = num_b / den
            # Clamp implausible scale distortion (`0.4x .. 2.5x`)
            scale_est = math.hypot(a_coef, b_coef)
            if scale_est < 0.4 or scale_est > 2.5:
                a_coef = a_coef / max(1e-6, scale_est)
                b_coef = b_coef / max(1e-6, scale_est)
            ux_s, uy_s = u_e - sc_x, (-u_n) - sc_y
            est_mx = dc_x + a_coef * ux_s - b_coef * uy_s
            est_my = dc_y + b_coef * ux_s + a_coef * uy_s
            raw_x = est_mx / m_per_x
            raw_y = est_my / m_per_y

            # Local Inverse-Distance-Weighting (IDW) residual correction for field-calibrated unit doors:
            # Eliminates hand-drawn floor-plan scale distortion near calibrated doors (0m residual at d->0)
            w_sum = 0.0
            rx_sum = 0.0
            ry_sum = 0.0
            for (sx_i, sy_i), (dx_i, dy_i) in zip(src_pts, dst_pts):
                pred_mx_i = dc_x + a_coef * (sx_i - sc_x) - b_coef * (sy_i - sc_y)
                pred_my_i = dc_y + b_coef * (sx_i - sc_x) + a_coef * (sy_i - sc_y)
                res_x_pct = (dx_i - pred_mx_i) / m_per_x
                res_y_pct = (dy_i - pred_my_i) / m_per_y
                d_anchor_m = math.hypot(ux_s - (sx_i - sc_x), uy_s - (sy_i - sc_y))
                decay = math.exp(-((d_anchor_m / 65.0) ** 2))
                w_i = (1.0 / (max(1.2, d_anchor_m) ** 2)) * decay
                w_sum += w_i
                rx_sum += w_i * res_x_pct
                ry_sum += w_i * res_y_pct
            if w_sum > 1e-4:
                # Blend smoothly so far-away points (`w_sum` tiny) keep global similarity transform
                blend = min(1.0, w_sum * 18.0)
                raw_x += blend * (rx_sum / w_sum)
                raw_y += blend * (ry_sum / w_sum)
        else:
            raw_x = anchors[0][2] + (u_e / m_per_x)
            raw_y = anchors[0][3] - (u_n / m_per_y)
    else:
        raw_x = anchors[0][2] + (u_e / m_per_x)
        raw_y = anchors[0][3] - (u_n / m_per_y)

    clamped_x = max(2.0, min(98.0, raw_x))
    clamped_y = max(2.0, min(98.0, raw_y))

    # Snap onto nearest walkable road / footpath edge so blue dot stays on real paths!
    rg = build_road_walk_graph(smap)
    nodes_map = rg["nodes_map"]
    edges = rg.get("edges") or []
    snap_x, snap_y = clamped_x, clamped_y
    if edges and len(nodes_map) >= 2:
        best_d = 1e9
        for u_i, v_i, _kind in edges:
            ax, ay = nodes_map[u_i]
            bx, by = nodes_map[v_i]
            vx, vy = bx - ax, by - ay
            l2 = vx * vx + vy * vy
            t = 0.0 if l2 <= 1e-9 else max(0.0, min(1.0, ((clamped_x - ax) * vx + (clamped_y - ay) * vy) / l2))
            px_c, py_c = ax + t * vx, ay + t * vy
            dm = math.hypot((clamped_x - px_c) * m_per_x, (clamped_y - py_c) * m_per_y)
            if dm < best_d:
                best_d = dm
                snap_x, snap_y = px_c, py_c

    # Identify closest building landmark for human reassurance
    near_lbl = "院内通道"
    best_bd = 1e9
    for u in units or []:
        bd = math.hypot((snap_x - float(u.get("map_x") or 50)) * m_per_x, (snap_y - float(u.get("map_y") or 50)) * m_per_y)
        if bd < best_bd:
            best_bd = bd
            near_lbl = f"靠近{str(u['unit_id']).split('-')[0]}号楼"

    acc_clean = max(5.0, min(80.0, float(accuracy_m or 15.0)))
    return {
        "ok": True,
        "x": round(snap_x, 2),
        "y": round(snap_y, 2),
        "accuracy_m": round(acc_clean, 1),
        "accuracy_pct_r": round((acc_clean / span_m) * 100.0, 2),
        "anchor_count": len(anchors),
        "landmark_label": near_lbl,
        "low_signal": acc_clean > 28.0,
    }


def build_sanitized_wayfinding_payload(
    ctx: Any,
    target_unit_id: str,
    origin_gate: str = "",
    origin_unit: str = "",
    origin_xy: Optional[Tuple[float, float]] = None,
    pedestrian_only: bool = False,
    origin_parking: bool = False,
) -> Dict[str, Any]:
    """
    Deterministic `0ms` `¥0` Pure Pedestrian Wayfinding & Heading-Up Turn-by-Turn Engine:
    - Strictly computes how a PERSON walks (`人行最短路线`) to `target_unit`'s `(door_x, door_y)`.
    - Driving routes (`开车寻位`) belong exclusively on the Live Parking page (`看空位并播报`).
    - Auto-selects the shortest-walk entrance gate by default (instead of vehicular `default_gate`),
      annotates every gate pill with its exact walking distance (`m`), and provides a 1-tap
      `parking_origin` (`🅿️ 从停车点走`) for car visitors after parking.
    """
    from app.database import build_road_walk_graph, compute_walk_between_map_points, resolve_unit_door_xy

    smap = ctx.db.get_site_map(include_backdrop=False)
    topo = smap.get("topology") or {}
    aspect = max(0.45, min(2.6, float(smap.get("aspect_ratio") or 1.45)))
    meta_s = smap.get("meta") or {}
    span_m = max(60.0, min(600.0, float(meta_s.get("span_meters") or meta_s.get("estimated_span_meters") or smap.get("estimated_span_meters") or 185.0)))
    world_w = round(100.0 * aspect, 3) if aspect >= 1.0 else 100.0
    world_h = 100.0 if aspect >= 1.0 else round(100.0 / aspect, 3)
    m_per_pct_x = span_m / 100.0
    m_per_pct_y = (span_m / aspect) / 100.0

    units = ctx.db.list_units()
    target_u = next((u for u in units if u["unit_id"] == target_unit_id), None) or (units[0] if units else {"unit_id": target_unit_id, "name": target_unit_id, "map_x": 50.0, "map_y": 30.0})
    door_x, door_y = resolve_unit_door_xy(target_u, topo)

    gates = topo.get("gates") or [{"gate_id": "south", "name": "南门入口", "x": 47.0, "y": 96.5}]
    road_graph = build_road_walk_graph(smap, span_meters=span_m, buildings=units)

    # Precompute true pedestrian walk distance from EVERY gate so gate pills show exact meters & auto-pick shortest!
    gates_enriched: List[Dict[str, Any]] = []
    best_g = gates[0]
    best_gate_m = 1e9
    for g_cand in gates:
        gx_c = float(g_cand.get("x", 47.0))
        gy_c = float(g_cand.get("y", 96.5))
        w_cand = compute_walk_between_map_points(gx_c, gy_c, door_x, door_y, road_graph=road_graph, buildings=units)
        gm = max(3, int(round(float(w_cand.get("walk_meters") or 9999))))
        gid_c = str(g_cand.get("gate_id") or "")
        g_lat = g_cand.get("lat")
        g_lon = g_cand.get("lon")
        has_g_gps = (
            g_lat is not None
            and g_lon is not None
            and str(g_lat).strip() != ""
            and str(g_lon).strip() != ""
        )
        gates_enriched.append(
            {
                "gate_id": gid_c,
                "name": str(g_cand.get("name") or "入口"),
                "x": gx_c,
                "y": gy_c,
                "walk_meters": gm,
                "lat": float(g_lat) if has_g_gps else None,
                "lon": float(g_lon) if has_g_gps else None,
            }
        )
        if gm < best_gate_m:
            best_gate_m = gm
            best_g = g_cand
    for ge in gates_enriched:
        ge["is_nearest"] = ge["gate_id"] == str(best_g.get("gate_id") or "")

    # For car visitors (`not pedestrian_only`), resolve the recommended / nearest parking drop-off point for post-park walking!
    parking_origin_info: Optional[Dict[str, Any]] = None
    if not pedestrian_only:
        pk_x, pk_y, pk_lbl = None, None, ""
        try:
            rec_pk = ctx.recommender.recommend(unit_id=target_u["unit_id"], vehicle_type="sedan", acquire_lock=False)
            dw = rec_pk.get("door_walk_path")
            prim = rec_pk.get("primary")
            if dw and dw.get("target_x") is not None and dw.get("target_y") is not None:
                pk_x, pk_y = float(dw["target_x"]), float(dw["target_y"])
                pk_lbl = str((prim or {}).get("zone_name") or "推荐停车点")
        except Exception:
            pass
        if pk_x is None:
            placed_spots = [sp for sp in ctx.db.list_spots() if sp.get("map_x") is not None and sp.get("spot_type") != "no_parking_zone"]
            if placed_spots:
                near_sp = min(placed_spots, key=lambda s: math.hypot(float(s["map_x"]) - door_x, float(s["map_y"]) - door_y))
                pk_x, pk_y = float(near_sp["map_x"]), float(near_sp["map_y"])
                pk_lbl = "就近停车点"
        if pk_x is not None and pk_y is not None:
            w_pk = compute_walk_between_map_points(pk_x, pk_y, door_x, door_y, road_graph=road_graph, buildings=units)
            parking_origin_info = {
                "label": pk_lbl[:10],
                "x": round(pk_x, 2),
                "y": round(pk_y, 2),
                "walk_meters": max(3, int(round(float(w_pk.get("walk_meters") or 15.0)))),
            }

    # Resolve origin (1: explicit parking spot, 2: explicit xy, 3: reference building, 4: explicit or shortest-walk gate)
    origin_label = "当前位置"
    active_gate_id = ""
    active_origin_kind = "gate"
    if origin_parking and parking_origin_info is not None:
        ox, oy = parking_origin_info["x"], parking_origin_info["y"]
        origin_label = parking_origin_info["label"]
        active_origin_kind = "parking"
    elif origin_xy is not None:
        ox, oy = max(1.0, min(99.0, float(origin_xy[0]))), max(1.0, min(99.0, float(origin_xy[1])))
        origin_label = "您点选的位置"
        active_origin_kind = "custom"
    elif origin_unit:
        ref_u = next((u for u in units if u["unit_id"] == origin_unit), None)
        if ref_u:
            ox, oy = resolve_unit_door_xy(ref_u, topo)
            origin_label = f"{ref_u['unit_id'].split('-')[0]}号楼旁"
            active_origin_kind = "unit"
        else:
            ox, oy = float(best_g.get("x", 47.0)), float(best_g.get("y", 96.5))
            active_gate_id = str(best_g.get("gate_id") or "south")
            origin_label = str(best_g.get("name") or "小区大门")
    else:
        chosen_g = next((g for g in gates if str(g.get("gate_id") or "") == origin_gate), None) if origin_gate else None
        if not chosen_g:
            chosen_g = best_g
        ox, oy = float(chosen_g.get("x", 47.0)), float(chosen_g.get("y", 96.5))
        active_gate_id = str(chosen_g.get("gate_id") or "south")
        origin_label = str(chosen_g.get("name") or "小区入口")

    walk_res = compute_walk_between_map_points(ox, oy, door_x, door_y, road_graph=road_graph, buildings=units)
    raw_pts = walk_res.get("path_points") or [[ox, oy], [door_x, door_y]]
    total_m = max(3, int(round(float(walk_res.get("walk_meters") or 30.0))))

    # Simplify dense 3m sub-nodes into clean turn vertices for human-friendly turn-by-turn steps
    simp_pts: List[List[float]] = [raw_pts[0]]
    for pt in raw_pts[1:-1]:
        px_prev, py_prev = simp_pts[-1]
        seg_m = math.hypot((pt[0] - px_prev) * m_per_pct_x, (pt[1] - py_prev) * m_per_pct_y)
        if seg_m < 4.5:
            continue
        if len(simp_pts) >= 2:
            ax, ay = simp_pts[-2]
            v1x, v1y = (px_prev - ax) * m_per_pct_x, (py_prev - ay) * m_per_pct_y
            v2x, v2y = (pt[0] - px_prev) * m_per_pct_x, (pt[1] - py_prev) * m_per_pct_y
            n1, n2 = math.hypot(v1x, v1y), math.hypot(v2x, v2y)
            if n1 > 0.5 and n2 > 0.5:
                cos_a = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (n1 * n2)))
                if math.degrees(math.acos(cos_a)) < 22.0:
                    simp_pts[-1] = pt
                    continue
        simp_pts.append(pt)
    if math.hypot((raw_pts[-1][0] - simp_pts[-1][0]) * m_per_pct_x, (raw_pts[-1][1] - simp_pts[-1][1]) * m_per_pct_y) >= 1.0 or len(simp_pts) == 1:
        simp_pts.append(raw_pts[-1])

    # Compute 2D cross-product turns in SVG space (`y` points downward: `cross < 0` => Left turn, `cross > 0` => Right turn)
    steps: List[Dict[str, Any]] = []
    turn_points: List[Dict[str, Any]] = []
    first_turn_Action = ""
    first_turn_after_m = 0
    for i in range(len(simp_pts) - 1):
        p0, p1 = simp_pts[i], simp_pts[i + 1]
        ux, uy = (p1[0] - p0[0]) * m_per_pct_x, (p1[1] - p0[1]) * m_per_pct_y
        seg_len = max(2, int(round(math.hypot(ux, uy))))
        if i == 0:
            steps.append({"action": "straight", "icon": "⬆️", "label": f"从{origin_label}直行 {seg_len}m", "meters": seg_len})
        else:
            prev_p = simp_pts[i - 1]
            vx, vy = (p0[0] - prev_p[0]) * m_per_pct_x, (p0[1] - prev_p[1]) * m_per_pct_y
            cross_z = vx * uy - vy * ux
            dot_v = vx * ux + vy * uy
            ang_deg = abs(math.degrees(math.atan2(cross_z, dot_v)))
            if ang_deg < 24.0:
                steps.append({"action": "straight", "icon": "⬆️", "label": f"继续前行 {seg_len}m", "meters": seg_len})
            elif cross_z < 0:
                if not first_turn_Action:
                    first_turn_Action, first_turn_after_m = "left", steps[0]["meters"]
                steps.append({"action": "left", "icon": "↰", "label": f"左转走 {seg_len}m", "meters": seg_len})
                turn_points.append({"x": round(p0[0], 2), "y": round(p0[1], 2), "icon": "↰", "action": "left", "label": "左转"})
            else:
                if not first_turn_Action:
                    first_turn_Action, first_turn_after_m = "right", steps[0]["meters"]
                steps.append({"action": "right", "icon": "↱", "label": f"右转走 {seg_len}m", "meters": seg_len})
                turn_points.append({"x": round(p0[0], 2), "y": round(p0[1], 2), "icon": "↱", "action": "right", "label": "右转"})

    if first_turn_Action == "left":
        headline = f"🚶 步行左转 · 最短 {total_m}m"
        sub_line = f"人行路线：从{origin_label}直行 {first_turn_after_m}m 后左转，即达 {target_u.get('name') or target_unit_id}"
    elif first_turn_Action == "right":
        headline = f"🚶 步行右转 · 最短 {total_m}m"
        sub_line = f"人行路线：从{origin_label}直行 {first_turn_after_m}m 后右转，即达 {target_u.get('name') or target_unit_id}"
    else:
        headline = f"🚶 步行直达 · 约 {total_m}m"
        sub_line = f"人行路线：从{origin_label}顺路直行约 {total_m}m 即达 {target_u.get('name') or target_unit_id}"

    # Heading-Up rotation angle: orient initial travel vector `(dx_svg, dy_svg)` straight UP (`-90°` in SVG coords)
    dx_svg = (simp_pts[1][0] - simp_pts[0][0]) * (world_w / 100.0)
    dy_svg = (simp_pts[1][1] - simp_pts[0][1]) * (world_h / 100.0)
    if math.hypot(dx_svg, dy_svg) > 0.2:
        init_deg = math.degrees(math.atan2(dy_svg, dx_svg))
        heading_deg = round(-90.0 - init_deg, 1)
    else:
        heading_deg = 0.0

    # Sanitized building silhouettes (only building numbers for visual reference & tap-to-relocate, no resident info!)
    sanitized_buildings = []
    seen_bldgs = set()
    for u in units:
        uid = str(u.get("unit_id") or "")
        b_no = uid.split("-")[0]
        is_target = uid == target_u["unit_id"]
        if not is_target and b_no in seen_bldgs:
            continue
        seen_bldgs.add(b_no)
        udx, udy = resolve_unit_door_xy(u, topo)
        sanitized_buildings.append(
            {
                "unit_id": uid,
                "short_label": f"{uid.replace('-', '栋')}单元" if is_target else f"{b_no}栋",
                "is_target": is_target,
                "map_x": float(u.get("map_x") or 50.0),
                "map_y": float(u.get("map_y") or 50.0),
                "map_w": float(u.get("map_w") or 12.0),
                "map_h": float(u.get("map_h") or 6.8),
                "door_x": udx,
                "door_y": udy,
            }
        )

    # Pure pedestrian wayfinding surface: strip parking stall polygons to avoid mixing driving vs walking!
    sanitized_spots: List[Dict[str, Any]] = []

    return {
        "ok": True,
        "pedestrian_only": bool(pedestrian_only),
        "world_w": world_w,
        "world_h": world_h,
        "aspect_ratio": aspect,
        "heading_deg": heading_deg,
        "headline_turn": headline,
        "summary_instruction": sub_line,
        "walk_meters": total_m,
        "eta_minutes": max(1, int(math.ceil(total_m / 68.0))),
        "origin": {
            "label": origin_label,
            "kind": active_origin_kind,
            "gate_id": active_gate_id,
            "x": round(ox, 2),
            "y": round(oy, 2),
        },
        "parking_origin": parking_origin_info,
        "target": {
            "unit_id": target_u["unit_id"],
            "unit_name": target_u.get("name") or target_u["unit_id"],
            "door_x": door_x,
            "door_y": door_y,
        },
        "path_points": raw_pts,
        "turn_steps": steps,
        "turn_points": turn_points,
        "greens": [{"x": float(gr.get("x", 0)), "y": float(gr.get("y", 0)), "w": float(gr.get("w", 0)), "h": float(gr.get("h", 0))} for gr in (topo.get("greens") or [])],
        "gates": gates_enriched,
        "roads": [{"points": r.get("points") or [], "width": float(r.get("width") or 4.4)} for r in (topo.get("roads") or []) if r.get("points")],
        "walkways": [{"points": w.get("points") or []} for w in (topo.get("walkways") or []) if w.get("points")],
        "buildings": sanitized_buildings,
        "spots": sanitized_spots,
    }


_TODAY_LEAD_CACHE: "OrderedDict[str, Tuple[float, str, str]]" = OrderedDict()
_TODAY_LEAD_LOCK = threading.Lock()


def _short_pass_kind_tag(kind_code: str, note: str = "") -> str:
    kc = str(kind_code or "short_visit")
    if kc == "courier":
        return "快递" if "快递" in str(note or "") and "外卖" not in str(note or "") else "外卖"
    return {
        "short_visit": "访客",
        "overnight": "过夜",
        "service": "送货",
        "family_long": "探亲",
    }.get(kc, "访客")


def _strip_nested_parens(label: str) -> str:
    cleaned = re.sub(r"[（(].*?[）)]", "", str(label or "")).strip()
    return cleaned or str(label or "").strip()


def _format_rel_time_cn(
    target_ts: float,
    now_ts: float,
    created_ts: Optional[float] = None,
) -> Tuple[str, bool]:
    diff_s = float(target_ts) - float(now_ts)
    dt_t = datetime.datetime.fromtimestamp(target_ts)
    dt_n = datetime.datetime.fromtimestamp(now_ts)
    day_delta = (dt_t.date() - dt_n.date()).days
    hm = dt_t.strftime("%H:%M")
    if diff_s <= 0:
        mins_ago = max(1, int(round(abs(diff_s) / 60.0)))
        if mins_ago < 60:
            return f"刚到期 {mins_ago} 分钟（可顺延）", True
        return f"已于 {hm} 到期（可顺延）", True

    if day_delta == 0:
        day_lbl = "今日"
    elif day_delta == 1:
        day_lbl = "明日"
    elif day_delta == 2:
        day_lbl = "后日"
    else:
        day_lbl = f"{dt_t.month}月{dt_t.day}日"

    span_s = max(diff_s, float(target_ts) - float(created_ts)) if created_ts else diff_s
    if span_s <= 14.0 * 3600.0:
        is_urg = diff_s <= 2700.0  # <= 45 min for short/service/courier passes
    elif span_s <= 4.0 * 86400.0:
        is_urg = diff_s <= 3.0 * 3600.0  # <= 3h for overnight/weekend passes
    else:
        is_urg = diff_s <= 48.0 * 3600.0  # <= 48h for multi-week family passes

    total_mins = max(1, int(round(diff_s / 60.0)))
    if total_mins < 60:
        return f"{day_lbl} {hm} 到期 · 剩 {total_mins} 分钟", is_urg
    if total_mins < 1440:
        h_part = total_mins // 60
        m_part = total_mins % 60
        rem_txt = f"剩 {h_part} 小时" if m_part == 0 else f"剩 {h_part}小时{m_part:02d}分"
        return f"{day_lbl} {hm} 到期 · {rem_txt}", is_urg

    d_part = total_mins // 1440
    rem_h = (total_mins % 1440) // 60
    if d_part < 3:
        rem_txt = f"剩 {d_part}天{rem_h}小时" if rem_h > 0 else f"剩 {d_part} 天"
        return f"{day_lbl} {hm} 到期 · {rem_txt}", is_urg
    days_round = max(1, int(round(diff_s / 86400.0)))
    return f"{dt_t.month}月{dt_t.day}日 到期 · 剩 {days_round} 天", is_urg


def _synthesize_today_ai_lead(
    ws_id: str,
    fingerprint: str,
    role_cn: str,
    structured_facts: List[str],
    fallback_lead: str,
    allowed_numbers: List[int | float],
    use_ai_lead: bool = True,
    post_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[str, str]:
    """
    Hybrid Today Briefing Lead Synthesizer:
    - Underlying cards & numbers remain 100% exact SQLite facts;
    - Top 1-2 sentence overview is polished by AI (fingerprint-cached 30m) + verified by `verify_voice_llm_facts`,
      falling back in `0ms` to `fallback_lead` when offline, local-only, or if any number drifts!
    """
    if not use_ai_lead or not structured_facts:
        return fallback_lead, "verified_template"

    ckey = f"{ws_id}:{fingerprint}"
    now_m = time.time()
    with _TODAY_LEAD_LOCK:
        hit = _TODAY_LEAD_CACHE.get(ckey)
        if hit and (now_m - hit[0]) <= 1800.0:
            _TODAY_LEAD_CACHE.move_to_end(ckey)
            return hit[1], hit[2]

    cfg = config_manager.get()
    vlm_cfg = cfg.get("vlm") or {}
    if str(vlm_cfg.get("mode") or "hybrid") == "local_only" and post_fn is None:
        return fallback_lead, "verified_template"

    nodes = ai_mesh.resolve_candidate_nodes(vlm_cfg, role="llm") or ai_mesh.resolve_candidate_nodes(vlm_cfg, role="vlm")
    if not nodes:
        return fallback_lead, "verified_template"

    has_budget, _ = config_manager.has_finops_headroom("vlm", cost_cny=0.002, workspace_id=ws_id)
    if not has_budget:
        return fallback_lead, "verified_template"

    from app.security_shield import verify_voice_llm_facts

    node = nodes[0]
    req_url, _api_style, pri_h, fb_h = VisionPipeline.resolve_vlm_request_target(node)
    if not req_url:
        return fallback_lead, "verified_template"
    sys_msg = (
        f"你是社区智慧出行管家，正在为【{role_cn}】撰写手机端『今日与未来7天关注简报』的开篇一句话导语。\n"
        "严格要求：\n"
        "1. 只能依据下方【精确台账事实】，用1到2句温和、精炼、主次分明的自然中文（不超过62字）串联重点；\n"
        "2. 严禁编造或改动任何数字；严禁出现『快照』『态势』『缓存』『额度』『费用』『积分』或任何Markdown符号。"
    )
    usr_msg = "【精确台账事实】\n" + "\n".join(f"- {ln}" for ln in structured_facts[:6])
    http_post = post_fn or requests.post
    try:
        resp = http_post(
            req_url,
            headers=pri_h or fb_h,
            json={
                "model": node.get("model", "gpt-4o-mini"),
                "temperature": 0.15,
                "max_tokens": 130,
                "messages": [
                    {"role": "system", "content": sys_msg},
                    {"role": "user", "content": usr_msg},
                ],
            },
            timeout=(1.5, 3.6),
        )
        if resp.status_code == 200:
            raw_out = str(((resp.json().get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            raw_out = re.sub(r"(?:实时)?(?:态势|现场|视觉)?快照", "现场实况", raw_out)
            raw_out = re.sub(r"(?:AI\s*)?(?:额度|credits|费用)", "", raw_out, flags=re.IGNORECASE).strip()
            clean_txt, fact_ok, _ = verify_voice_llm_facts(raw_out, allowed_numbers)
            if fact_ok and 8 <= len(clean_txt) <= 110:
                config_manager.check_and_consume_finops_budget("vlm", cost_cny=0.002, workspace_id=ws_id)
                with _TODAY_LEAD_LOCK:
                    _TODAY_LEAD_CACHE[ckey] = (now_m, clean_txt, "ai_verified")
                    while len(_TODAY_LEAD_CACHE) > 256:
                        _TODAY_LEAD_CACHE.popitem(last=False)
                return clean_txt, "ai_verified"
    except Exception:
        pass

    return fallback_lead, "verified_template"


def build_role_today_briefing(
    ctx: Any,
    role_hint: str = "auto",
    unit_id: str = "",
    invite_token: str = "",
    tenant_token: str = "",
    host_verify_token: str = "",
    patrol_authed: bool = False,
    my_invite_tokens: Optional[List[str]] = None,
    prefs: Optional[Dict[str, Any]] = None,
    use_ai_lead: bool = True,
    now_ts: Optional[float] = None,
    post_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Role-Aware Outlook-Style "Today & Next 7 Days" Briefing Engine (`owner` / `tenant` / `visitor` / `courier` / `patrol`):
    - Enforces strict household isolation (`Redline #3`): neighbors in the same unit NEVER see each other's passes/plates!
    - Combines 100% exact SQLite timelines/KPIs with an optional fact-checked AI overview sentence.
    """
    now = float(now_ts if now_ts is not None else time.time())
    dt_now = datetime.datetime.fromtimestamp(now)
    wk_names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    date_label = f"{dt_now.month}月{dt_now.day}日 {wk_names[dt_now.weekday()]}"
    hr = dt_now.hour
    if 6 <= hr < 11:
        greeting, time_window = "早上好", "morning"
    elif 11 <= hr < 14:
        greeting, time_window = "中午好", "midday"
    elif 14 <= hr < 18:
        greeting, time_window = "下午好", "afternoon"
    elif 18 <= hr < 22:
        greeting, time_window = "晚上好", "evening"
    else:
        greeting, time_window = "夜深了", "quiet"

    prefs_clean = prefs if isinstance(prefs, dict) else {}
    focus_ev = bool(prefs_clean.get("focus_ev", False))
    hide_offers = bool(prefs_clean.get("hide_offers", False))
    sort_by = "latest" if str(prefs_clean.get("sort_by") or "") == "latest" else "priority"
    custom_note = "".join(ch for ch in str(prefs_clean.get("custom_note") or "") if ch.isprintable()).strip()[:48]

    vp_mgr: VisitorPassManager = ctx.visitor_passes
    ws_id = getattr(ctx, "workspace_id", "default")
    comm_short = re.split(r"[·.．\s]+", str(ctx.community_name() or "本小区").strip())[0] or "本小区"

    # Check active property emergency notice (`AD_PATROL_EMERGENCY`)
    active_notice: Optional[Dict[str, Any]] = None
    try:
        em_camp = ctx.db.get_ad_campaign("AD_PATROL_EMERGENCY")
        if em_camp and bool(em_camp.get("enabled")):
            active_notice = em_camp
    except Exception:
        active_notice = None

    # Resolve effective actor role strictly from verified credentials
    guest_rec = vp_mgr.get_by_invite_token(invite_token, now_ts=now) if invite_token else None
    tenant_rec = vp_mgr.get_tenant_by_token(tenant_token, now_ts=now) if tenant_token else None
    host_sess = vp_mgr.verify_host_token(host_verify_token, now_ts=now) if host_verify_token else None

    if role_hint == "patrol" and patrol_authed:
        role = "patrol"
    elif guest_rec:
        role = "courier" if bool(guest_rec.get("pedestrian_only")) else "visitor"
    elif tenant_rec:
        role = "tenant"
    else:
        role = "owner"

    units = ctx.db.list_units()
    default_uid = units[0]["unit_id"] if units else "1-1"
    eff_uid = str(unit_id or "").strip() or default_uid
    if guest_rec:
        eff_uid = str(guest_rec["unit_id"])
    elif tenant_rec:
        eff_uid = str(tenant_rec["unit_id"])
    elif host_sess and not unit_id:
        eff_uid = str(host_sess["unit_id"])
    u_obj = next((u for u in units if u["unit_id"] == eff_uid), None)
    u_name = str((u_obj or {}).get("name") or eff_uid)

    cards: List[Dict[str, Any]] = []
    kpis: List[Dict[str, Any]] = []
    facts_for_ai: List[str] = []
    allowed_nums: List[int | float] = [dt_now.month, dt_now.day]
    priority_attention_cnt = 0

    # ==================== ROLE 5: PROPERTY PATROL / GATE GUARD ====================
    if role == "patrol":
        board = build_auto_inspection_board(ctx)
        open_tickets = ctx.telemetry.list_governance_tickets(only_open=True)
        recent_passes = vp_mgr.list_recent_passes(include_patrol_pii=True, limit=40)
        active_passes = [p for p in recent_passes if p.get("status") not in ("EXPIRED", "REVOKED")]
        unbound_vehicles = [p for p in active_passes if not p.get("pedestrian_only") and not p.get("plate_number")]
        expiring_soon_passes = [p for p in active_passes if 0 < float(p.get("valid_until", 0)) - now <= 7200]
        survey_list = vp_mgr.list_field_survey_tokens(now_ts=now)

        tot_free = int(board.get("total_effective_free") or 0)
        tot_cap = int(board.get("total_capacity") or 0)
        t_cnt = len(open_tickets)
        v_cnt = len(active_passes)
        allowed_nums.extend([tot_free, tot_cap, t_cnt, v_cnt, len(unbound_vehicles), len(expiring_soon_passes)])

        kpis = [
            {
                "label": "待处置巡检异常",
                "value": str(t_cnt),
                "unit": "项",
                "sub": "全绿畅通" if t_cnt == 0 else "请展开巡检看板处置",
                "tone": "emerald" if t_cnt == 0 else "amber",
            },
            {
                "label": "今日有效来访单",
                "value": str(v_cnt),
                "unit": "单",
                "sub": f"待补绑车牌 {len(unbound_vehicles)} 单 · 全院余 {tot_free}/{tot_cap} 位",
                "tone": "accent",
            },
        ]
        if t_cnt > 0:
            priority_attention_cnt += t_cnt
            facts_for_ai.append(f"当前院内有 {t_cnt} 项违停或霸位待办需要处置")
            cards.append(
                {
                    "card_id": "patrol_tickets",
                    "topic": "parking",
                    "priority": 100,
                    "ts": now,
                    "time_ago": "当班急办",
                    "badge": "自动巡检告警",
                    "tone": "amber",
                    "title": f"{t_cnt} 项车位异常待现场核实恢复",
                    "body": "；".join(str(t.get("summary") or "") for t in open_tickets[:2]),
                    "source_label": f"源 · 智巡台账 · {t_cnt}",
                    "timeline": [],
                    "metrics": [],
                    "copilot_action": {"type": "open_fold", "target": "kanban", "label": "展开巡检看板一键恢复"},
                }
            )
        if v_cnt > 0:
            if unbound_vehicles or expiring_soon_passes:
                priority_attention_cnt += 1
            facts_for_ai.append(f"今日在途有效访客通行码共 {v_cnt} 单，其中 {len(unbound_vehicles)} 单未绑车牌")
            tl_p = []
            for p in (unbound_vehicles + expiring_soon_passes)[:3]:
                when_s, urg_b = _format_rel_time_cn(float(p["valid_until"]), now)
                tl_p.append(
                    {
                        "when": when_s,
                        "what": f"码 {p['pass_code']} · 访 {p['unit_name']}（{p.get('plate_number') or '到岗待拍牌'}）",
                        "urgent": urg_b,
                    }
                )
            cards.append(
                {
                    "card_id": "patrol_visitors",
                    "topic": "pass_lease",
                    "priority": 88,
                    "ts": now - 60,
                    "time_ago": "门岗关注",
                    "badge": "今日来访台账",
                    "tone": "accent",
                    "title": f"在途有效通行 {v_cnt} 单（未绑车牌 {len(unbound_vehicles)} 单）",
                    "body": "未绑车牌的短访车辆抵达门岗时，可直接拨轮验4位码或点「拍牌/选图」秒级补绑放行。",
                    "source_label": f"源 · 门岗预约单 · {v_cnt}",
                    "timeline": tl_p,
                    "metrics": [],
                    "copilot_action": {"type": "open_fold", "target": "gate", "label": "前往门岗拨轮核验"},
                }
            )
        if active_notice:
            priority_attention_cnt += 1
            facts_for_ai.append(f"全站正置顶广播：{active_notice['title']}")
            cards.append(
                {
                    "card_id": "patrol_active_notice",
                    "topic": "notice",
                    "priority": 82,
                    "ts": float(active_notice.get("updated_at") or now),
                    "time_ago": "全站置顶中",
                    "badge": "院内急事广播",
                    "tone": "amber",
                    "title": str(active_notice["title"]),
                    "body": "该通知正在全体业主寻位首页置顶展示；若现场已恢复正常可一键撤下。",
                    "source_label": "源 · 物业广播台账",
                    "timeline": [],
                    "metrics": [],
                    "copilot_action": {"type": "clear_notice", "label": "现场已恢复 · 撤下置顶广播"},
                }
            )
        if survey_list:
            s0 = survey_list[0]
            allowed_nums.append(int(s0["remaining_hours"]))
            cards.append(
                {
                    "card_id": "patrol_surveys",
                    "topic": "pass_lease",
                    "priority": 65,
                    "ts": now - 300,
                    "time_ago": "本周有效",
                    "badge": "工程踩点专链",
                    "tone": "neutral",
                    "title": f"{len(survey_list)} 条现场门位校准专链生效中（剩 {s0['remaining_hours']} 小时）",
                    "body": "外勤校准完成后系统将按有效时限自动熔断。",
                    "source_label": "源 · 空间校准凭证",
                    "timeline": [],
                    "metrics": [],
                    "copilot_action": None,
                }
            )

        fb_lead = (
            f"{greeting}！当前院内净余 {tot_free} 位，"
            + (f"有 {t_cnt} 项违停/霸位待处置，" if t_cnt > 0 else "自动巡检全绿畅通，")
            + f"今日有效来访单 {v_cnt} 笔。"
        )
        lead_txt, lead_src = _synthesize_today_ai_lead(
            ws_id,
            hashlib.sha256(json.dumps([t_cnt, v_cnt, len(unbound_vehicles), bool(active_notice), tot_free]).encode()).hexdigest()[:16],
            "物业管家",
            facts_for_ai,
            fb_lead,
            allowed_nums,
            use_ai_lead=use_ai_lead,
            post_fn=post_fn,
        )
        return {
            "ok": True,
            "role": "patrol",
            "role_label": "物业当班简报",
            "date_label": date_label,
            "greeting": greeting,
            "time_window": time_window,
            "suppress_auto_popup": True,
            "fingerprint": hashlib.sha256(f"patrol:{t_cnt}:{v_cnt}:{bool(active_notice)}".encode()).hexdigest()[:16],
            "unread_priority_count": priority_attention_cnt,
            "summary_lead": lead_txt,
            "summary_source": lead_src,
            "kpis": kpis,
            "topics": [{"id": "all", "label": "全部", "count": len(cards)}],
            "cards": cards,
            "copilot_starters": [],
        }

    # ==================== ROLE 4: COURIER (`pedestrian_only=True`) ====================
    if role == "courier" and guest_rec:
        when_c, _ = _format_rel_time_cn(float(guest_rec["valid_until"]), now)
        return {
            "ok": True,
            "role": "courier",
            "role_label": "骑手极速寻楼卡",
            "date_label": date_label,
            "greeting": greeting,
            "time_window": time_window,
            "suppress_auto_popup": True,
            "fingerprint": f"courier:{guest_rec['pass_code']}",
            "unread_priority_count": 0,
            "summary_lead": f"送达 {guest_rec['unit_name']} · 门岗出示 {guest_rec['pass_code']} 即可入园（{when_c}）。",
            "summary_source": "verified_template",
            "kpis": [],
            "topics": [{"id": "all", "label": "全部", "count": 0}],
            "cards": [],
            "copilot_starters": [
                {"label": "播报去单元门最短路线", "action": "speak_route"},
            ],
        }

    # Live Parking Recommendation for `eff_uid` (shared by Owner, Tenant, and Car Visitor)
    veh_pref = "ev" if focus_ev else "sedan"
    rec_live = ctx.recommender.recommend(unit_id=eff_uid, vehicle_type=veh_pref, acquire_lock=False)
    tot_free_u = int(rec_live.get("tag_effective_free") if rec_live.get("tag_filter") else (rec_live.get("primary") or {}).get("effective_free") or 0)
    yard_free = sum(
        max(0, int(sp.get("free_units") or (1 if str(sp.get("status")).upper() == "FREE" else 0)))
        for sp in ctx.db.list_spots()
        if sp.get("camera_id") and sp.get("camera_id") != "UNASSIGNED" and sp.get("spot_type") != "no_parking_zone"
    )
    ev_free_cnt = sum(
        1
        for sp in ctx.db.list_spots()
        if sp.get("camera_id")
        and sp.get("camera_id") != "UNASSIGNED"
        and str(sp.get("status")).upper() == "FREE"
        and (sp.get("is_ev") or "ev_charging" in (sp.get("tags") or []))
    )
    prim_z = rec_live.get("primary")
    prim_name = str(prim_z.get("zone_name") or "就近停车带") if prim_z else "院内车位暂满"
    prim_free = int(prim_z.get("effective_free") or 0) if prim_z else 0
    prim_walk = int(round(float(prim_z.get("walk_meters") or prim_z.get("distance_m") or 0))) if prim_z else 0
    allowed_nums.extend([yard_free, ev_free_cnt, prim_free, prim_walk])

    # ==================== ROLE 3: CAR VISITOR (`?visit=`) ====================
    u_short = _strip_nested_parens(u_name)
    if role == "visitor" and guest_rec:
        when_v, urg_v = _format_rel_time_cn(float(guest_rec["valid_until"]), now)
        plate_v = str(guest_rec.get("plate_number") or "")
        if not plate_v or urg_v:
            priority_attention_cnt += 1
        facts_for_ai.append(f"来访 {u_short} 通行码 {guest_rec['pass_code']} {when_v}，{'已绑车牌' if plate_v else '尚未绑定车牌'}")
        if prim_z:
            facts_for_ai.append(f"院内共余 {yard_free} 位，推荐停 {prim_name}（余 {prim_free} 位，下车步行 {prim_walk} 米）")
        if active_notice:
            priority_attention_cnt += 1
            facts_for_ai.append(f"物业提醒：{active_notice['title']}")
            cards.append(
                {
                    "card_id": "vis_notice",
                    "topic": "notice",
                    "priority": 98,
                    "ts": float(active_notice.get("updated_at") or now),
                    "time_ago": "物业提醒",
                    "badge": "院内通知",
                    "tone": "amber",
                    "title": str(active_notice["title"]),
                    "body": "进场停放请留意现场引导。",
                    "source_label": "源 · 物业服务中心",
                    "timeline": [],
                    "metrics": [],
                    "copilot_action": None,
                }
            )
        park_line = (
            f"当前推荐停 {prim_name}（余 {prim_free} 位，步 {prim_walk} 米）"
            if prim_z
            else "当前院内地面车位暂满，建议留意周边临停引导"
        )
        cards.append(
            {
                "card_id": f"vis_pass_{guest_rec['pass_code']}",
                "topic": "pass_lease",
                "priority": 95,
                "ts": float(guest_rec.get("created_at") or now),
                "time_ago": when_v,
                "badge": "来访行程",
                "tone": "amber" if not plate_v else "emerald",
                "title": f"受访 {u_short} · 码 {guest_rec['pass_code']}" + (f" · {plate_v}" if plate_v else ""),
                "body": f"{park_line}；{'门岗支持自动识牌放行' if plate_v else '提前绑车牌可免摇窗报码'}。",
                "source_label": "源 · 来访通行证",
                "timeline": [],
                "metrics": [],
                "copilot_action": (
                    {"type": "jump_visitor_bind", "label": "绑定来访车牌"}
                    if not plate_v
                    else {"type": "jump_live_map", "label": "查看推荐空位与路线"}
                ),
            }
        )
        fb_vis = f"{greeting}！欢迎来访{comm_short}{u_short}，{park_line}。"
        fp_vis = hashlib.sha256(f"vis:{guest_rec['pass_code']}:{plate_v}:{urg_v}:{bool(active_notice)}".encode()).hexdigest()[:16]
        lead_v, src_v = _synthesize_today_ai_lead(
            ws_id, fp_vis, f"{u_short}访客", facts_for_ai, fb_vis, allowed_nums, use_ai_lead=use_ai_lead, post_fn=post_fn
        )
        return {
            "ok": True,
            "role": "visitor",
            "role_label": f"{u_short} · 来访简报",
            "date_label": date_label,
            "greeting": greeting,
            "time_window": time_window,
            # Visitor link (`?visit=...`) already opens directly onto the VIP Pass card — never cover it with an auto-popup!
            "suppress_auto_popup": True,
            "fingerprint": fp_vis,
            "unread_priority_count": 1 if active_notice else 0,
            "summary_lead": lead_v,
            "summary_source": src_v,
            "kpis": [],
            "topics": [{"id": "all", "label": "全部", "count": len(cards)}],
            "cards": cards,
            "copilot_starters": [
                {"label": "播报推荐车位与路线", "action": "speak_live"},
                {"label": "停好车怎么去单元门", "action": "open_walk_guide"},
            ],
        }

    # ==================== ROLE 1 & 2: OWNER & TENANT ====================
    # 1) Property Emergency Broadcast Card (`notice`)
    if active_notice:
        priority_attention_cnt += 1
        facts_for_ai.append(f"物业实时通知：{active_notice['title']}")
        cards.append(
            {
                "card_id": "notice_emergency",
                "topic": "notice",
                "priority": 100,
                "ts": float(active_notice.get("updated_at") or now),
                "time_ago": "物业置顶",
                "badge": "院内重要通知",
                "tone": "amber",
                "title": str(active_notice["title"]),
                "body": f"{active_notice.get('subtitle') or '物业服务中心实时发布'}，回家停车请提前留意。",
                "source_label": "源 · 物业服务中心",
                "timeline": [],
                "metrics": [],
                "copilot_action": {
                    "type": "ask_copilot",
                    "label": "问管家现在停哪最稳妥",
                    "prompt": f"今天有「{active_notice['title']}」，回{u_name}停哪排最合适？",
                },
            }
        )

    # 2) Household-Scoped Passes & Tenant Lease Timeline (`pass_lease` — STRICTLY isolated to caller's tokens!)
    my_passes = vp_mgr.get_passes_by_invite_tokens(my_invite_tokens or [], now_ts=now)
    timeline_items: List[Dict[str, Any]] = []
    extendable_tok = ""

    # Tenant's own lease delegation check
    if role == "tenant" and tenant_rec:
        rem_days = int(tenant_rec.get("remaining_days") or 0)
        allowed_nums.append(rem_days)
        has_plate_t = bool(tenant_rec.get("plates"))
        has_phone_t = bool(tenant_rec.get("has_phone"))
        if rem_days <= 14 or not has_plate_t or not has_phone_t:
            priority_attention_cnt += 1
        dt_lease = datetime.datetime.fromtimestamp(float(tenant_rec["valid_until"]))
        lease_when = f"{dt_lease.month}月{dt_lease.day}日 到期（剩 {rem_days} 天）"
        timeline_items.append(
            {
                "when": lease_when,
                "what": f"{u_name} · 我的租客通行与邀客授权",
                "urgent": rem_days <= 7,
            }
        )
        facts_for_ai.append(f"您的 {u_name} 租客通行授权剩余 {rem_days} 天" + ("" if has_plate_t else "，尚未登记车牌与挪车电话"))
        if not has_plate_t or not has_phone_t:
            timeline_items.insert(
                0,
                {
                    "when": "建议今日完善",
                    "what": "尚未登记租客车牌或挪车电话（登记后挪车直联您本人）",
                    "urgent": True,
                },
            )

    # Verified Landlord's unit tenant delegations check (`<= 14` days warning or active summary, zero tenant full phone!)
    if role == "owner" and host_sess and str(host_sess.get("unit_id") or "") == eff_uid:
        unit_delegs = [
            d for d in vp_mgr.list_unit_delegations(eff_uid, now_ts=now) if d.get("status") == "ACTIVE"
        ]
        for dg in unit_delegs[:3]:
            rdays = int(dg.get("remaining_days") or 0)
            allowed_nums.append(rdays)
            dt_d = datetime.datetime.fromtimestamp(float(dg["valid_until"]))
            is_urg_d = rdays <= 7
            if is_urg_d:
                priority_attention_cnt += 1
                facts_for_ai.append(f"{u_name} 的租客授权将于 {rdays} 天后到期")
            timeline_items.append(
                {
                    "when": f"{dt_d.month}月{dt_d.day}日 到期（剩 {rdays} 天）",
                    "what": f"租客授权 · {dg.get('tenant_label') or '本户租客'}",
                    "urgent": is_urg_d,
                }
            )

    for mp in my_passes[:5]:
        when_mp, urg_mp = _format_rel_time_cn(float(mp["valid_until"]), now, created_ts=mp.get("created_at"))
        if urg_mp:
            priority_attention_cnt += 1
            if not extendable_tok and not mp.get("pedestrian_only"):
                extendable_tok = str(mp["invite_token"])
        p_kind_mp = str(mp.get("pass_kind") or "short_visit")
        ext_hrs_mp = 24 if p_kind_mp in ("overnight", "family_long") else 4
        ext_lbl_mp = "延期1天" if ext_hrs_mp == 24 else "延期4小时"
        short_kind = _short_pass_kind_tag(p_kind_mp, mp.get("note", ""))
        pl_suffix = f" · {mp['plate_masked']}" if mp.get("plate_masked") else ""
        timeline_items.append(
            {
                "when": when_mp,
                "what": f"{short_kind} · {mp['pass_code']}{pl_suffix}",
                "kind_tag": short_kind,
                "pass_code": mp["pass_code"],
                "plate_masked": mp.get("plate_masked") or "",
                "urgent": urg_mp,
                "invite_token": mp["invite_token"],
                "valid_until": float(mp["valid_until"]),
                "can_extend": not bool(mp.get("pedestrian_only")),
                "extend_hours": ext_hrs_mp,
                "extend_label": ext_lbl_mp,
                "action_type": "extend_pass" if not bool(mp.get("pedestrian_only")) else "",
            }
        )
    if my_passes:
        allowed_nums.append(len(my_passes))
        urg_p_cnt = sum(1 for x in timeline_items if x.get("urgent") and x.get("invite_token"))
        allowed_nums.append(urg_p_cnt)
        facts_for_ai.append(
            f"您名下有 {len(my_passes)} 张来访通行码"
            + (f"，其中 {urg_p_cnt} 张即将或刚到期" if urg_p_cnt else "")
        )

    if timeline_items:
        urg_total = sum(1 for x in timeline_items if x.get("urgent"))
        has_inline_extend = any(x.get("can_extend") for x in timeline_items)
        if role == "tenant" and tenant_rec and int(tenant_rec.get("remaining_days") or 99) <= 7:
            act_obj: Optional[Dict[str, Any]] = {"type": "copy_lease_renew", "label": "复制续期提醒发给房东"}
        elif role == "tenant" and tenant_rec and (not tenant_rec.get("plates") or not tenant_rec.get("has_phone")):
            act_obj = {"type": "open_tenant_self", "label": "补充我的车牌与挪车电话"}
        elif extendable_tok and not has_inline_extend:
            act_obj = {"type": "extend_pass", "label": "顺延访客码 4 小时", "invite_token": extendable_tok}
        else:
            act_obj = None

        cards.append(
            {
                "card_id": "household_schedule_timeline",
                "topic": "pass_lease",
                "priority": 92 if urg_total > 0 else 72,
                "ts": now - 30,
                "time_ago": "今日与近7天",
                "badge": "本户通行与授权",
                "tone": "amber" if urg_total > 0 else "accent",
                "title": (
                    f"{len(timeline_items)} 项通行安排（{urg_total} 项即将到期）"
                    if urg_total > 0
                    else f"{len(timeline_items)} 项通行与授权生效中"
                ),
                "body": "",
                "source_label": f"源 · 本机凭证台账 · {len(timeline_items)} 项",
                "timeline": timeline_items[:5],
                "metrics": [],
                "copilot_action": act_obj,
            }
        )

    # 3) Keep Today concise: top summary & KPIs ALREADY show live parking, so omit duplicate `parking_live` card!
    facts_for_ai.append(
        f"回 {u_name} 当前全院净余 {yard_free} 位"
        + (f"，优先推荐 {prim_name}（余 {prim_free} 位，步行 {prim_walk} 米）" if prim_z else "，院内车位暂满")
        + (f"，空闲充电车位 {ev_free_cnt} 个" if ev_free_cnt > 0 else "")
    )

    # 4) Curated Community Perks (`perks` — obeys Stage 1/2/3 switches & `hide_offers` user customization!)
    if not hide_offers:
        try:
            ad_sel = ctx.ads.select_for_voice_18791(
                unit_id=eff_uid,
                vehicle_type=veh_pref,
                total_effective_free=yard_free,
                now_dt=dt_now,
            )
            perks = [
                p for p in (ad_sel.get("portal_items") or [])
                if not p.get("is_public_notice") and p.get("campaign_id") != "AD_PATROL_EMERGENCY"
            ]
            if perks:
                pk0 = perks[0]
                cards.append(
                    {
                        "card_id": f"perk_{pk0['campaign_id']}",
                        "topic": "perks",
                        "priority": 55,
                        "ts": now - 600,
                        "time_ago": "社区精选",
                        "badge": pk0.get("advertiser_name") or "周边车主礼遇",
                        "tone": "neutral",
                        "title": str(pk0.get("title") or "车主专享服务"),
                        "body": str(pk0.get("subtitle") or "点击查看详情或预约错峰权益。"),
                        "source_label": "源 · 社区合作精选",
                        "timeline": [],
                        "metrics": [],
                        "copilot_action": {
                            "type": "open_ad_perk",
                            "label": pk0.get("offer_text") or "查看礼遇详情",
                            "campaign_id": pk0["campaign_id"],
                            "ad": pk0,
                        },
                    }
                )
        except Exception:
            pass

    if sort_by == "latest":
        cards.sort(key=lambda c: float(c.get("ts") or 0.0), reverse=True)
    else:
        cards.sort(key=lambda c: int(c.get("priority") or 0), reverse=True)

    topic_defs = [
        ("all", "全部"),
        ("notice", "物业通知"),
        ("pass_lease", "通行与租约"),
        ("parking", "车位与充电"),
        ("perks", "精选礼遇"),
    ]
    topics_out = []
    for tid, tlbl in topic_defs:
        cnt = len(cards) if tid == "all" else sum(1 for c in cards if c["topic"] == tid)
        if tid == "all" or cnt > 0:
            topics_out.append({"id": tid, "label": tlbl, "count": cnt})

    # Omit redundant giant KPI boxes on Owner/Tenant (top bar already shows `余 X` and cards show exact items!)
    kpis = []

    if custom_note:
        facts_for_ai.append(f"住户个人关注偏好：{custom_note}")

    lead_parts = [f"{greeting}！"]
    if active_notice:
        lead_parts.append(f"今日院内有「{active_notice['title']}」提醒；")
    if priority_attention_cnt > (1 if active_notice else 0):
        lead_parts.append("您有即将到期的通行或租约事项待确认；")
    if prim_z:
        lead_parts.append(f"回{u_name}优先推荐{prim_name}（净余 {prim_free} 位，步行 {prim_walk} 米）。")
    else:
        lead_parts.append(f"目前{comm_short}监测车位已满，建议留意周边临停引导。")
    fb_owner_lead = "".join(lead_parts)

    fp_raw = json.dumps(
        {
            "r": role,
            "u": eff_uid,
            "n": active_notice["title"] if active_notice else "",
            "tl": [(x["when"], x["what"]) for x in timeline_items[:3]],
            "pf": prim_free,
            "yf": yard_free,
            "ev": focus_ev,
            "cn": custom_note,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    fp_hash = hashlib.sha256(fp_raw.encode("utf-8")).hexdigest()[:16]
    role_cn_lbl = "本户租客" if role == "tenant" else f"{u_name}业主"
    final_lead, final_src = _synthesize_today_ai_lead(
        ws_id,
        fp_hash,
        role_cn_lbl,
        facts_for_ai,
        fb_owner_lead,
        allowed_nums,
        use_ai_lead=use_ai_lead,
        post_fn=post_fn,
    )

    short_u = re.sub(r"[（(].*?[）)]", "", u_name).strip() or eff_uid
    starters = [
        {"label": "今日提醒", "action": "speak_today"},
        {"label": f"回{short_u}停哪", "action": "ask", "query": f"现在回{short_u}停哪排最近？"},
        {"label": "安排访客来访", "action": "arrange_pass", "sample": f"今天下午鄂A88990来{short_u}探亲"},
    ]
    if role == "tenant":
        starters[2] = {"label": "发外卖寻楼码", "action": "arrange_pass", "sample": f"发一个{short_u}的外卖闪送码"}

    # Auto-popup policy: only during 07:00-21:59 when there is at least 1 priority item (notice / expiring pass / lease / full lot)
    should_suppress_popup = (time_window == "quiet") or (priority_attention_cnt == 0 and yard_free > 0)

    return {
        "ok": True,
        "role": role,
        "role_label": "租客 · 今日与近7天" if role == "tenant" else f"{comm_short} · 今日与近7天",
        "unit_id": eff_uid,
        "unit_name": u_name,
        "date_label": date_label,
        "greeting": greeting,
        "time_window": time_window,
        "suppress_auto_popup": should_suppress_popup,
        "fingerprint": fp_hash,
        "unread_priority_count": priority_attention_cnt,
        "summary_lead": final_lead,
        "summary_source": final_src,
        "kpis": kpis,
        "topics": topics_out,
        "cards": cards,
        "copilot_starters": starters,
    }


def _read_camera_frame_ram(ctx: Any, camera_id: str) -> bytes:
    """Pull or read latest camera frame bytes in RAM (`0` disk writes) for 1-click gate/yard OCR."""
    cid = str(camera_id or "").strip()
    if not cid:
        return b""
    cam_blobs = ctx.db.get_camera(cid, include_blobs=True)
    if not cam_blobs:
        return b""
    for k in ("latest_frame_jpeg_b64", "full_frame_jpeg_b64", "template_jpeg_b64"):
        raw_b64 = str(cam_blobs.get(k) or "").strip()
        if raw_b64:
            if "," in raw_b64:
                raw_b64 = raw_b64.split(",", 1)[1]
            try:
                return base64.b64decode(raw_b64)
            except Exception:
                continue
    return b""


def plates_fuzzy_equivalent(p1: str, p2: str) -> bool:
    """Allow at most 1 classic camera OCR character confusion (`0/D`, `8/B`, etc.) of equal length."""
    a = normalize_cn_plate(p1)
    b = normalize_cn_plate(p2)
    if not a or not b or len(a) != len(b):
        return False
    if a == b:
        return True
    if a[0] != b[0]:  # Province character must match
        return False
    diffs = 0
    for ca, cb in zip(a[1:], b[1:]):
        if ca == cb:
            continue
        same_grp = any(ca in grp and cb in grp for grp in _OCR_CONFUSION_GROUPS)
        if not same_grp:
            return False
        diffs += 1
        if diffs > 1:
            return False
    return True


def _is_safe_public_webhook_url(url: str) -> bool:
    """Block loopback/link-local/RFC1918/IMDS SSRF targets unless explicitly allowed in dev."""
    parsed = urlparse(str(url or "").strip())
    if (parsed.scheme or "").lower() not in ("https", "http"):
        return False
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "metadata.google.internal"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_reserved:
            return False
    except ValueError:
        pass
    return True


def dispatch_property_alert_webhook(
    webhook_url: str,
    title: str,
    lines: List[str],
    post_fn: Optional[Callable[..., Any]] = None,
) -> bool:
    """Send property alert to WeCom / DingTalk / Feishu / generic JSON webhook."""
    clean_url = str(webhook_url or "").strip()
    if not clean_url:
        return False
    if post_fn is None and not _is_safe_public_webhook_url(clean_url):
        return False

    text_body = f"【{title}】\n" + "\n".join(f"• {ln}" for ln in lines if ln)
    low = clean_url.lower()
    if "qyapi.weixin.qq.com" in low:
        payload: Dict[str, Any] = {"msgtype": "text", "text": {"content": text_body}}
    elif "oapi.dingtalk.com" in low:
        payload = {"msgtype": "text", "text": {"content": text_body}}
    elif "feishu.cn" in low or "larksuite.com" in low:
        payload = {"msg_type": "text", "content": {"text": text_body}}
    else:
        payload = {"event": "property_parking_alert", "title": title, "message": text_body, "ts": time.time()}

    sender = post_fn or requests.post
    try:
        r = sender(clean_url, json=payload, timeout=(1.5, 4.0))
        return bool(200 <= getattr(r, "status_code", 0) < 300)
    except Exception:
        return False


class GateAdapterHook:
    """Zero-coupling extension point for future community barrier-gate / LPR hardware integration."""

    def on_pass_activated(self, pass_rec: Dict[str, Any]) -> None:
        return

    def on_gate_admitted(self, pass_rec: Dict[str, Any], method: str = "code") -> None:
        return

    def on_pass_revoked(self, pass_rec: Dict[str, Any]) -> None:
        return


def compute_pass_valid_until(pass_kind: str, duration_key: str, now_ts: Optional[float] = None) -> Tuple[float, str]:
    now = float(now_ts if now_ts is not None else time.time())
    dt = datetime.datetime.fromtimestamp(now)
    k_meta = VISITOR_PASS_KINDS.get(pass_kind) or VISITOR_PASS_KINDS["short_visit"]
    dur_list = k_meta["durations"]
    chosen = next((d for d in dur_list if d["key"] == duration_key), dur_list[0])
    dkey = chosen["key"]

    if dkey == "today":
        end_dt = dt.replace(hour=23, minute=59, second=59, microsecond=0)
        if (end_dt.timestamp() - now) < 3600:
            end_dt += datetime.timedelta(hours=4)
        return end_dt.timestamp(), chosen["label"]
    if dkey == "daytime":
        end_dt = dt.replace(hour=18, minute=30, second=0, microsecond=0)
        if end_dt.timestamp() <= now + 1800:
            end_dt = datetime.datetime.fromtimestamp(now + 4 * 3600)
        return end_dt.timestamp(), chosen["label"]
    if chosen.get("minutes"):
        mins = max(10, int(chosen["minutes"]))
        return now + mins * 60.0, chosen["label"]
    hours = max(1, int(chosen.get("hours") or 4))
    return now + hours * 3600.0, chosen["label"]


class VisitorPassManager:
    """Thread-safe Visitor Pass, Gate Verification & RAM-Only Plate OCR Service."""

    def __init__(
        self,
        database: Any,
        workspace_id_getter: Callable[[], str],
        gate_hook: Optional[GateAdapterHook] = None,
    ) -> None:
        self.db = database
        self._ws_id = workspace_id_getter
        self.gate_hook = gate_hook or GateAdapterHook()
        self._lock = threading.RLock()
        self._cached_hmac_secret: Optional[bytes] = None
        self._idempotency_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}

    def _get_hmac_secret(self) -> bytes:
        if self._cached_hmac_secret is not None:
            return self._cached_hmac_secret
        with self._lock, self.db._connect() as conn:
            row = conn.execute(
                "SELECT value_json FROM ad_settings WHERE setting_key = '_owner_hmac_secret_v1'"
            ).fetchone()
            if row and row["value_json"]:
                try:
                    sec_hex = json.loads(row["value_json"]).get("hex", "")
                    if len(sec_hex) >= 32:
                        self._cached_hmac_secret = bytes.fromhex(sec_hex)
                        return self._cached_hmac_secret
                except Exception:
                    pass
            fresh = secrets.token_bytes(32)
            conn.execute(
                "INSERT OR REPLACE INTO ad_settings (setting_key, value_json, updated_at) VALUES ('_owner_hmac_secret_v1', ?, ?)",
                (json.dumps({"hex": fresh.hex()}), time.time()),
            )
            self._cached_hmac_secret = fresh
            return fresh

    def _hash_roster_field(self, ws_id: str, unit_id: str, field_tag: str, val: str) -> str:
        msg = f"{ws_id}|{unit_id}|{field_tag}|{val}".encode("utf-8")
        return hmac.new(self._get_hmac_secret(), msg, hashlib.sha256).hexdigest()

    def get_unit_epoch(self, unit_id: str) -> int:
        ws_id = self._ws_id()
        clean_uid = str(unit_id or "").strip()
        if not clean_uid:
            return 1
        with self.db._connect() as conn:
            row = conn.execute(
                "SELECT unit_epoch FROM unit_auth_epochs WHERE workspace_id = ? AND unit_id = ?",
                (ws_id, clean_uid),
            ).fetchone()
            return int(row["unit_epoch"]) if row else 1

    def reset_unit_owner_epoch(self, unit_id: str, revoke_tenants: bool = True) -> int:
        """Increment unit auth epoch (e.g. property sold) -> 0ms invalidates old family host tokens & optionally tenants."""
        ws_id = self._ws_id()
        clean_uid = str(unit_id or "").strip()
        if not clean_uid:
            raise ValueError("unit_id 不能为空")
        now = time.time()
        with self._lock, self.db._connect() as conn:
            row = conn.execute(
                "SELECT unit_epoch FROM unit_auth_epochs WHERE workspace_id = ? AND unit_id = ?",
                (ws_id, clean_uid),
            ).fetchone()
            next_ep = (int(row["unit_epoch"]) + 1) if row else 2
            conn.execute(
                "INSERT OR REPLACE INTO unit_auth_epochs (workspace_id, unit_id, unit_epoch, updated_at) VALUES (?, ?, ?, ?)",
                (ws_id, clean_uid, next_ep, now),
            )
            if revoke_tenants:
                conn.execute(
                    "UPDATE tenant_delegations SET status = 'REVOKED', revoked_at = ? WHERE workspace_id = ? AND unit_id = ? AND status = 'ACTIVE'",
                    (now, ws_id, clean_uid),
                )
            return next_ep

    def count_owner_roster(self) -> int:
        ws_id = self._ws_id()
        with self.db._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM owner_roster WHERE workspace_id = ?",
                (ws_id,),
            ).fetchone()
            return int(row["cnt"] or 0) if row else 0

    def list_owner_roster(self, unit_id: str = "") -> List[Dict[str, Any]]:
        ws_id = self._ws_id()
        clean_uid = str(unit_id or "").strip()
        with self.db._connect() as conn:
            if clean_uid:
                rows = conn.execute(
                    "SELECT roster_id, unit_id, room_no, owner_name_masked, has_phone_last4, plate_masked, created_at FROM owner_roster WHERE workspace_id = ? AND unit_id = ? ORDER BY unit_id, room_no, created_at DESC",
                    (ws_id, clean_uid),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT roster_id, unit_id, room_no, owner_name_masked, has_phone_last4, plate_masked, created_at FROM owner_roster WHERE workspace_id = ? ORDER BY unit_id, room_no, created_at DESC",
                    (ws_id,),
                ).fetchall()
            return [
                {
                    "roster_id": r["roster_id"],
                    "unit_id": r["unit_id"],
                    "room_no": r["room_no"] or "",
                    "owner_name_masked": r["owner_name_masked"],
                    "has_phone_last4": bool(r["has_phone_last4"]),
                    "plate_masked": r["plate_masked"] or "",
                    "created_at": float(r["created_at"] or 0),
                }
                for r in rows
            ]

    def delete_owner_roster_entry(self, roster_id: str) -> bool:
        ws_id = self._ws_id()
        rid = str(roster_id or "").strip()
        if not rid:
            return False
        with self._lock, self.db._connect() as conn:
            row = conn.execute(
                "SELECT unit_id FROM owner_roster WHERE workspace_id = ? AND roster_id = ?",
                (ws_id, rid),
            ).fetchone()
            if not row:
                return False
            conn.execute(
                "DELETE FROM owner_roster WHERE workspace_id = ? AND roster_id = ?",
                (ws_id, rid),
            )
            return True

    def _build_known_unit_alias_map(self) -> Dict[str, str]:
        known_units = self.db.list_units()
        known_ids: Dict[str, str] = {u["unit_id"]: u["unit_id"] for u in known_units}
        for u in known_units:
            uid_u = u["unit_id"]
            m_bu = re.match(r"^(\d+)-(\d+)$", uid_u)
            if m_bu:
                known_ids[f"{m_bu.group(1)}栋{m_bu.group(2)}单元"] = uid_u
                known_ids[f"{m_bu.group(1)}幢{m_bu.group(2)}单元"] = uid_u
                known_ids[f"{m_bu.group(1)}号楼{m_bu.group(2)}单元"] = uid_u
                if m_bu.group(2) == "1":
                    known_ids[f"{m_bu.group(1)}栋"] = uid_u
                    known_ids[f"{m_bu.group(1)}幢"] = uid_u
                    known_ids[f"{m_bu.group(1)}号楼"] = uid_u
        return known_ids

    def parse_roster_upload_preview(
        self,
        raw_text: str = "",
        file_base64: str = "",
        filename: str = "",
        use_ai: bool = False,
    ) -> Dict[str, Any]:
        """
        Parse heterogeneous `.xlsx` / `.csv` (UTF-8 & GB18030) / `.txt` / pasted property tables:
        - Splits multi-owner cells (`王建国/陈敏` -> 2 co-owner entries on the same room);
        - Extracts `unit_id` + `room_no` from combined strings like `'万科锦程8幢1单元1203室'`;
        - Optionally calls LLM (`use_ai=True` or low deterministic hit rate) AFTER stripping 11-digit phone prefixes (`***6688`).
        """
        known_ids = self._build_known_unit_alias_map()
        fname_low = str(filename or "").strip().lower()
        table_rows: List[List[str]] = []
        raw_lines_for_ai: List[str] = []

        if file_base64:
            b64_s = str(file_base64).strip()
            if "," in b64_s:
                b64_s = b64_s.split(",", 1)[1]
            f_bytes = base64.b64decode(b64_s)
            if len(f_bytes) > 6 * 1024 * 1024:
                raise ValueError("上传文件不能超过 6MB")
            if fname_low.endswith(".xlsx") or f_bytes[:4] == b"PK\x03\x04":
                table_rows = _extract_rows_from_xlsx_bytes(f_bytes)
                raw_lines_for_ai = [" | ".join(r) for r in table_rows[:250]]
            else:
                try:
                    decoded = f_bytes.decode("utf-8-sig")
                except UnicodeDecodeError:
                    decoded = f_bytes.decode("gb18030", errors="ignore")
                raw_text = (raw_text + "\n" + decoded).strip() if raw_text else decoded

        if raw_text and not table_rows:
            raw_lines_for_ai = [ln.strip() for ln in str(raw_text).splitlines() if ln.strip()][:250]
            try:
                rdr = csv.reader(io.StringIO(raw_text))
                for r in rdr:
                    cells = [c.strip() for c in r]
                    if len([c for c in cells if c]) >= 2:
                        table_rows.append(cells)
                    elif len([c for c in cells if c]) == 1:
                        table_rows.append([p.strip() for p in re.split(r"[\t;|，]+|\s+", cells[0]) if p.strip()])
            except Exception:
                table_rows = [[p.strip() for p in re.split(r"[,，\t;|]+|\s+", ln) if p.strip()] for ln in raw_lines_for_ai]

        # Deterministic smart column & token parser
        det_items: List[Dict[str, str]] = []
        header_map: Dict[str, int] = {}
        for r_idx, row in enumerate(table_rows):
            if not any(row):
                continue
            joined_hdr = "".join(row[:8])
            if r_idx == 0 and any(k in joined_hdr for k in ("姓名", "业主", "产权人", "房号", "室号", "楼栋", "联系电话", "手机号")):
                for ci, col_txt in enumerate(row):
                    ct = col_txt.strip()
                    if any(k in ct for k in ("姓名", "业主", "产权", "户主", "住户")) and "name" not in header_map:
                        header_map["name"] = ci
                    elif any(k in ct for k in ("手机", "电话", "联系", "尾号")) and "phone" not in header_map:
                        header_map["phone"] = ci
                    elif "车牌" in ct and "plate" not in header_map:
                        header_map["plate"] = ci
                    elif any(k in ct for k in ("房号", "室号", "门牌", "房间")) and "room" not in header_map:
                        header_map["room"] = ci
                    elif any(k in ct for k in ("单元",)) and "unit_only" not in header_map and "栋" not in ct and "楼" not in ct:
                        header_map["unit_only"] = ci
                    elif any(k in ct for k in ("楼栋", "幢", "号楼", "房屋", "地址", "单元")) and "addr" not in header_map:
                        header_map["addr"] = ci
                continue

            u_val, rm_val, nm_raw, ph_val, pl_val = "", "", "", "", ""
            if header_map and "name" in header_map:
                get_c = lambda k: row[header_map[k]].strip() if k in header_map and header_map[k] < len(row) else ""
                nm_raw = get_c("name")
                ph_raw = re.sub(r"\D+", "", get_c("phone"))
                ph_val = ph_raw[-4:] if len(ph_raw) >= 4 else ""
                pl_val = normalize_cn_plate(get_c("plate"))
                addr_c = get_c("addr")
                uno_c = re.sub(r"\D+", "", get_c("unit_only"))
                rm_c = get_c("room")
                addr_digits = re.sub(r"\D+", "", addr_c)
                if addr_c and uno_c and re.match(r"^\d+$", addr_digits):
                    cand_bu = f"{addr_digits}-{uno_c}"
                    u_val = known_ids.get(cand_bu, cand_bu)
                else:
                    u_val, rm_val = _parse_building_unit_room_smart(addr_c or rm_c, known_ids)
                if rm_c:
                    _, rm_from_c = _parse_building_unit_room_smart(rm_c, known_ids)
                    rm_val = rm_from_c or re.sub(r"(?:室|房|户)$", "", rm_c.strip())
            else:
                for cell in row:
                    if not cell:
                        continue
                    pl_c = normalize_cn_plate(cell)
                    if pl_c and not pl_val:
                        pl_val = pl_c
                        continue
                    dg = re.sub(r"\D+", "", cell)
                    if (len(dg) == 11 or (len(dg) == 4 and nm_raw and not ph_val)) and not cell.endswith(("室", "房")):
                        ph_val = dg[-4:]
                        continue
                    if not u_val:
                        cand_u, cand_rm = _parse_building_unit_room_smart(cell, known_ids)
                        if cand_u:
                            u_val = cand_u
                            if cand_rm and not rm_val:
                                rm_val = cand_rm
                            continue
                    if re.match(r"^\d{3,4}[A-Za-z]?(?:室|房)?$", cell) and not rm_val:
                        rm_val = re.sub(r"(?:室|房)$", "", cell)
                        continue
                    if not nm_raw:
                        nm_raw = cell

            if u_val and nm_raw:
                # Split co-owners in one cell: e.g. `"王建国/陈敏"` or `"王建国、陈敏"`
                co_names = [normalize_owner_name(x) for x in re.split(r"[/、&,，;；+＋]+", nm_raw) if len(normalize_owner_name(x)) >= 2]
                for single_nm in co_names:
                    det_items.append(
                        {
                            "unit_id": u_val,
                            "room_no": rm_val,
                            "owner_name": single_nm,
                            "owner_name_masked": mask_owner_name(single_nm),
                            "phone_last4": ph_val,
                            "plate": pl_val,
                        }
                    )

        engine_used = "deterministic"
        # Tier-2 AI Format Normalizer (with mandatory pre-redaction of 11-digit phones!)
        if (use_ai or (not det_items and raw_lines_for_ai)) and raw_lines_for_ai:
            redacted_sample = _redact_full_phones_for_ai("\n".join(raw_lines_for_ai[:120]))
            known_u_list = ", ".join(list({v for v in known_ids.values()})[:30])
            vlm_cfg = config_manager.get().get("vlm", {})
            nodes = ai_mesh.resolve_candidate_nodes(vlm_cfg, role="vlm")
            if nodes:
                node = nodes[0]
                req_url_ai, _st_ai, pri_h_ai, fb_h_ai = VisionPipeline.resolve_vlm_request_target(node)
                prompt_ai = (
                    "请将下方杂乱的物业住户台账整理为严格的 JSON 数组（不要输出任何 Markdown 代码块或解释）。\n"
                    f"本小区标准单元号参考：[{known_u_list}]（格式如 8-1 表示8栋1单元，无单元默认 -1）。\n"
                    "若同一房号有夫妻/多位业主姓名，请拆成多条同房号记录；手机号只保留后4位数字。\n"
                    '每项格式：{"unit_id":"8-1","room_no":"302","owner_name":"王建国","phone_last4":"6688","plate":""}'
                )
                try:
                    resp_ai = requests.post(
                        req_url_ai,
                        headers=pri_h_ai or fb_h_ai,
                        json={
                            "model": node.get("model", "gpt-4o"),
                            "temperature": 0.0,
                            "max_tokens": 1800,
                            "messages": [
                                {"role": "system", "content": prompt_ai},
                                {"role": "user", "content": redacted_sample[:6000]},
                            ],
                        },
                        timeout=(3.0, 14.0),
                    )
                    if resp_ai.status_code == 200:
                        txt_out = resp_ai.json()["choices"][0]["message"]["content"].strip()
                        txt_out = re.sub(r"^```(?:json)?|```$", "", txt_out, flags=re.MULTILINE).strip()
                        arr_ai = json.loads(txt_out)
                        if isinstance(arr_ai, list) and arr_ai:
                            ai_clean: List[Dict[str, str]] = []
                            for x in arr_ai:
                                if not isinstance(x, dict):
                                    continue
                                nm_a = normalize_owner_name(x.get("owner_name") or "")
                                u_a_raw = str(x.get("unit_id") or "").strip()
                                u_a, rm_a = _parse_building_unit_room_smart(u_a_raw, known_ids)
                                u_a = u_a or known_ids.get(u_a_raw, u_a_raw)
                                rm_final = str(x.get("room_no") or rm_a or "").strip()
                                dg_a = re.sub(r"\D+", "", str(x.get("phone_last4") or ""))
                                if u_a and len(nm_a) >= 2:
                                    ai_clean.append(
                                        {
                                            "unit_id": u_a,
                                            "room_no": rm_final,
                                            "owner_name": nm_a,
                                            "owner_name_masked": mask_owner_name(nm_a),
                                            "phone_last4": dg_a[-4:] if len(dg_a) >= 4 else "",
                                            "plate": normalize_cn_plate(x.get("plate") or ""),
                                        }
                                    )
                            if ai_clean:
                                det_items = ai_clean
                                engine_used = "ai_normalized"
                except Exception:
                    pass

        unique_rooms = {(it["unit_id"], it["room_no"] or it["owner_name_masked"]) for it in det_items}
        return {
            "ok": True,
            "engine": engine_used,
            "household_count": len(unique_rooms),
            "person_count": len(det_items),
            "items": det_items[:500],
        }

    def get_room_owner_hints(self, unit_id: str, room_no: str) -> List[Dict[str, Any]]:
        """Return masked surname slots (`王**`, `陈*`) ONLY when a specific `(unit_id, room_no)` is queried."""
        ws_id = self._ws_id()
        clean_uid = str(unit_id or "").strip()[:24]
        clean_rm = re.sub(r"(?:室|房|户|\s)+", "", str(room_no or "").strip())[:12]
        if not clean_uid or not clean_rm:
            return []
        with self.db._connect() as conn:
            rows = conn.execute(
                "SELECT roster_id, owner_name_masked, has_phone_last4 FROM owner_roster WHERE workspace_id = ? AND unit_id = ? AND room_no = ? ORDER BY created_at ASC",
                (ws_id, clean_uid, clean_rm),
            ).fetchall()
        out = []
        for r in rows:
            masked = str(r["owner_name_masked"] or "")
            surn, glen = split_masked_surname(masked)
            if surn:
                out.append(
                    {
                        "roster_id": r["roster_id"],
                        "masked": masked,
                        "surname": surn,
                        "given_len": glen,
                        "has_phone_last4": bool(r["has_phone_last4"]),
                    }
                )
        return out

    def get_patrol_global_presets(self) -> Dict[str, List[str]]:
        ws_id = self._ws_id()
        key = f"_patrol_presets_v1:{ws_id}"
        with self.db._connect() as conn:
            row = conn.execute("SELECT value_json FROM ad_settings WHERE setting_key = ?", (key,)).fetchone()
        if row and row["value_json"]:
            try:
                saved = json.loads(row["value_json"])
                if isinstance(saved, dict):
                    return {
                        "locations": [str(x) for x in (saved.get("locations") or []) if str(x).strip()][:30],
                        "notices": [str(x) for x in (saved.get("notices") or []) if str(x).strip()][:30],
                    }
            except Exception:
                pass
        # Seed defaults dynamically from actual community zones/units!
        z_names = [str(z.get("name") or "").strip() for z in self.db.list_zones()[:5] if str(z.get("name") or "").strip()]
        locs = z_names + ["南门主环道消防通道", "单元门无障碍坡道口", "地库坡道出入口"]
        notices = [
            "台风强降雨防砸车提醒：请勿停高大乔木下",
            "今日园林修剪树枝：请留意现场安全锥引导",
            "消防通道清障提醒：请保持主环路畅通",
        ]
        return {"locations": list(dict.fromkeys(locs))[:12], "notices": notices}

    def update_patrol_global_presets(self, kind: str, action: str, value: str) -> Dict[str, Any]:
        if kind not in ("location", "notice"):
            raise ValueError("kind 必须为 location 或 notice")
        clean_v = "".join(ch for ch in str(value or "").strip() if ch.isprintable())[:60]
        if not clean_v:
            raise ValueError("内容不能为空")
        cur = self.get_patrol_global_presets()
        field = "locations" if kind == "location" else "notices"
        arr = list(cur.get(field) or [])
        if action == "delete":
            arr = [x for x in arr if x != clean_v]
        else:
            if clean_v in arr:
                arr.remove(clean_v)
            arr.insert(0, clean_v)
            arr = arr[:30]
        cur[field] = arr
        ws_id = self._ws_id()
        key = f"_patrol_presets_v1:{ws_id}"
        with self._lock, self.db._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO ad_settings (setting_key, value_json, updated_at) VALUES (?, ?, ?)",
                (key, json.dumps(cur, ensure_ascii=False), time.time()),
            )
        return {"ok": True, **cur}

    def import_owner_roster(
        self,
        lines_text: str = "",
        items: Optional[List[Dict[str, Any]]] = None,
        replace_all: bool = False,
    ) -> Dict[str, Any]:
        """
        Import owner roster with zero plaintext full-name or full-phone persistence on disk:
        Accepts `items=[{unit_id, owner_name, phone_last4/phone, room_no, plate}]` OR freeform `lines_text`
        such as `'8-1, 王建国, 13800136688, 鄂A88990'` / `'8-2 李明'`.
        """
        ws_id = self._ws_id()
        known_units = self.db.list_units()
        known_ids = {u["unit_id"]: u["unit_id"] for u in known_units}
        for u in known_units:
            uid_u = u["unit_id"]
            m_bu = re.match(r"^(\d+)-(\d+)$", uid_u)
            if m_bu:
                known_ids[f"{m_bu.group(1)}栋{m_bu.group(2)}单元"] = uid_u
                known_ids[f"{m_bu.group(1)}号楼{m_bu.group(2)}单元"] = uid_u
                if m_bu.group(2) == "1":
                    known_ids[f"{m_bu.group(1)}栋"] = uid_u
                    known_ids[f"{m_bu.group(1)}号楼"] = uid_u

        parsed_entries: List[Dict[str, str]] = []
        if isinstance(items, list):
            for it in items:
                if isinstance(it, dict):
                    parsed_entries.append(
                        {
                            "unit_id": str(it.get("unit_id") or "").strip(),
                            "room_no": str(it.get("room_no") or "").strip(),
                            "owner_name": str(it.get("owner_name") or it.get("name") or "").strip(),
                            "phone": str(it.get("phone_last4") or it.get("phone") or "").strip(),
                            "plate": str(it.get("plate") or it.get("plate_number") or "").strip(),
                        }
                    )
        for raw_ln in str(lines_text or "").splitlines():
            ln = raw_ln.strip()
            if not ln or ln.startswith("#"):
                continue
            parts = [p.strip() for p in re.split(r"[,，\t;|/]+|\s+", ln) if p.strip()]
            if len(parts) < 2:
                continue
            u_raw = parts[0]
            rest = parts[1:]
            room_val = ""
            name_val = ""
            phone_val = ""
            plate_val = ""
            for tok_p in rest:
                pl_cand = normalize_cn_plate(tok_p)
                if pl_cand and not plate_val:
                    plate_val = pl_cand
                    continue
                digits_only = re.sub(r"\D+", "", tok_p)
                if len(digits_only) == 11 or (len(digits_only) == 4 and name_val and not phone_val):
                    phone_val = digits_only[-4:]
                    continue
                if re.match(r"^\d{3,4}[A-Za-z]?$", tok_p) and not name_val and not room_val:
                    room_val = tok_p
                    continue
                if not name_val:
                    name_val = tok_p
                elif not phone_val and len(digits_only) >= 4:
                    phone_val = digits_only[-4:]
            if u_raw and name_val:
                parsed_entries.append(
                    {
                        "unit_id": u_raw,
                        "room_no": room_val,
                        "owner_name": name_val,
                        "phone": phone_val,
                        "plate": plate_val,
                    }
                )

        now = time.time()
        imported = 0
        with self._lock, self.db._connect() as conn:
            if replace_all:
                conn.execute("DELETE FROM owner_roster WHERE workspace_id = ?", (ws_id,))
            for ent in parsed_entries:
                raw_u = ent["unit_id"]
                resolved_u = known_ids.get(raw_u) or raw_u[:24]
                norm_nm = normalize_owner_name(ent["owner_name"])
                if not resolved_u or len(norm_nm) < 2:
                    continue
                nm_hash = self._hash_roster_field(ws_id, resolved_u, "name", norm_nm)
                nm_mask = mask_owner_name(norm_nm)
                digits_p = re.sub(r"\D+", "", ent["phone"])
                last4 = digits_p[-4:] if len(digits_p) >= 4 else ""
                p_hash = self._hash_roster_field(ws_id, resolved_u, "last4", last4) if last4 else ""
                pl_norm = normalize_cn_plate(ent["plate"])
                pl_mask = mask_plate_public(pl_norm) if pl_norm else ""
                room_clean = re.sub(r"[^\w\-]", "", ent["room_no"])[:12]
                # Deduplicate exact `(ws_id, unit_id, nm_hash, p_hash, room_clean)`
                dup = conn.execute(
                    "SELECT roster_id FROM owner_roster WHERE workspace_id = ? AND unit_id = ? AND owner_name_hash = ? AND phone_last4_hash = ? AND room_no = ?",
                    (ws_id, resolved_u, nm_hash, p_hash, room_clean),
                ).fetchone()
                if dup:
                    conn.execute(
                        "UPDATE owner_roster SET updated_at = ?, plate_masked = COALESCE(NULLIF(?, ''), plate_masked) WHERE roster_id = ?",
                        (now, pl_mask, dup["roster_id"]),
                    )
                else:
                    rid = f"OR_{secrets.token_hex(5).upper()}"
                    conn.execute(
                        """
                        INSERT INTO owner_roster (
                            roster_id, workspace_id, unit_id, room_no, owner_name_hash,
                            owner_name_masked, phone_last4_hash, has_phone_last4, plate_masked, created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (rid, ws_id, resolved_u, room_clean, nm_hash, nm_mask, p_hash, 1 if last4 else 0, pl_mask, now, now),
                    )
                imported += 1
            tot = int(
                conn.execute("SELECT COUNT(*) AS cnt FROM owner_roster WHERE workspace_id = ?", (ws_id,)).fetchone()["cnt"]
                or 0
            )
        return {"ok": True, "imported": imported, "total_roster": tot}

    def _mint_host_verify_token(self, unit_id: str, owner_masked: str, verified: bool, now_ts: Optional[float] = None) -> str:
        now = int(now_ts if now_ts is not None else time.time())
        ws_id = self._ws_id()
        ep = self.get_unit_epoch(unit_id)
        payload = {
            "ws": ws_id,
            "u": str(unit_id),
            "m": str(owner_masked)[:16],
            "v": 1 if verified else 0,
            "ep": ep,
            "exp": now + 365 * 86400,
        }
        raw_b64 = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).decode("ascii").rstrip("=")
        sig = hmac.new(self._get_hmac_secret(), raw_b64.encode("ascii"), hashlib.sha256).hexdigest()[:24]
        return f"ov1.{raw_b64}.{sig}"

    def verify_host_token(self, token: str, required_unit_id: str = "", now_ts: Optional[float] = None) -> Optional[Dict[str, Any]]:
        s = str(token or "").strip()
        if not s.startswith("ov1."):
            return None
        parts = s.split(".")
        if len(parts) != 3:
            return None
        raw_b64, sig = parts[1], parts[2]
        exp_sig = hmac.new(self._get_hmac_secret(), raw_b64.encode("ascii"), hashlib.sha256).hexdigest()[:24]
        if not hmac.compare_digest(sig, exp_sig):
            return None
        try:
            pad = "=" * ((4 - len(raw_b64) % 4) % 4)
            payload = json.loads(base64.urlsafe_b64decode((raw_b64 + pad).encode("ascii")).decode("utf-8"))
        except Exception:
            return None
        now = int(now_ts if now_ts is not None else time.time())
        if int(payload.get("exp") or 0) <= now:
            return None
        if str(payload.get("ws") or "") != self._ws_id():
            return None
        uid = str(payload.get("u") or "")
        if required_unit_id and uid != str(required_unit_id):
            return None
        if int(payload.get("ep") or 1) != self.get_unit_epoch(uid):
            return None
        # If property has imported real roster, cold-start self-declared tokens must step up to real roster verification!
        if self.count_owner_roster() > 0 and not int(payload.get("v") or 0):
            return None
        return {
            "unit_id": uid,
            "owner_masked": str(payload.get("m") or ""),
            "verified": bool(payload.get("v")),
            "unit_epoch": int(payload.get("ep") or 1),
        }

    def verify_owner_identity(
        self,
        unit_id: str,
        owner_name: str,
        phone_last4: str = "",
        room_no: str = "",
        surname_hint: str = "",
    ) -> Dict[str, Any]:
        """
        Lightweight Owner Verification (Unlimited family devices, zero SMS cost):
        - Supports Alipay-style surname completion (`surname_hint="王"`, `owner_name="建国"` -> `"王建国"`) or full name;
        - Supports multi-owner households (husband/wife co-registered on the same room).
        """
        ws_id = self._ws_id()
        clean_uid = str(unit_id or "").strip()[:24]
        clean_rm = re.sub(r"(?:室|房|户|\s)+", "", str(room_no or "").strip())[:12]
        clean_surn = normalize_owner_name(surname_hint)
        raw_nm_in = normalize_owner_name(owner_name)
        if clean_surn and raw_nm_in and not raw_nm_in.startswith(clean_surn):
            norm_nm = (clean_surn + raw_nm_in)[:24]
        else:
            norm_nm = raw_nm_in
        if not clean_uid:
            return {"ok": False, "code": "BAD_INPUT", "error": "请选择您所在的楼栋单元"}
        if len(norm_nm) < 2:
            return {"ok": False, "code": "BAD_INPUT", "error": "请补全业主姓名"}

        roster_total = self.count_owner_roster()
        if roster_total == 0:
            masked_c = mask_owner_name(norm_nm)
            tok_c = self._mint_host_verify_token(clean_uid, masked_c, verified=False)
            return {
                "ok": True,
                "verified": False,
                "roster_active": False,
                "unit_id": clean_uid,
                "owner_masked": masked_c,
                "host_verify_token": tok_c,
            }

        nm_hash = self._hash_roster_field(ws_id, clean_uid, "name", norm_nm)
        with self.db._connect() as conn:
            if clean_rm:
                rows = conn.execute(
                    "SELECT * FROM owner_roster WHERE workspace_id = ? AND unit_id = ? AND owner_name_hash = ? AND (room_no = ? OR room_no = '') ORDER BY CASE WHEN room_no = ? THEN 0 ELSE 1 END",
                    (ws_id, clean_uid, nm_hash, clean_rm, clean_rm),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM owner_roster WHERE workspace_id = ? AND unit_id = ? AND owner_name_hash = ?",
                    (ws_id, clean_uid, nm_hash),
                ).fetchall()
        if not rows:
            return {
                "ok": False,
                "code": "NOT_FOUND",
                "strike": True,
                "error": "未在该单元业主名册中匹配到该姓名，请核对单元与户主登记姓名",
            }

        need_last4 = len(rows) > 1 or any(bool(r["has_phone_last4"]) for r in rows)
        if need_last4:
            digits = re.sub(r"\D+", "", str(phone_last4 or ""))
            last4 = digits[-4:] if len(digits) == 4 else (digits[-4:] if len(digits) == 11 else "")
            if len(last4) != 4:
                return {
                    "ok": False,
                    "need_phone_last4": True,
                    "ambiguous_name": len(rows) > 1,
                    "strike": False,
                    "error": "该单元存在同名业主，请补充物业预留手机号后 4 位" if len(rows) > 1 else "请补充物业预留手机号后 4 位完成核验",
                }
            l4_hash = self._hash_roster_field(ws_id, clean_uid, "last4", last4)
            matched = [r for r in rows if r["has_phone_last4"] and hmac.compare_digest(str(r["phone_last4_hash"]), l4_hash)]
            if not matched:
                return {
                    "ok": False,
                    "code": "BAD_LAST4",
                    "need_phone_last4": True,
                    "strike": True,
                    "error": "预留手机号后 4 位不匹配，请核对后重试",
                }
            chosen = matched[0]
        else:
            chosen = rows[0]

        masked_ok = str(chosen["owner_name_masked"] or mask_owner_name(norm_nm))
        tok_ok = self._mint_host_verify_token(clean_uid, masked_ok, verified=True)
        return {
            "ok": True,
            "verified": True,
            "roster_active": True,
            "unit_id": clean_uid,
            "owner_masked": masked_ok,
            "host_verify_token": tok_ok,
        }

    def _mint_unique_4digit_code(self, conn: Any, ws_id: str, now_ts: float) -> str:
        used = {
            str(r["pass_code"])
            for r in conn.execute(
                "SELECT pass_code FROM visitor_passes WHERE workspace_id = ? AND valid_until > ? AND status NOT IN ('REVOKED', 'EXPIRED')",
                (ws_id, now_ts),
            ).fetchall()
        }
        for _ in range(120):
            # Avoid leading 0 and '4444' so spoken 4-digit codes are crisp and pleasant
            c = str(random.SystemRandom().randint(1000, 9999))
            if c not in used and c != "4444":
                return c
        return f"{random.SystemRandom().randint(1000, 9999)}"

    def scrub_expired_pii(self, now_ts: Optional[float] = None) -> int:
        """Erase raw plate numbers & visitor phone numbers 7 days after pass expiration (Red Line 3)."""
        now = float(now_ts if now_ts is not None else time.time())
        cutoff_7d = now - 7 * 86400.0
        with self._lock, self.db._connect() as conn:
            conn.execute(
                "UPDATE visitor_passes SET status = 'EXPIRED' WHERE valid_until <= ? AND status IN ('PENDING_PLATE', 'ACTIVE', 'ENTERED')",
                (now,),
            )
            rows = conn.execute(
                "SELECT pass_id, plate_number FROM visitor_passes WHERE valid_until <= ? AND pii_scrubbed = 0",
                (cutoff_7d,),
            ).fetchall()
            for r in rows:
                masked_p = mask_plate_public(r["plate_number"] or "")
                conn.execute(
                    "UPDATE visitor_passes SET plate_number = ?, visitor_phone = '', pii_scrubbed = 1 WHERE pass_id = ?",
                    (masked_p, r["pass_id"]),
                )
            return len(rows)

    def _sweep_expired_passes(self, conn: Any, ws_id: str, now_ts: float) -> None:
        """Eagerly flip elapsed active/entered passes to `EXPIRED` in SQLite on every read/verify."""
        conn.execute(
            "UPDATE visitor_passes SET status = 'EXPIRED' WHERE workspace_id = ? AND valid_until <= ? AND status IN ('PENDING_PLATE', 'ACTIVE', 'ENTERED')",
            (ws_id, float(now_ts)),
        )

    def _project_pass(self, row_dict: Dict[str, Any], include_patrol_pii: bool = False, now_ts: Optional[float] = None) -> Dict[str, Any]:
        now = float(now_ts if now_ts is not None else time.time())
        st = str(row_dict.get("status") or "PENDING_PLATE")
        valid_until = float(row_dict.get("valid_until") or 0.0)
        if valid_until <= now and st in ("PENDING_PLATE", "ACTIVE", "ENTERED"):
            st = "EXPIRED"
        k_code = str(row_dict.get("pass_kind") or "short_visit")
        k_info = VISITOR_PASS_KINDS.get(k_code) or VISITOR_PASS_KINDS["short_visit"]
        is_multi = bool(row_dict.get("multi_entry", 1)) and bool(k_info.get("multi_entry", True))
        plate_raw = str(row_dict.get("plate_number") or "")
        phone_raw = str(row_dict.get("visitor_phone") or "")
        out = {
            "pass_id": row_dict["pass_id"],
            "workspace_id": row_dict["workspace_id"],
            "pass_code": row_dict["pass_code"],
            "unit_id": row_dict["unit_id"],
            "unit_name": row_dict.get("unit_name") or row_dict["unit_id"],
            "pass_kind": k_code,
            "pass_kind_label": k_info["label"],
            "short_kind_tag": _short_pass_kind_tag(k_code, row_dict.get("note", "")),
            "duration_key": row_dict.get("duration_key") or "",
            "duration_label": row_dict.get("duration_label") or "",
            "require_plate_for_entry": bool(k_info.get("require_plate_for_entry", False)),
            "pedestrian_only": bool(k_info.get("pedestrian_only", False)),
            "multi_entry": is_multi,
            "delegated_by_tenant": bool(row_dict.get("delegated_by_id")),
            "host_verified": bool(row_dict.get("host_verified")),
            "host_display_name": str(row_dict.get("host_display_name") or ""),
            "has_plate": bool(plate_raw),
            "plate_masked": mask_plate_public(plate_raw),
            "status": st,
            "entry_count": int(row_dict.get("entry_count") or 0),
            "last_entered_at": float(row_dict.get("last_entered_at") or 0.0),
            "created_at": float(row_dict.get("created_at") or now),
            "valid_until": valid_until,
            "remaining_minutes": 0 if st in ("EXPIRED", "REVOKED", "USED") else max(0, int((valid_until - now) // 60)),
            "note": row_dict.get("note") or "",
        }
        if include_patrol_pii:
            out["plate_number"] = plate_raw
            out["visitor_phone"] = phone_raw
            out["visitor_phone_masked"] = mask_phone_public(phone_raw)
        return out

    def create_pass(
        self,
        unit_id: str,
        unit_name: str = "",
        pass_kind: str = "short_visit",
        duration_key: str = "4h",
        plate_number: str = "",
        visitor_phone: str = "",
        note: str = "",
        delegated_by_id: str = "",
        host_display_name: str = "",
        host_verified: bool = False,
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        now = float(now_ts if now_ts is not None else time.time())
        ws_id = self._ws_id()
        clean_uid = str(unit_id or "").strip()[:24]
        if not clean_uid:
            raise ValueError("请选择受访楼栋单元")

        k_code = pass_kind if pass_kind in VISITOR_PASS_KINDS else "short_visit"
        k_meta = VISITOR_PASS_KINDS[k_code]
        valid_until, dur_lbl = compute_pass_valid_until(k_code, duration_key, now_ts=now)

        if k_meta.get("pedestrian_only"):
            norm_plate = ""
        else:
            norm_plate = normalize_cn_plate(plate_number)
            if plate_number and str(plate_number).strip() and not norm_plate:
                raise ValueError("请输入正确的 7 位蓝牌或 8 位新能源车牌号（如 鄂A88990）")
        clean_phone = re.sub(r"[^\d+\-]", "", str(visitor_phone or "").strip())[:20]
        clean_note = "".join(ch for ch in str(note or "") if ch.isprintable()).strip()[:40]

        cfg_notify = (config_manager.get().get("property_notify") or {})
        cap_limit = (
            int(cfg_notify.get("family_long_cap_per_unit", k_meta["unit_active_cap"]))
            if k_code == "family_long"
            else int(cfg_notify.get("daily_short_cap_per_unit", k_meta["unit_active_cap"]))
        )

        self.scrub_expired_pii(now_ts=now)
        with self._lock, self.db._connect() as conn:
            active_cnt_row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM visitor_passes
                WHERE workspace_id = ? AND unit_id = ? AND pass_kind = ?
                  AND valid_until > ? AND status NOT IN ('REVOKED', 'EXPIRED', 'EXITED')
                """,
                (ws_id, clean_uid, k_code, now),
            ).fetchone()
            if int(active_cnt_row["cnt"] or 0) >= max(1, cap_limit):
                raise ValueError(
                    f"该单元当前有效「{k_meta['label']}」已达上限 ({cap_limit} 张)，请先作废旧码或待到期后再发"
                )

            pass_id = f"VP_{secrets.token_hex(5).upper()}"
            invite_token = secrets.token_urlsafe(12)[:16]
            pass_code = self._mint_unique_4digit_code(conn, ws_id, now)
            init_status = "ACTIVE" if (norm_plate or k_meta.get("pedestrian_only")) else "PENDING_PLATE"
            allow_multi = 1 if k_meta.get("multi_entry", True) else 0

            conn.execute(
                """
                INSERT INTO visitor_passes (
                    pass_id, workspace_id, invite_token, pass_code, unit_id, unit_name,
                    pass_kind, duration_key, duration_label, plate_number, visitor_phone,
                    note, status, multi_entry, entry_count, created_at, valid_until, pii_scrubbed,
                    delegated_by_id, host_display_name, host_verified
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 0, ?, ?, ?)
                """,
                (
                    pass_id,
                    ws_id,
                    invite_token,
                    pass_code,
                    clean_uid,
                    str(unit_name or clean_uid)[:32],
                    k_code,
                    duration_key,
                    dur_lbl,
                    norm_plate,
                    clean_phone,
                    clean_note,
                    init_status,
                    allow_multi,
                    now,
                    valid_until,
                    str(delegated_by_id or "")[:32],
                    str(host_display_name or "")[:32],
                    1 if host_verified else 0,
                ),
            )
            row = dict(conn.execute("SELECT * FROM visitor_passes WHERE pass_id = ?", (pass_id,)).fetchone())

        proj = self._project_pass(row, include_patrol_pii=True, now_ts=now)
        proj["invite_token"] = invite_token
        if norm_plate:
            self.gate_hook.on_pass_activated(proj)
        return proj

    def get_by_invite_token(self, invite_token: str, now_ts: Optional[float] = None) -> Optional[Dict[str, Any]]:
        tok = str(invite_token or "").strip()
        if len(tok) < 8:
            return None
        now = float(now_ts if now_ts is not None else time.time())
        ws_id = self._ws_id()
        with self._lock, self.db._connect() as conn:
            self._sweep_expired_passes(conn, ws_id, now)
            row = conn.execute(
                "SELECT * FROM visitor_passes WHERE workspace_id = ? AND invite_token = ?",
                (ws_id, tok),
            ).fetchone()
            if not row:
                return None
            rdict = dict(row)
        proj = self._project_pass(rdict, include_patrol_pii=False, now_ts=now)
        proj["plate_number"] = rdict.get("plate_number") or ""
        proj["has_phone"] = bool(rdict.get("visitor_phone"))
        return proj

    def bind_visitor_plate_by_token(
        self,
        invite_token: str,
        plate_number: str,
        visitor_phone: str = "",
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        now = float(now_ts if now_ts is not None else time.time())
        tok = str(invite_token or "").strip()
        norm_plate = normalize_cn_plate(plate_number)
        if not norm_plate:
            raise ValueError("请输入有效的中国车牌号（如 鄂A88990 或新能源 8 位车牌）")
        clean_phone = re.sub(r"[^\d+\-]", "", str(visitor_phone or "").strip())[:20]
        ws_id = self._ws_id()

        with self._lock, self.db._connect() as conn:
            row = conn.execute(
                "SELECT * FROM visitor_passes WHERE workspace_id = ? AND invite_token = ?",
                (ws_id, tok),
            ).fetchone()
            if not row:
                raise ValueError("来访邀约链接无效或不属于当前小区")
            rdict = dict(row)
            if rdict["status"] == "REVOKED" or float(rdict["valid_until"]) <= now:
                raise ValueError("该访客通行码已过期或已被业主作废")
            next_status = "ENTERED" if rdict["status"] == "ENTERED" else "ACTIVE"
            next_phone = clean_phone if clean_phone else str(rdict.get("visitor_phone") or "")
            conn.execute(
                "UPDATE visitor_passes SET plate_number = ?, visitor_phone = ?, status = ? WHERE pass_id = ?",
                (norm_plate, next_phone, next_status, rdict["pass_id"]),
            )
            updated = dict(conn.execute("SELECT * FROM visitor_passes WHERE pass_id = ?", (rdict["pass_id"],)).fetchone())

        proj = self._project_pass(updated, include_patrol_pii=False, now_ts=now)
        proj["plate_number"] = norm_plate
        self.gate_hook.on_pass_activated(proj)
        return proj

    def extend_pass(
        self,
        invite_token: str = "",
        pass_id: str = "",
        add_hours: float = 4.0,
        authorized_unit_id: str = "",
        patrol_override: bool = False,
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Extend an active or recently expired (`<=12h`) visitor pass without exposing neighbor passes."""
        now = float(now_ts if now_ts is not None else time.time())
        tok = str(invite_token or "").strip()
        pid = str(pass_id or "").strip()
        hrs = max(1.0, min(168.0, float(add_hours or 4.0)))
        ws_id = self._ws_id()

        with self._lock, self.db._connect() as conn:
            row = None
            if tok:
                row = conn.execute(
                    "SELECT * FROM visitor_passes WHERE workspace_id = ? AND invite_token = ?",
                    (ws_id, tok),
                ).fetchone()
            elif pid and (patrol_override or authorized_unit_id):
                row = conn.execute(
                    "SELECT * FROM visitor_passes WHERE workspace_id = ? AND pass_id = ?",
                    (ws_id, pid),
                ).fetchone()
            if not row:
                raise ValueError("未找到对应的来访通行凭证或无权顺延")
            rdict = dict(row)
            if not tok and not patrol_override and str(rdict.get("unit_id") or "") != str(authorized_unit_id):
                raise ValueError("仅可顺延本户签发的来访通行码")
            if rdict["status"] == "REVOKED":
                raise ValueError("该通行码已作废，请重新签发")
            old_until = float(rdict.get("valid_until") or 0.0)
            if old_until < now - 12.0 * 3600.0:
                raise ValueError("该通行码过期已超过 12 小时，请重新签发新码")

            new_until = max(old_until, now) + hrs * 3600.0
            dt_end = datetime.datetime.fromtimestamp(new_until)
            dur_lbl = f"已顺延至 {dt_end.strftime('%m-%d %H:%M')}"
            next_st = rdict["status"]
            if next_st == "EXPIRED":
                k_meta = VISITOR_PASS_KINDS.get(rdict["pass_kind"]) or VISITOR_PASS_KINDS["short_visit"]
                next_st = "ACTIVE" if (rdict.get("plate_number") or k_meta.get("pedestrian_only")) else "PENDING_PLATE"

            conn.execute(
                "UPDATE visitor_passes SET valid_until = ?, duration_label = ?, status = ? WHERE pass_id = ?",
                (new_until, dur_lbl, next_st, rdict["pass_id"]),
            )
            updated = dict(conn.execute("SELECT * FROM visitor_passes WHERE pass_id = ?", (rdict["pass_id"],)).fetchone())

        proj = self._project_pass(updated, include_patrol_pii=False, now_ts=now)
        proj["invite_token"] = updated["invite_token"]
        return proj

    def sync_caller_active_passes(self, tokens: List[str], now_ts: Optional[float] = None) -> Dict[str, Any]:
        """
        Sync strictly caller-possessed `invite_token` passes (Redline #3: zero neighbor enumeration):
        - Sweeps expired passes to `EXPIRED` in SQLite.
        - Returns ONLY active passes (`valid_until > now`, `status` not `EXPIRED`/`REVOKED`, and `USED` courier passes only within 10m grace).
        - Returns `purged_tokens` so frontend `localStorage` immediately evicts expired/revoked/used passes!
        """
        now = float(now_ts if now_ts is not None else time.time())
        clean_toks: List[str] = []
        seen_t = set()
        for t in (tokens or [])[:24]:
            ct = str(t or "").strip()
            if 8 <= len(ct) <= 48 and ct not in seen_t:
                seen_t.add(ct)
                clean_toks.append(ct)
        if not clean_toks:
            return {"active": [], "purged_tokens": []}
        ws_id = self._ws_id()
        placeholders = ",".join("?" for _ in clean_toks)
        with self._lock, self.db._connect() as conn:
            self._sweep_expired_passes(conn, ws_id, now)
            rows = conn.execute(
                f"SELECT * FROM visitor_passes WHERE workspace_id = ? AND invite_token IN ({placeholders}) ORDER BY valid_until ASC",
                [ws_id, *clean_toks],
            ).fetchall()
        active_list: List[Dict[str, Any]] = []
        active_tok_set = set()
        for r in rows:
            rd = dict(r)
            proj = self._project_pass(rd, include_patrol_pii=False, now_ts=now)
            st = str(proj.get("status") or "")
            if st in ("REVOKED", "EXPIRED") or float(proj.get("valid_until") or 0.0) <= now:
                continue
            if st == "USED" and (now - float(proj.get("last_entered_at") or 0.0)) > 600.0:
                continue
            when_lbl, is_urg = _format_rel_time_cn(
                float(proj["valid_until"]),
                now,
                created_ts=proj.get("created_at"),
            )
            p_kind_s = str(proj.get("pass_kind") or "short_visit")
            ext_hrs_s = 24 if p_kind_s in ("overnight", "family_long") else 4
            u_short = re.sub(r"[（(].*?[）)]", "", str(proj.get("unit_name") or "")).strip() or str(proj.get("unit_id") or "")
            proj["invite_token"] = rd["invite_token"]
            proj["when_label"] = "单次入园已核销" if st == "USED" else when_lbl
            proj["urgent"] = bool(is_urg) and st != "USED"
            proj["unit_short_name"] = u_short
            proj["can_extend"] = not bool(proj.get("pedestrian_only")) and st != "USED"
            proj["extend_hours"] = ext_hrs_s
            proj["extend_label"] = "延期1天" if ext_hrs_s == 24 else "延期4小时"
            active_list.append(proj)
            active_tok_set.add(rd["invite_token"])
        purged = [t for t in clean_toks if t not in active_tok_set]
        return {"active": active_list, "purged_tokens": purged}

    def get_passes_by_invite_tokens(self, tokens: List[str], now_ts: Optional[float] = None) -> List[Dict[str, Any]]:
        """Fetch strictly caller-possessed `invite_token` passes (zero cross-household enumeration!)."""
        now = float(now_ts if now_ts is not None else time.time())
        clean_toks = []
        seen_t = set()
        for t in (tokens or [])[:24]:
            ct = str(t or "").strip()
            if 8 <= len(ct) <= 48 and ct not in seen_t:
                seen_t.add(ct)
                clean_toks.append(ct)
        if not clean_toks:
            return []
        ws_id = self._ws_id()
        placeholders = ",".join("?" for _ in clean_toks)
        with self._lock, self.db._connect() as conn:
            self._sweep_expired_passes(conn, ws_id, now)
            rows = conn.execute(
                f"SELECT * FROM visitor_passes WHERE workspace_id = ? AND invite_token IN ({placeholders}) ORDER BY valid_until ASC",
                [ws_id, *clean_toks],
            ).fetchall()
        out = []
        for r in rows:
            rd = dict(r)
            if rd.get("status") in ("REVOKED", "USED"):
                continue
            # Keep active passes or passes that expired within the last 2 hours (so owner can 1-tap extend in Today!)
            if float(rd.get("valid_until") or 0.0) < now - 2.0 * 3600.0:
                continue
            proj = self._project_pass(rd, include_patrol_pii=False, now_ts=now)
            proj["invite_token"] = rd["invite_token"]
            out.append(proj)
        return out

    def revoke_pass(self, pass_id: str, invite_token: str = "") -> bool:
        pid = str(pass_id or "").strip()
        tok = str(invite_token or "").strip()
        ws_id = self._ws_id()
        with self._lock, self.db._connect() as conn:
            if tok:
                cur = conn.execute(
                    "UPDATE visitor_passes SET status = 'REVOKED' WHERE workspace_id = ? AND pass_id = ? AND invite_token = ?",
                    (ws_id, pid, tok),
                )
            else:
                cur = conn.execute(
                    "UPDATE visitor_passes SET status = 'REVOKED' WHERE workspace_id = ? AND pass_id = ?",
                    (ws_id, pid),
                )
            ok = cur.rowcount > 0
        if ok:
            self.gate_hook.on_pass_revoked({"pass_id": pid, "workspace_id": ws_id})
        return ok

    def list_recent_passes(self, include_patrol_pii: bool = False, limit: int = 30) -> List[Dict[str, Any]]:
        ws_id = self._ws_id()
        now = time.time()
        with self._lock, self.db._connect() as conn:
            self._sweep_expired_passes(conn, ws_id, now)
            rows = conn.execute(
                "SELECT * FROM visitor_passes WHERE workspace_id = ? ORDER BY created_at DESC LIMIT ?",
                (ws_id, max(1, min(100, int(limit)))),
            ).fetchall()
        return [self._project_pass(dict(r), include_patrol_pii=include_patrol_pii, now_ts=now) for r in rows]

    def verify_or_admit_gate(
        self,
        query: str = "",
        bind_plate: str = "",
        visitor_phone: str = "",
        confirm_admit: bool = False,
        method: str = "code",
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Guard gate lookup & admission by 4-digit code, spoken text, or license plate:
        - Eagerly sweeps expired passes (`valid_until <= now` -> `EXPIRED`).
        - Family/friends passes (`multi_entry=True`) support unlimited re-entries within `valid_until`.
        - Courier passes (`multi_entry=False`) transition to `USED` on 1st admission and block forwarding/re-use!
        """
        now = float(now_ts if now_ts is not None else time.time())
        ws_id = self._ws_id()
        code_q, plate_q = extract_code_or_plate_from_speech(query)
        norm_bind_plate = normalize_cn_plate(bind_plate)
        clean_phone = re.sub(r"[^\d+\-]", "", str(visitor_phone or "").strip())[:20]

        if not code_q and not plate_q and norm_bind_plate:
            plate_q = norm_bind_plate
        if not code_q and not plate_q:
            return {"ok": False, "matched": False, "error": "请输入 4 位通行码、车牌号或直接拍照/语音识别"}

        with self._lock, self.db._connect() as conn:
            self._sweep_expired_passes(conn, ws_id, now)
            candidates = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM visitor_passes WHERE workspace_id = ? AND status != 'REVOKED' ORDER BY created_at DESC LIMIT 200",
                    (ws_id,),
                ).fetchall()
            ]

            def _row_matches_query(r: Dict[str, Any]) -> Tuple[bool, bool]:
                if code_q and str(r["pass_code"]) == code_q:
                    return True, False
                r_plate = str(r.get("plate_number") or "")
                if plate_q and r_plate:
                    if r_plate == plate_q or (len(plate_q) >= 5 and r_plate.endswith(plate_q)):
                        return True, False
                    if plates_fuzzy_equivalent(r_plate, plate_q):
                        return True, True
                return False, False

            matched_row: Optional[Dict[str, Any]] = None
            stale_row: Optional[Dict[str, Any]] = None
            fuzzy_used = False
            for r in candidates:
                hit, is_fuz = _row_matches_query(r)
                if not hit:
                    continue
                r_st = str(r.get("status") or "")
                if float(r["valid_until"]) > now and r_st not in ("EXPIRED", "USED", "REVOKED"):
                    matched_row = r
                    fuzzy_used = is_fuz
                    break
                if stale_row is None:
                    stale_row = r

            if not matched_row:
                if stale_row is not None:
                    st_proj = self._project_pass(stale_row, include_patrol_pii=True, now_ts=now)
                    if stale_row.get("status") == "USED" or (not st_proj.get("multi_entry") and int(stale_row.get("entry_count") or 0) >= 1):
                        used_hm = (
                            datetime.datetime.fromtimestamp(float(stale_row.get("last_entered_at") or now)).strftime("%H:%M")
                            if stale_row.get("last_entered_at")
                            else "刚才"
                        )
                        return {
                            "ok": False,
                            "matched": True,
                            "already_used": True,
                            "extracted_code": code_q,
                            "extracted_plate": plate_q,
                            "error": f"🚫 该外卖/闪送码为一次性凭证，已于 {used_hm} 核销入园，严禁转发二次使用",
                            "pass": st_proj,
                        }
                    exp_hm = datetime.datetime.fromtimestamp(float(stale_row["valid_until"])).strftime("%H:%M")
                    return {
                        "ok": False,
                        "matched": True,
                        "expired": True,
                        "extracted_code": code_q,
                        "extracted_plate": plate_q,
                        "error": f"⏰ 该通行码已于 {exp_hm} 到期自动失效，请勿放行（需业主重新发放或顺延）",
                        "pass": st_proj,
                    }
                return {
                    "ok": True,
                    "matched": False,
                    "extracted_code": code_q,
                    "extracted_plate": plate_q,
                    "message": f"未找到与「{plate_q or code_q}」匹配的有效来访预约单",
                }

            eff_plate = norm_bind_plate or str(matched_row.get("plate_number") or "")
            k_meta = VISITOR_PASS_KINDS.get(matched_row["pass_kind"]) or VISITOR_PASS_KINDS["short_visit"]
            is_ped_only = bool(k_meta.get("pedestrian_only", False))
            is_multi = bool(matched_row.get("multi_entry", 1)) and bool(k_meta.get("multi_entry", True))
            if is_ped_only and (norm_bind_plate or method in ("plate_ocr", "snap_bind")):
                return {
                    "ok": False,
                    "matched": True,
                    "pedestrian_only": True,
                    "error": "🛵 该码为外卖/闪送人行寻楼码，仅限骑行或步行入园，不可用于机动车抬杆放行",
                    "pass": self._project_pass(matched_row, include_patrol_pii=True, now_ts=now),
                }
            if not is_multi and int(matched_row.get("entry_count") or 0) >= 1:
                return {
                    "ok": False,
                    "matched": True,
                    "already_used": True,
                    "error": "🚫 该外卖/闪送码为一次性凭证，已核销入园，不可转发重复使用",
                    "pass": self._project_pass(matched_row, include_patrol_pii=True, now_ts=now),
                }
            needs_plate = bool(k_meta.get("require_plate_for_entry", False)) and not eff_plate

            if norm_bind_plate and norm_bind_plate != matched_row.get("plate_number"):
                next_ph = clean_phone or str(matched_row.get("visitor_phone") or "")
                next_st = "ENTERED" if matched_row["status"] == "ENTERED" else "ACTIVE"
                conn.execute(
                    "UPDATE visitor_passes SET plate_number = ?, visitor_phone = ?, status = ? WHERE pass_id = ?",
                    (norm_bind_plate, next_ph, next_st, matched_row["pass_id"]),
                )
                matched_row["plate_number"] = norm_bind_plate
                matched_row["visitor_phone"] = next_ph
                matched_row["status"] = next_st

            admitted_now = False
            if confirm_admit:
                if needs_plate:
                    return {
                        "ok": False,
                        "matched": True,
                        "needs_plate_binding": True,
                        "error": "家人长期亲情卡需先绑定车牌（请点「📷 拍车牌补绑放行」或输入车牌）",
                        "pass": self._project_pass(matched_row, include_patrol_pii=True, now_ts=now),
                    }
                new_cnt = int(matched_row.get("entry_count") or 0) + 1
                # Multi-entry passes (`short_visit`/`overnight`/`family_long`/`service`) stay `ENTERED` for repeat entry;
                # One-time courier passes (`multi_entry=False`) immediately transition to `USED` (`一次性核销即焚`)!
                admit_status = "ENTERED" if is_multi else "USED"
                conn.execute(
                    """
                    UPDATE visitor_passes
                    SET status = ?, entry_count = ?, last_entered_at = ?, verified_by = ?
                    WHERE pass_id = ?
                    """,
                    (admit_status, new_cnt, now, str(method or "code")[:24], matched_row["pass_id"]),
                )
                matched_row["status"] = admit_status
                matched_row["entry_count"] = new_cnt
                matched_row["last_entered_at"] = now
                admitted_now = True

        proj = self._project_pass(matched_row, include_patrol_pii=True, now_ts=now)
        if admitted_now:
            self.gate_hook.on_gate_admitted(proj, method=method)
        return {
            "ok": True,
            "matched": True,
            "admitted": admitted_now,
            "fuzzy_matched": fuzzy_used,
            "needs_plate_binding": needs_plate,
            "extracted_code": code_q,
            "extracted_plate": plate_q,
            "pass": proj,
        }

    def lookup_plate_for_move_car(self, raw_plate_or_query: str) -> Dict[str, Any]:
        """Patrol yard lookup: find visitor OR delegated tenant contact phone & unit by full/tail license plate."""
        _, plate_q = extract_code_or_plate_from_speech(raw_plate_or_query)
        q_clean = plate_q or re.sub(r"\s+", "", str(raw_plate_or_query or "").upper())[:12]
        if len(q_clean) < 4:
            return {"ok": False, "found": False, "error": "请输入完整车牌或至少后 4 位车牌号"}
        ws_id = self._ws_id()
        now = time.time()
        with self._lock, self.db._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM visitor_passes WHERE workspace_id = ? AND plate_number != '' ORDER BY created_at DESC LIMIT 200",
                (ws_id,),
            ).fetchall()
            tenant_rows = conn.execute(
                "SELECT * FROM tenant_delegations WHERE workspace_id = ? AND status = 'ACTIVE' AND valid_until > ? ORDER BY created_at DESC LIMIT 100",
                (ws_id, now),
            ).fetchall()
        matches: List[Dict[str, Any]] = []
        for tr in tenant_rows:
            td = dict(tr)
            try:
                t_plates = json.loads(td.get("plates_json") or "[]")
            except Exception:
                t_plates = []
            for tp in t_plates:
                if tp == q_clean or tp.endswith(q_clean) or plates_fuzzy_equivalent(tp, q_clean):
                    matches.append(
                        {
                            "pass_id": td["delegation_id"],
                            "unit_id": td["unit_id"],
                            "unit_name": f"{td.get('unit_name') or td['unit_id']}（当值租客）",
                            "pass_kind": "tenant",
                            "pass_kind_label": "🔑 授权租客车辆",
                            "plate_number": tp,
                            "visitor_phone": td.get("tenant_phone") or "",
                            "visitor_phone_masked": mask_phone_public(td.get("tenant_phone") or ""),
                        }
                    )
        for r in rows:
            rd = dict(r)
            p = str(rd.get("plate_number") or "")
            if p == q_clean or p.endswith(q_clean) or plates_fuzzy_equivalent(p, q_clean):
                matches.append(self._project_pass(rd, include_patrol_pii=True, now_ts=now))
        return {"ok": True, "found": bool(matches), "query": q_clean, "matches": matches[:5]}

    # ------------------------------------------------------------------
    # Landlord-to-Tenant Scoped Delegation (`L2` Unit-Isolated, Lease TTL + 0ms Revoke)
    # ------------------------------------------------------------------
    def _project_tenant(self, row_dict: Dict[str, Any], include_token: bool = False, now_ts: Optional[float] = None) -> Dict[str, Any]:
        now = float(now_ts if now_ts is not None else time.time())
        st = str(row_dict.get("status") or "ACTIVE")
        valid_until = float(row_dict.get("valid_until") or 0.0)
        if valid_until <= now and st == "ACTIVE":
            st = "EXPIRED"
        try:
            plates = [str(p) for p in json.loads(row_dict.get("plates_json") or "[]") if p]
        except Exception:
            plates = []
        out: Dict[str, Any] = {
            "delegation_id": row_dict["delegation_id"],
            "workspace_id": row_dict["workspace_id"],
            "unit_id": row_dict["unit_id"],
            "unit_name": row_dict.get("unit_name") or row_dict["unit_id"],
            "tenant_label": row_dict.get("tenant_label") or "本户租客",
            "tenant_phone_masked": mask_phone_public(row_dict.get("tenant_phone") or ""),
            "has_phone": bool(row_dict.get("tenant_phone")),
            "plates": plates,
            "max_plates": max(1, min(3, int(row_dict.get("max_plates") or 1))),
            "allow_long_pass": bool(row_dict.get("allow_long_pass")),
            "status": st,
            "valid_until": valid_until,
            "remaining_days": max(0, int(math.ceil((valid_until - now) / 86400.0))),
        }
        if include_token:
            out["tenant_token"] = row_dict["tenant_token"]
        return out

    def create_tenant_delegation(
        self,
        unit_id: str,
        unit_name: str = "",
        tenant_label: str = "本户租客",
        valid_days: int = 180,
        max_plates: int = 1,
        allow_long_pass: bool = False,
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        now = float(now_ts if now_ts is not None else time.time())
        ws_id = self._ws_id()
        clean_uid = str(unit_id or "").strip()[:24]
        if not clean_uid:
            raise ValueError("请选择授权的楼栋单元")
        days_clamped = max(1, min(730, int(valid_days or 180)))
        max_p = max(0, min(3, int(max_plates if max_plates is not None else 1)))
        did = f"TD_{secrets.token_hex(5).upper()}"
        ttok = f"t_{secrets.token_urlsafe(14)[:18]}"
        valid_until = now + days_clamped * 86400.0

        with self._lock, self.db._connect() as conn:
            conn.execute(
                """
                INSERT INTO tenant_delegations (
                    delegation_id, workspace_id, tenant_token, unit_id, unit_name,
                    tenant_label, tenant_phone, plates_json, max_plates, allow_long_pass,
                    status, created_at, valid_until
                ) VALUES (?, ?, ?, ?, ?, ?, '', '[]', ?, ?, 'ACTIVE', ?, ?)
                """,
                (
                    did,
                    ws_id,
                    ttok,
                    clean_uid,
                    str(unit_name or clean_uid)[:32],
                    str(tenant_label or "本户租客").strip()[:24] or "本户租客",
                    max_p,
                    1 if allow_long_pass else 0,
                    now,
                    valid_until,
                ),
            )
            row = dict(conn.execute("SELECT * FROM tenant_delegations WHERE delegation_id = ?", (did,)).fetchone())
        return self._project_tenant(row, include_token=True, now_ts=now)

    def get_tenant_by_token(self, tenant_token: str, now_ts: Optional[float] = None) -> Optional[Dict[str, Any]]:
        now = float(now_ts if now_ts is not None else time.time())
        tok = str(tenant_token or "").strip()
        if len(tok) < 8:
            return None
        ws_id = self._ws_id()
        with self._lock, self.db._connect() as conn:
            row = conn.execute(
                "SELECT * FROM tenant_delegations WHERE workspace_id = ? AND tenant_token = ?",
                (ws_id, tok),
            ).fetchone()
            if not row:
                return None
            rd = dict(row)
        proj = self._project_tenant(rd, include_token=False, now_ts=now)
        if proj["status"] != "ACTIVE":
            return None
        return proj

    def update_tenant_self(
        self,
        tenant_token: str,
        plate_number: str = "",
        tenant_phone: str = "",
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        now = float(now_ts if now_ts is not None else time.time())
        tok = str(tenant_token or "").strip()
        ws_id = self._ws_id()
        clean_phone = re.sub(r"[^\d+\-]", "", str(tenant_phone or "").strip())[:20]
        norm_p = normalize_cn_plate(plate_number) if plate_number else ""
        if plate_number and str(plate_number).strip() and not norm_p:
            raise ValueError("请输入正确的车牌号（如 鄂A88990）")

        with self._lock, self.db._connect() as conn:
            row = conn.execute(
                "SELECT * FROM tenant_delegations WHERE workspace_id = ? AND tenant_token = ?",
                (ws_id, tok),
            ).fetchone()
            if not row:
                raise ValueError("租客授权链接无效或已收回")
            rd = dict(row)
            if rd["status"] != "ACTIVE" or float(rd["valid_until"]) <= now:
                raise ValueError("租客授权已到期或已被房东收回")
            max_p = max(0, int(rd.get("max_plates") or 1))
            try:
                plates = [str(p) for p in json.loads(rd.get("plates_json") or "[]") if p]
            except Exception:
                plates = []
            if norm_p:
                if max_p <= 0:
                    raise ValueError("当前房东授权未包含车位登记权限")
                if norm_p not in plates:
                    plates = ([norm_p] + plates)[:max_p]
            next_ph = clean_phone if clean_phone else str(rd.get("tenant_phone") or "")
            conn.execute(
                "UPDATE tenant_delegations SET plates_json = ?, tenant_phone = ? WHERE delegation_id = ?",
                (json.dumps(plates, ensure_ascii=False), next_ph, rd["delegation_id"]),
            )
            updated = dict(conn.execute("SELECT * FROM tenant_delegations WHERE delegation_id = ?", (rd["delegation_id"],)).fetchone())
        return self._project_tenant(updated, include_token=False, now_ts=now)

    def revoke_tenant_delegation(self, delegation_id: str, now_ts: Optional[float] = None) -> bool:
        now = float(now_ts if now_ts is not None else time.time())
        did = str(delegation_id or "").strip()
        ws_id = self._ws_id()
        with self._lock, self.db._connect() as conn:
            cur = conn.execute(
                "UPDATE tenant_delegations SET status = 'REVOKED', revoked_at = ? WHERE workspace_id = ? AND delegation_id = ?",
                (now, ws_id, did),
            )
            # Cascade-revoke any active passes issued by this tenant delegation!
            conn.execute(
                "UPDATE visitor_passes SET status = 'REVOKED' WHERE workspace_id = ? AND delegated_by_id = ? AND status IN ('PENDING_PLATE', 'ACTIVE')",
                (ws_id, did),
            )
            return cur.rowcount > 0

    def list_unit_delegations(self, unit_id: str = "") -> List[Dict[str, Any]]:
        ws_id = self._ws_id()
        now = time.time()
        clean_uid = str(unit_id or "").strip()
        with self._lock, self.db._connect() as conn:
            if clean_uid:
                rows = conn.execute(
                    "SELECT * FROM tenant_delegations WHERE workspace_id = ? AND unit_id = ? AND status = 'ACTIVE' ORDER BY created_at DESC LIMIT 20",
                    (ws_id, clean_uid),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM tenant_delegations WHERE workspace_id = ? AND status = 'ACTIVE' ORDER BY created_at DESC LIMIT 30",
                    (ws_id,),
                ).fetchall()
        return [self._project_tenant(dict(r), include_token=True, now_ts=now) for r in rows]

    # ------------------------------------------------------------------
    # Platform-Controlled Scoped Field-Survey Tokens (`fs_...` — Door & Gate Geo-Calibration Only)
    # ------------------------------------------------------------------
    def create_field_survey_token(
        self,
        label: str = "现场门位踩点专链",
        valid_hours: int = 24,
        now_ts: Optional[float] = None,
    ) -> Dict[str, Any]:
        now = float(now_ts if now_ts is not None else time.time())
        ws_id = self._ws_id()
        hrs = max(1, min(168, int(valid_hours or 24)))
        sid = f"FS_{secrets.token_hex(4).upper()}"
        stok = f"fs_{secrets.token_urlsafe(14)[:18]}"
        valid_until = now + hrs * 3600.0
        clean_lbl = str(label or "现场门位踩点专链").strip()[:32] or "现场门位踩点专链"
        with self._lock, self.db._connect() as conn:
            conn.execute(
                """
                INSERT INTO field_survey_tokens (
                    survey_id, workspace_id, survey_token, label, status, updates_count, created_at, valid_until
                ) VALUES (?, ?, ?, ?, 'ACTIVE', 0, ?, ?)
                """,
                (sid, ws_id, stok, clean_lbl, now, valid_until),
            )
        return {
            "survey_id": sid,
            "workspace_id": ws_id,
            "survey_token": stok,
            "label": clean_lbl,
            "status": "ACTIVE",
            "valid_until": valid_until,
            "remaining_hours": hrs,
            "updates_count": 0,
        }

    def verify_field_survey_token(self, survey_token: str, bump_count: bool = False, now_ts: Optional[float] = None) -> Optional[Dict[str, Any]]:
        now = float(now_ts if now_ts is not None else time.time())
        tok = str(survey_token or "").strip()
        if len(tok) < 8:
            return None
        ws_id = self._ws_id()
        with self._lock, self.db._connect() as conn:
            row = conn.execute(
                "SELECT * FROM field_survey_tokens WHERE workspace_id = ? AND survey_token = ?",
                (ws_id, tok),
            ).fetchone()
            if not row:
                return None
            rd = dict(row)
            if rd["status"] != "ACTIVE" or float(rd["valid_until"]) <= now:
                return None
            if bump_count:
                conn.execute(
                    "UPDATE field_survey_tokens SET updates_count = updates_count + 1 WHERE survey_id = ?",
                    (rd["survey_id"],),
                )
                rd["updates_count"] = int(rd.get("updates_count") or 0) + 1
            return rd

    def revoke_field_survey_token(self, survey_id: str, now_ts: Optional[float] = None) -> bool:
        now = float(now_ts if now_ts is not None else time.time())
        ws_id = self._ws_id()
        with self._lock, self.db._connect() as conn:
            cur = conn.execute(
                "UPDATE field_survey_tokens SET status = 'REVOKED', revoked_at = ? WHERE workspace_id = ? AND survey_id = ?",
                (now, ws_id, str(survey_id or "").strip()),
            )
            return cur.rowcount > 0

    def list_field_survey_tokens(self, now_ts: Optional[float] = None) -> List[Dict[str, Any]]:
        now = float(now_ts if now_ts is not None else time.time())
        ws_id = self._ws_id()
        with self._lock, self.db._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM field_survey_tokens WHERE workspace_id = ? AND status = 'ACTIVE' AND valid_until > ? ORDER BY created_at DESC LIMIT 15",
                (ws_id, now),
            ).fetchall()
        return [
            {
                "survey_id": r["survey_id"],
                "survey_token": r["survey_token"],
                "label": r["label"],
                "updates_count": int(r["updates_count"] or 0),
                "remaining_hours": max(0, int(round((float(r["valid_until"]) - now) / 3600.0))),
                "valid_until": float(r["valid_until"]),
            }
            for r in rows
        ]

    def _list_active_known_plates(self, limit: int = 80) -> List[str]:
        ws_id = self._ws_id()
        now = time.time()
        plates: List[str] = []
        with self._lock, self.db._connect() as conn:
            rows = conn.execute(
                "SELECT plate_number FROM visitor_passes WHERE workspace_id = ? AND status != 'REVOKED' AND valid_until > ? AND plate_number != '' ORDER BY created_at DESC LIMIT ?",
                (ws_id, now - 7 * 86400.0, limit),
            ).fetchall()
            for r in rows:
                p = str(r["plate_number"] or "").strip().upper()
                if p and p not in plates:
                    plates.append(p)
            t_rows = conn.execute(
                "SELECT plates_json FROM tenant_delegations WHERE workspace_id = ? AND status = 'ACTIVE' AND valid_until > ? LIMIT 40",
                (ws_id, now),
            ).fetchall()
            for tr in t_rows:
                try:
                    for tp in json.loads(tr["plates_json"] or "[]"):
                        tpu = str(tp or "").strip().upper()
                        if tpu and tpu not in plates:
                            plates.append(tpu)
                except Exception:
                    pass
        return plates

    def recognize_plate_ram(
        self,
        raw_image_bytes: bytes,
        telemetry_store: Optional[Any] = None,
        post_fn: Optional[Callable[..., Any]] = None,
        vision_pipeline: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        2-Tier RAM-Only Plate Recognizer (`OpenCV >= 0.90` instant fast-path -> `VLM Crop Verification` fallback):
        Zero disk writes; enforces 7-char oil vs 8-char NEV Poka-Yoke rules.
        """
        from app.plate_recognizer import recognize_plate_hybrid_ram

        res = recognize_plate_hybrid_ram(
            raw_image_bytes=raw_image_bytes,
            vision_pipeline=vision_pipeline,
            known_plates=self._list_active_known_plates(),
            telemetry_store=telemetry_store,
            ws_id=self._ws_id(),
            opencv_threshold=0.90,
            post_fn=post_fn,
        )
        if telemetry_store is not None and res.get("engine") == "vlm_verified":
            try:
                telemetry_store.record_ai_cost(
                    feature_key="visitor_plate_ocr",
                    model_name=str((config_manager.get().get("vlm") or {}).get("model") or "gpt-4o"),
                    prompt_tokens=320,
                    cached_tokens=0,
                    completion_tokens=28,
                    provider="azure_foundry_vlm",
                )
            except Exception:
                pass
        return res


def _decode_json_body(handler: Any, max_bytes: int = 5 * 1024 * 1024) -> Dict[str, Any]:
    raw_len = int(handler.headers.get("Content-Length") or "0")
    if raw_len <= 0:
        return {}
    if raw_len > max_bytes:
        raise ValueError("上传载荷超出内存安全上限")
    raw = handler.rfile.read(raw_len)
    return json.loads(raw.decode("utf-8")) if raw else {}


def _decode_b64_img_bytes(b64_str: str) -> bytes:
    s = str(b64_str or "").strip()
    if not s:
        return b""
    if "," in s:
        s = s.split(",", 1)[1]
    return base64.b64decode(s)


def _extract_any_token(qs: Dict[str, List[str]], headers: Any, body: Optional[Dict[str, Any]] = None) -> str:
    for k in ("token", "k", "admin_token", "patrol_token"):
        if qs.get(k) and str(qs[k][0]).strip():
            return str(qs[k][0]).strip()
    for hk in ("X-Parking-Token", "X-Workspace-Admin-Token"):
        hv = str(headers.get(hk) or "").strip()
        if hv:
            return hv
    auth_h = str(headers.get("Authorization") or "").strip()
    if auth_h.lower().startswith("bearer "):
        return auth_h[7:].strip()
    if isinstance(body, dict) and str(body.get("token") or "").strip():
        return str(body["token"]).strip()
    return ""


def _extract_host_verify_token(qs: Dict[str, List[str]], headers: Any, body: Optional[Dict[str, Any]] = None) -> str:
    if isinstance(body, dict) and str(body.get("host_verify_token") or "").strip():
        return str(body["host_verify_token"]).strip()
    if qs.get("host_verify_token") and str(qs["host_verify_token"][0]).strip():
        return str(qs["host_verify_token"][0]).strip()
    hv = str(headers.get("X-Host-Verify-Token") or "").strip()
    if hv:
        return hv
    cookie_raw = str(headers.get("Cookie") or "")
    for seg in cookie_raw.split(";"):
        k_v = seg.strip().split("=", 1)
        if len(k_v) == 2 and k_v[0].strip() == "cp_host_tok":
            return k_v[1].strip()
    return ""


def _build_host_cookie_header(headers: Any, token_val: str) -> str:
    host_raw = str(headers.get("X-Forwarded-Host") or headers.get("Host") or "").split(",")[0].strip().split(":")[0].lower()
    dom_part = ""
    m_sub = re.match(r"^(?:voice|parking|admin|console|manage|ops)\.([a-z0-9.-]+\.[a-z]{2,})$", host_raw)
    if m_sub and m_sub.group(1):
        dom_part = f"; Domain=.{m_sub.group(1)}"
    xf_proto = str(headers.get("X-Forwarded-Proto") or "").lower()
    cf_vis = str(headers.get("CF-Visitor") or "").lower()
    sec_part = "; Secure" if ("https" in xf_proto or '"https"' in cf_vis) else ""
    return f"cp_host_tok={token_val}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax{dom_part}{sec_part}"


def resolve_scoped_parking_read_access(
    ctx: Any,
    qs: Dict[str, List[str]],
    headers: Any,
    requested_unit_id: Optional[str],
) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Checks if a request without global `access_token` carries a valid scoped credential:
    - Non-courier Visitor Pass (`visit` / `invite_token` / `X-Visit-Token`): allowed ONLY for `pass.unit_id`;
      Courier passes (`pedestrian_only=True`) are explicitly denied (`(False, None, error_msg)`).
    - Active Tenant Delegation (`tenant` / `tenant_token` / `X-Tenant-Token`): allowed ONLY for `tenant.unit_id`.
    - Verified Owner Host Token (`X-Host-Verify-Token` / `cp_host_tok` cookie): allowed.
    Returns `(authorized, enforced_unit_id_or_requested, explicit_deny_error)`.
    """
    vp_mgr: VisitorPassManager = ctx.visitor_passes
    inv_tok = (
        str((qs.get("visit") or qs.get("invite_token") or [""])[0]).strip()
        or str(headers.get("X-Visit-Token") or "").strip()
    )
    if inv_tok:
        rec = vp_mgr.get_by_invite_token(inv_tok)
        if not rec or rec.get("status") in ("REVOKED", "EXPIRED"):
            return False, None, "来访通行证已过期或已作废"
        if rec.get("pedestrian_only"):
            return False, None, "外卖/闪送人行凭证仅提供寻楼路线，不开放车位查询"
        if requested_unit_id and str(requested_unit_id) != str(rec["unit_id"]):
            return False, None, "访客通行证仅限查询受访单元附近空车位"
        return True, str(rec["unit_id"]), None

    ten_tok = (
        str((qs.get("tenant") or qs.get("tenant_token") or [""])[0]).strip()
        or str(headers.get("X-Tenant-Token") or "").strip()
    )
    if ten_tok:
        ten = vp_mgr.get_tenant_by_token(ten_tok)
        if not ten:
            return False, None, "租客授权已到期或已被房东收回"
        if requested_unit_id and str(requested_unit_id) != str(ten["unit_id"]):
            return False, None, "租客授权仅限查询本单元车位"
        return True, str(ten["unit_id"]), None

    htok = _extract_host_verify_token(qs, headers)
    if htok:
        h_sess = vp_mgr.verify_host_token(htok)
        if h_sess:
            return True, requested_unit_id or h_sess["unit_id"], None

    return False, requested_unit_id, None


def try_handle_visitor_and_inspection_http(
    handler: Any,
    ctx: Any,
    method: str,
    path: str,
    qs: Dict[str, List[str]],
    client_ip: str,
) -> bool:
    """
    Unified HTTP router shared across `:18791` (`voice.*`), `:18790` (`/patrol`), and `:8790` Admin:
    Handles `/api/visitor/*` and `/api/patrol/{passes,verify-visitor,ocr-plate,lookup-plate,spot-audit,report-violation}`.
    """
    from app.security_shield import auth_shield

    vp_mgr: VisitorPassManager = ctx.visitor_passes
    ws_id = getattr(ctx, "workspace_id", "default")

    if method == "GET":
        if path == "/api/visitor/presets":
            htok_p = _extract_host_verify_token(qs, handler.headers)
            h_sess_p = vp_mgr.verify_host_token(htok_p) if htok_p else None
            r_cnt = vp_mgr.count_owner_roster()
            handler._send_json(
                {
                    "ok": True,
                    "community_name": ctx.community_name(),
                    "kinds": list(VISITOR_PASS_KINDS.values()),
                    "units": ctx.db.list_units(),
                    "roster_active": r_cnt > 0,
                    "roster_count": r_cnt,
                    "host_session": h_sess_p,
                }
            )
            return True

        if path == "/api/owner/status":
            htok_s = _extract_host_verify_token(qs, handler.headers)
            h_sess_s = vp_mgr.verify_host_token(htok_s) if htok_s else None
            r_cnt_s = vp_mgr.count_owner_roster()
            handler._send_json(
                {
                    "ok": True,
                    "roster_active": r_cnt_s > 0,
                    "roster_count": r_cnt_s,
                    "host_session": h_sess_s,
                }
            )
            return True

        if path == "/api/owner/room-hint":
            locked_rh, retry_rh = auth_shield.check_locked("owner_verify", ws_id, client_ip)
            if locked_rh:
                handler._send_json({"ok": False, "error": f"查询过于频繁，请 {retry_rh} 秒后再试"}, 429)
                return True
            u_rh = str((qs.get("unit_id") or [""])[0]).strip()
            rm_rh = str((qs.get("room_no") or [""])[0]).strip()
            hints = vp_mgr.get_room_owner_hints(u_rh, rm_rh)
            handler._send_json({"ok": True, "unit_id": u_rh, "room_no": rm_rh, "owners": hints})
            return True

        if path == "/api/patrol/global-presets":
            handler._send_json({"ok": True, **vp_mgr.get_patrol_global_presets()})
            return True

        if path == "/api/admin/owner-roster":
            adm_t_r = _extract_any_token(qs, handler.headers)
            if not (ctx.verify_admin_token(adm_t_r) or ctx.verify_patrol_token(adm_t_r)):
                handler._send_json({"ok": False, "error": "需要平台管理或物业管家口令"}, 401)
                return True
            u_flt = str((qs.get("unit_id") or [""])[0]).strip()
            entries = vp_mgr.list_owner_roster(unit_id=u_flt)
            handler._send_json({"ok": True, "total": vp_mgr.count_owner_roster(), "entries": entries})
            return True

        if path == "/api/visitor/invite":
            inv_tok = str((qs.get("invite_token") or qs.get("visit") or [""])[0]).strip()
            now_inv = time.time()
            rec = vp_mgr.get_by_invite_token(inv_tok, now_ts=now_inv)
            if not rec:
                handler._send_json({"ok": False, "error": "来访邀约链接无效或已失效"}, 404)
                return True
            st_inv = str(rec.get("status") or "")
            if st_inv == "REVOKED":
                handler._send_json({"ok": False, "revoked": True, "error": "该来访通行码已被业主作废"}, 410)
                return True
            if st_inv == "EXPIRED":
                handler._send_json({"ok": False, "expired": True, "error": "该通行码已到期自动失效，请联系业主重新发放"}, 410)
                return True
            if st_inv == "USED":
                # One-time courier pass already scanned at gate:
                # Immediately wipe 4-digit gate code so forwarding to another person CANNOT pass the gate;
                # keep indoor walking map for 10m so the admitted rider can finish delivering to the unit door!
                entered_ago = now_inv - float(rec.get("last_entered_at") or 0.0)
                if entered_ago > 600.0:
                    handler._send_json(
                        {"ok": False, "used": True, "error": "该外卖寻楼码已完成单次入园核销并失效，无法再次使用"},
                        410,
                    )
                    return True
                rec = dict(rec)
                rec["pass_code"] = "已核销"

            ws_pub = ctx.get_public_workspace_profile(include_templates=False)
            is_ped = bool(rec.get("pedestrian_only"))
            wayfinding = build_sanitized_wayfinding_payload(
                ctx,
                target_unit_id=rec["unit_id"],
                pedestrian_only=is_ped,
            )
            if is_ped:
                welcome_txt = (
                    f"单次入园码已核销（转发无效），送往{rec['unit_name']}：{wayfinding['summary_instruction']}。"
                    if st_inv == "USED"
                    else f"骑手您好，送往{rec['unit_name']}：{wayfinding['summary_instruction']}。"
                )
                rec_park_out = {"total_effective_free": 0, "primary": None, "voice_text": welcome_txt}
            else:
                rec_park = ctx.recommender.recommend(
                    unit_id=rec["unit_id"],
                    vehicle_type="sedan",
                    acquire_lock=False,
                )
                comm_nm = ctx.community_name().split("·")[0].strip()
                prim_z = rec_park.get("primary")
                if prim_z:
                    welcome_txt = (
                        f"尊敬的{rec['unit_name']}访客您好，欢迎光临{comm_nm}。"
                        f"当前院内还有{rec_park.get('total_effective_free', 0)}个空车位，"
                        f"优先推荐您停往{prim_z.get('zone_name')}，步行至{rec['unit_name']}约{round(float(prim_z.get('walk_meters') or prim_z.get('distance_m') or 35))}米。"
                    )
                else:
                    welcome_txt = f"尊敬的{rec['unit_name']}访客您好，欢迎光临{comm_nm}。当前院内地面车位暂满，建议留意周边临停引导。"
                rec_park_out = {
                    "total_effective_free": rec_park.get("total_effective_free", 0),
                    "primary": prim_z,
                    "voice_text": welcome_txt,
                }
            eff_arr_lat = ws_pub.get("arrival_lat")
            eff_arr_lon = ws_pub.get("arrival_lon")
            if (eff_arr_lat is None or eff_arr_lon is None) and isinstance(wayfinding, dict):
                wf_gates = wayfinding.get("gates") or []
                near_g = next(
                    (g for g in wf_gates if g.get("is_nearest") and g.get("lat") is not None and g.get("lon") is not None),
                    None,
                )
                if near_g is None:
                    near_g = next(
                        (g for g in wf_gates if g.get("lat") is not None and g.get("lon") is not None),
                        None,
                    )
                if near_g is not None:
                    eff_arr_lat = float(near_g["lat"])
                    eff_arr_lon = float(near_g["lon"])

            handler._send_json(
                {
                    "ok": True,
                    "community_name": ctx.community_name(),
                    "arrival_city": ws_pub.get("arrival_city") or "武汉",
                    "arrival_place": ws_pub.get("arrival_place") or config_manager.get().get("voice_gateway", {}).get("arrival_place", ""),
                    "arrival_lat": eff_arr_lat,
                    "arrival_lon": eff_arr_lon,
                    "pass": rec,
                    "visitor_welcome_text": welcome_txt,
                    "wayfinding": wayfinding,
                    "parking_recommendation": rec_park_out,
                }
            )
            return True

        if path == "/api/visitor/wayfinding":
            inv_tok = str((qs.get("invite_token") or qs.get("visit") or [""])[0]).strip()
            ten_tok = str((qs.get("tenant_token") or qs.get("tenant") or [""])[0]).strip()
            tok_q = _extract_any_token(qs, handler.headers)
            ped_only = str((qs.get("pedestrian_only") or ["0"])[0]).strip() == "1"
            target_uid = str((qs.get("unit_id") or [""])[0]).strip()

            if inv_tok:
                now_wf = time.time()
                rec_w = vp_mgr.get_by_invite_token(inv_tok, now_ts=now_wf)
                if not rec_w or rec_w.get("status") in ("REVOKED", "EXPIRED"):
                    handler._send_json({"ok": False, "error": "通行证已失效"}, 404)
                    return True
                if rec_w.get("status") == "USED" and (now_wf - float(rec_w.get("last_entered_at") or 0.0)) > 600.0:
                    handler._send_json({"ok": False, "error": "一次性寻楼码已完成配送失效"}, 410)
                    return True
                target_uid = rec_w["unit_id"]
                ped_only = ped_only or bool(rec_w.get("pedestrian_only"))
            elif ten_tok:
                ten_w = vp_mgr.get_tenant_by_token(ten_tok)
                if not ten_w:
                    handler._send_json({"ok": False, "error": "租客授权已失效"}, 403)
                    return True
                target_uid = ten_w["unit_id"]
            else:
                if not (ctx.verify_viewer_token(tok_q) or ctx.verify_patrol_token(tok_q)):
                    handler._send_json({"ok": False, "error": "需要访问授权"}, 401)
                    return True

            ox_raw = (qs.get("origin_x") or [""])[0].strip()
            oy_raw = (qs.get("origin_y") or [""])[0].strip()
            ulat_raw = (qs.get("user_lat") or [""])[0].strip()
            ulon_raw = (qs.get("user_lon") or [""])[0].strip()
            uacc_raw = (qs.get("accuracy_m") or ["15"])[0].strip()
            orig_xy: Optional[Tuple[float, float]] = None
            gps_meta: Optional[Dict[str, Any]] = None

            if ulat_raw and ulon_raw:
                smap_g = ctx.db.get_site_map(include_backdrop=False)
                ws_prof_g = ctx.get_public_workspace_profile(include_templates=False)
                gps_sol = solve_gps_to_floorplan_xy(
                    float(ulat_raw),
                    float(ulon_raw),
                    float(uacc_raw or 15.0),
                    smap_g,
                    ctx.db.list_units(),
                    ws_prof_g,
                )
                if not gps_sol.get("ok"):
                    handler._send_json(gps_sol, 200)
                    return True
                orig_xy = (gps_sol["x"], gps_sol["y"])
                gps_meta = gps_sol
            elif ox_raw and oy_raw:
                try:
                    orig_xy = (float(ox_raw), float(oy_raw))
                except ValueError:
                    orig_xy = None
            wf = build_sanitized_wayfinding_payload(
                ctx,
                target_unit_id=target_uid or "5-1",
                origin_gate=str((qs.get("origin_gate") or [""])[0]).strip(),
                origin_unit=str((qs.get("origin_unit") or [""])[0]).strip(),
                origin_xy=orig_xy,
                pedestrian_only=ped_only,
                origin_parking=str((qs.get("origin_parking") or ["0"])[0]).strip() == "1",
            )
            if gps_meta:
                wf["origin"]["label"] = gps_meta["landmark_label"]
                wf["gps_location"] = gps_meta
                wf["summary_instruction"] = f"📍 {gps_meta['landmark_label']}出发 · " + wf["summary_instruction"].split("，", 1)[-1]
            handler._send_json(wf)
            return True

        if path == "/api/tenant/info":
            ten_tok = str((qs.get("tenant_token") or qs.get("tenant") or [""])[0]).strip()
            ten = vp_mgr.get_tenant_by_token(ten_tok)
            if not ten:
                handler._send_json({"ok": False, "error": "租客授权链接无效、已到期或已被房东收回"}, 404)
                return True
            handler._send_json({"ok": True, "community_name": ctx.community_name(), "tenant": ten})
            return True

        if path == "/api/tenant/list":
            tok_l = _extract_any_token(qs, handler.headers)
            if not (ctx.verify_viewer_token(tok_l) or ctx.verify_patrol_token(tok_l)):
                handler._send_json({"ok": False, "error": "请先输入小区访问口令"}, 401)
                return True
            uid_f = str((qs.get("unit_id") or [""])[0]).strip()
            handler._send_json({"ok": True, "delegations": vp_mgr.list_unit_delegations(uid_f)})
            return True

        if path in ("/field-calibrate", "/field-calibrate/"):
            from app.field_calibrator import render_field_calibrator_html
            from http import HTTPStatus

            html_b = render_field_calibrator_html(ctx.community_name(), ws_id).encode("utf-8")
            handler.send_response(HTTPStatus.OK)
            handler.send_header("Content-Type", "text/html; charset=utf-8")
            handler.send_header("Content-Length", str(len(html_b)))
            handler.send_header("Cache-Control", "no-store")
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(html_b)
            return True

        if path == "/api/field-survey/state":
            stok = str((qs.get("survey_token") or qs.get("survey") or [""])[0]).strip()
            adm_t = _extract_any_token(qs, handler.headers)
            has_survey = vp_mgr.verify_field_survey_token(stok) is not None if stok else False
            has_admin = ctx.verify_admin_token(adm_t)
            if not (has_survey or has_admin):
                handler._send_json({"ok": False, "error": "需要平台管理口令或有效的限时现场踩点专链"}, 401 if not stok else 403)
                return True
            smap_fs = ctx.db.get_site_map(include_backdrop=False)
            topo_fs = smap_fs.get("topology") or {}
            aspect_fs = max(0.45, min(2.6, float(smap_fs.get("aspect_ratio") or 1.45)))
            ww_fs = round(100.0 * aspect_fs, 3) if aspect_fs >= 1.0 else 100.0
            wh_fs = 100.0 if aspect_fs >= 1.0 else round(100.0 / aspect_fs, 3)
            gates_fs = []
            anchor_cnt = 0
            for g in topo_fs.get("gates") or []:
                has_g = g.get("lat") not in (None, "") and g.get("lon") not in (None, "")
                if has_g:
                    anchor_cnt += 1
                gates_fs.append(
                    {
                        "gate_id": str(g.get("gate_id") or ""),
                        "name": str(g.get("name") or "入口"),
                        "x": float(g.get("x", 47.0)),
                        "y": float(g.get("y", 96.5)),
                        "lat": float(g["lat"]) if has_g else None,
                        "lon": float(g["lon"]) if has_g else None,
                        "has_gps": has_g,
                    }
                )
            units_fs = []
            for u in ctx.db.list_units():
                has_u = u.get("door_lat") not in (None, "") and u.get("door_lon") not in (None, "")
                if has_u:
                    anchor_cnt += 1
                units_fs.append(
                    {
                        "unit_id": u["unit_id"],
                        "name": u.get("name") or u["unit_id"],
                        "map_x": float(u.get("map_x") or 50.0),
                        "map_y": float(u.get("map_y") or 50.0),
                        "door_x": float(u.get("door_x") if u.get("door_x") is not None else u.get("map_x", 50.0)),
                        "door_y": float(u.get("door_y") if u.get("door_y") is not None else u.get("map_y", 50.0)),
                        "lat": float(u["door_lat"]) if has_u else None,
                        "lon": float(u["door_lon"]) if has_u else None,
                        "has_gps": has_u,
                    }
                )
            handler._send_json(
                {
                    "ok": True,
                    "community_name": ctx.community_name(),
                    "world_w": ww_fs,
                    "world_h": wh_fs,
                    "anchor_count": anchor_cnt,
                    "gates": gates_fs,
                    "units": units_fs,
                    "roads": [{"points": r.get("points") or [], "width": float(r.get("width") or 4.4)} for r in (topo_fs.get("roads") or []) if r.get("points")],
                    "walkways": [{"points": w.get("points") or []} for w in (topo_fs.get("walkways") or []) if w.get("points")],
                }
            )
            return True

        if path == "/api/field-survey/list-tokens":
            adm_t = _extract_any_token(qs, handler.headers)
            if not ctx.verify_admin_token(adm_t):
                handler._send_json({"ok": False, "error": "仅平台管理员可查看现场踩点专链"}, 401)
                return True
            handler._send_json({"ok": True, "tokens": vp_mgr.list_field_survey_tokens()})
            return True

        if path == "/api/today/briefing":
            tok_tb = _extract_any_token(qs, handler.headers)
            inv_tb = str((qs.get("invite_token") or qs.get("visit") or [""])[0]).strip()
            ten_tb = str((qs.get("tenant_token") or qs.get("tenant") or [""])[0]).strip()
            htok_tb = _extract_host_verify_token(qs, handler.headers)
            role_h = str((qs.get("role") or ["auto"])[0]).strip().lower()
            is_pat = bool(ctx.verify_patrol_token(tok_tb))
            if not inv_tb and not ten_tb and role_h != "patrol":
                if not (ctx.verify_viewer_token(tok_tb) or is_pat):
                    handler._send_json({"ok": False, "error": "请先验证小区访问口令"}, 401)
                    return True
            if role_h == "patrol" and not is_pat:
                handler._send_json({"ok": False, "error": "需要物业门岗或管理口令"}, 401)
                return True
            raw_my_toks = [t for t in str((qs.get("my_tokens") or [""])[0]).split(",") if t.strip()]
            brief_out = build_role_today_briefing(
                ctx,
                role_hint=role_h,
                unit_id=str((qs.get("unit_id") or qs.get("unit") or [""])[0]).strip(),
                invite_token=inv_tb,
                tenant_token=ten_tb,
                host_verify_token=htok_tb,
                patrol_authed=is_pat,
                my_invite_tokens=raw_my_toks,
                use_ai_lead=str((qs.get("ai") or ["1"])[0]).strip() != "0",
            )
            handler._send_json(brief_out)
            return True

        if path == "/api/patrol/passes":
            tok = _extract_any_token(qs, handler.headers)
            locked, retry_s = auth_shield.check_locked("patrol", ws_id, client_ip)
            if locked:
                handler._send_json({"ok": False, "error": f"尝试过多，请 {retry_s} 秒后再试"}, 429)
                return True
            if not ctx.verify_patrol_token(tok):
                if tok:
                    auth_shield.record_outcome("patrol", ws_id, client_ip, False)
                handler._send_json({"ok": False, "error": "需要物业门岗/巡逻口令"}, 401)
                return True
            auth_shield.record_outcome("patrol", ws_id, client_ip, True)
            handler._send_json({"ok": True, "passes": vp_mgr.list_recent_passes(include_patrol_pii=True, limit=30)})
            return True

        return False

    if method != "POST":
        return False

    if path not in (
        "/api/today/briefing",
        "/api/voice/intent-hub",
        "/api/owner/verify",
        "/api/admin/owner-roster/parse-preview",
        "/api/admin/owner-roster/import",
        "/api/admin/owner-roster/delete",
        "/api/admin/owner-roster/reset-unit",
        "/api/patrol/global-presets",
        "/api/patrol/clear-emergency-notice",
        "/api/visitor/create",
        "/api/visitor/my-passes",
        "/api/visitor/extend",
        "/api/visitor/parse-speech",
        "/api/visitor/bind-plate",
        "/api/visitor/revoke",
        "/api/tenant/create",
        "/api/tenant/update-self",
        "/api/tenant/revoke",
        "/api/field-survey/create-token",
        "/api/field-survey/revoke-token",
        "/api/field-survey/calibrate-node",
        "/api/patrol/verify-visitor",
        "/api/patrol/ocr-plate",
        "/api/patrol/lookup-plate",
        "/api/patrol/spot-audit",
        "/api/patrol/report-violation",
    ):
        return False

    try:
        body = _decode_json_body(handler)
    except ValueError as ve:
        handler._send_json({"ok": False, "error": str(ve)}, 413)
        return True
    except Exception:
        handler._send_json({"ok": False, "error": "无效的 JSON 请求格式"}, 400)
        return True

    tok = _extract_any_token(qs, handler.headers, body)

    if path == "/api/visitor/my-passes":
        raw_toks = body.get("invite_tokens") or []
        if not isinstance(raw_toks, list):
            raw_toks = []
        sync_res = vp_mgr.sync_caller_active_passes([str(x) for x in raw_toks[:24]])
        handler._send_json({"ok": True, **sync_res})
        return True

    if path == "/api/voice/intent-hub":
        from app.plate_recognizer import classify_voice_intent_hub

        inv_ih = str(body.get("invite_token") or "").strip()
        ten_ih = str(body.get("tenant_token") or "").strip()
        if not inv_ih and not ten_ih:
            if not (ctx.verify_viewer_token(tok) or ctx.verify_patrol_token(tok)):
                handler._send_json({"ok": False, "error": "请先验证访问口令"}, 401)
                return True
        hub_res = classify_voice_intent_hub(
            raw_text=str(body.get("text") or body.get("question") or ""),
            units=ctx.db.list_units(),
            current_unit_id=str(body.get("unit_id") or ""),
            known_plates=vp_mgr._list_active_known_plates(),
            ws_id=ws_id,
        )
        handler._send_json(hub_res)
        return True

    if path == "/api/today/briefing":
        inv_tb = str(body.get("invite_token") or (qs.get("invite_token") or qs.get("visit") or [""])[0]).strip()
        ten_tb = str(body.get("tenant_token") or (qs.get("tenant_token") or qs.get("tenant") or [""])[0]).strip()
        htok_tb = _extract_host_verify_token(qs, handler.headers, body)
        role_h = str(body.get("role") or "auto").strip().lower()
        is_pat = bool(ctx.verify_patrol_token(tok))
        if not inv_tb and not ten_tb and role_h != "patrol":
            if not (ctx.verify_viewer_token(tok) or is_pat):
                handler._send_json({"ok": False, "error": "请先验证小区访问口令"}, 401)
                return True
        if role_h == "patrol" and not is_pat:
            handler._send_json({"ok": False, "error": "需要物业门岗或管理口令"}, 401)
            return True
        my_toks = body.get("my_invite_tokens") if isinstance(body.get("my_invite_tokens"), list) else []
        brief_out = build_role_today_briefing(
            ctx,
            role_hint=role_h,
            unit_id=str(body.get("unit_id") or ""),
            invite_token=inv_tb,
            tenant_token=ten_tb,
            host_verify_token=htok_tb,
            patrol_authed=is_pat,
            my_invite_tokens=my_toks,
            prefs=body.get("prefs") if isinstance(body.get("prefs"), dict) else None,
            use_ai_lead=bool(body.get("use_ai_lead", True)),
        )
        handler._send_json(brief_out)
        return True

    if path == "/api/patrol/clear-emergency-notice":
        if not ctx.verify_patrol_token(tok):
            handler._send_json({"ok": False, "error": "需要物业门岗或管理口令"}, 401)
            return True
        cur_em = ctx.db.get_ad_campaign("AD_PATROL_EMERGENCY")
        if cur_em:
            ctx.ads.toggle_campaign("AD_PATROL_EMERGENCY", enabled=False)
        handler._send_json({"ok": True, "cleared": bool(cur_em)})
        return True

    if path == "/api/visitor/extend":
        inv_ext = str(body.get("invite_token") or "").strip()
        pid_ext = str(body.get("pass_id") or "").strip()
        htok_ext = _extract_host_verify_token(qs, handler.headers, body)
        hsess_ext = vp_mgr.verify_host_token(htok_ext) if htok_ext else None
        is_pat_ext = bool(ctx.verify_patrol_token(tok))
        try:
            ext_res = vp_mgr.extend_pass(
                invite_token=inv_ext,
                pass_id=pid_ext,
                add_hours=float(body.get("add_hours") or 4.0),
                authorized_unit_id=str(hsess_ext["unit_id"]) if hsess_ext else "",
                patrol_override=is_pat_ext,
            )
            handler._send_json({"ok": True, "pass": ext_res})
        except ValueError as ve:
            handler._send_json({"ok": False, "error": str(ve)}, 400)
        return True

    if path == "/api/owner/verify":
        locked_ov, retry_ov = auth_shield.check_locked("owner_verify", ws_id, client_ip)
        if locked_ov:
            handler._send_json({"ok": False, "error": f"核验尝试过于频繁，请 {retry_ov} 秒后再试"}, 429)
            return True
        res_ov = vp_mgr.verify_owner_identity(
            unit_id=str(body.get("unit_id") or ""),
            owner_name=str(body.get("owner_name") or body.get("name") or ""),
            phone_last4=str(body.get("phone_last4") or body.get("phone") or ""),
            room_no=str(body.get("room_no") or ""),
            surname_hint=str(body.get("surname_hint") or ""),
        )
        if not res_ov.get("ok"):
            if res_ov.get("strike"):
                auth_shield.record_outcome("owner_verify", ws_id, client_ip, False)
            status_ov = 200 if res_ov.get("need_phone_last4") and not res_ov.get("strike") else 403
            handler._send_json(res_ov, status_ov)
            return True
        auth_shield.record_outcome("owner_verify", ws_id, client_ip, True)
        cookie_hdr = _build_host_cookie_header(handler.headers, str(res_ov["host_verify_token"]))
        try:
            handler._send_json(res_ov, 200, extra_headers={"Set-Cookie": cookie_hdr})
        except TypeError:
            handler._send_json(res_ov, 200)
        return True

    if path == "/api/patrol/global-presets":
        if not (ctx.verify_patrol_token(tok) or ctx.verify_admin_token(tok)):
            handler._send_json({"ok": False, "error": "需要物业门岗或管理口令"}, 401)
            return True
        try:
            upd_pr = vp_mgr.update_patrol_global_presets(
                kind=str(body.get("kind") or "location"),
                action=str(body.get("action") or "add"),
                value=str(body.get("value") or ""),
            )
            handler._send_json(upd_pr)
        except ValueError as ve:
            handler._send_json({"ok": False, "error": str(ve)}, 400)
        return True

    if path in ("/api/admin/owner-roster/parse-preview", "/api/admin/owner-roster/import", "/api/admin/owner-roster/delete", "/api/admin/owner-roster/reset-unit"):
        if not (ctx.verify_admin_token(tok) or ctx.verify_patrol_token(tok)):
            handler._send_json({"ok": False, "error": "需要平台管理或物业管家口令"}, 401)
            return True
        if path == "/api/admin/owner-roster/parse-preview":
            try:
                prev_res = vp_mgr.parse_roster_upload_preview(
                    raw_text=str(body.get("raw_text") or body.get("lines_text") or ""),
                    file_base64=str(body.get("file_base64") or ""),
                    filename=str(body.get("filename") or ""),
                    use_ai=bool(body.get("use_ai", False)),
                )
                handler._send_json(prev_res)
            except ValueError as ve:
                handler._send_json({"ok": False, "error": str(ve)}, 400)
            return True
        if path == "/api/admin/owner-roster/import":
            imp_res = vp_mgr.import_owner_roster(
                lines_text=str(body.get("lines_text") or body.get("text") or ""),
                items=body.get("items") if isinstance(body.get("items"), list) else None,
                replace_all=bool(body.get("replace_all", False)),
            )
            handler._send_json(imp_res)
            return True
        if path == "/api/admin/owner-roster/delete":
            del_ok = vp_mgr.delete_owner_roster_entry(str(body.get("roster_id") or ""))
            handler._send_json({"ok": del_ok, "total": vp_mgr.count_owner_roster()}, 200 if del_ok else 404)
            return True
        try:
            new_ep = vp_mgr.reset_unit_owner_epoch(
                unit_id=str(body.get("unit_id") or ""),
                revoke_tenants=bool(body.get("revoke_tenants", True)),
            )
            handler._send_json({"ok": True, "unit_epoch": new_ep})
        except ValueError as ve:
            handler._send_json({"ok": False, "error": str(ve)}, 400)
        return True

    if path == "/api/field-survey/create-token":
        if not ctx.verify_admin_token(tok):
            handler._send_json({"ok": False, "error": "仅平台管理员可签发现场踩点专链"}, 401)
            return True
        fs_rec = vp_mgr.create_field_survey_token(
            label=str(body.get("label") or "现场门位踩点专链"),
            valid_hours=int(body.get("valid_hours") or 24),
        )
        handler._send_json({"ok": True, "survey": fs_rec})
        return True

    if path == "/api/field-survey/revoke-token":
        if not ctx.verify_admin_token(tok):
            handler._send_json({"ok": False, "error": "仅平台管理员可吊销现场踩点专链"}, 401)
            return True
        ok_fs = vp_mgr.revoke_field_survey_token(str(body.get("survey_id") or ""))
        handler._send_json({"ok": ok_fs}, 200 if ok_fs else 404)
        return True

    if path == "/api/field-survey/calibrate-node":
        stok_b = str((qs.get("survey_token") or qs.get("survey") or [body.get("survey_token") or ""])[0]).strip()
        has_survey_b = vp_mgr.verify_field_survey_token(stok_b, bump_count=True) is not None if stok_b else False
        has_admin_b = ctx.verify_admin_token(tok)
        if not (has_survey_b or has_admin_b):
            handler._send_json({"ok": False, "error": "现场踩点授权无效或已过期"}, 403 if stok_b else 401)
            return True

        n_kind = str(body.get("node_kind") or "").strip().lower()
        n_id = str(body.get("node_id") or "").strip()
        lat_in = body.get("lat")
        lon_in = body.get("lon")
        mx_in = body.get("map_x")
        my_in = body.get("map_y")
        updated_lbl = n_id

        if n_kind == "gate":
            smap_cur = ctx.db.get_site_map(include_backdrop=False)
            gates_cur = list((smap_cur.get("topology") or {}).get("gates") or [])
            matched_g = next((g for g in gates_cur if str(g.get("gate_id") or "") == n_id), None)
            if not matched_g:
                handler._send_json({"ok": False, "error": "未找到指定的大门出入口"}, 404)
                return True
            if mx_in is not None and my_in is not None:
                matched_g["x"] = round(max(0.5, min(99.5, float(mx_in))), 2)
                matched_g["y"] = round(max(0.5, min(99.5, float(my_in))), 2)
            if lat_in is not None and lon_in is not None:
                matched_g["lat"] = round(float(lat_in), 6)
                matched_g["lon"] = round(float(lon_in), 6)
            updated_lbl = str(matched_g.get("name") or n_id)
            ctx.db.apply_sitemap_layout(topology_patch={"gates": gates_cur})
        elif n_kind == "unit":
            units_cur = ctx.db.list_units()
            matched_u = next((u for u in units_cur if u["unit_id"] == n_id), None)
            if not matched_u:
                handler._send_json({"ok": False, "error": "未找到指定的楼栋单元"}, 404)
                return True
            patch_u = dict(matched_u)
            if mx_in is not None and my_in is not None:
                patch_u["door_x"] = round(max(0.5, min(99.5, float(mx_in))), 2)
                patch_u["door_y"] = round(max(0.5, min(99.5, float(my_in))), 2)
                patch_u["door_custom"] = 1
            if lat_in is not None and lon_in is not None:
                patch_u["door_lat"] = round(float(lat_in), 6)
                patch_u["door_lon"] = round(float(lon_in), 6)
            updated_lbl = str(matched_u.get("name") or n_id)
            ctx.db.apply_sitemap_layout(units_payload=[patch_u])
        else:
            handler._send_json({"ok": False, "error": "node_kind 必须为 gate 或 unit"}, 400)
            return True

        # Recompute total anchor count
        smap_after = ctx.db.get_site_map(include_backdrop=False)
        g_cnt = sum(1 for g in ((smap_after.get("topology") or {}).get("gates") or []) if g.get("lat") is not None and g.get("lon") is not None)
        u_cnt = sum(1 for u in ctx.db.list_units() if u.get("door_lat") is not None and u.get("door_lon") is not None)
        handler._send_json({"ok": True, "updated_label": updated_lbl, "anchor_count": g_cnt + u_cnt})
        return True

    if path == "/api/visitor/parse-speech":
        parsed_inv = parse_spoken_visitor_invite(str(body.get("text") or body.get("speech") or ""), ctx.db.list_units())
        handler._send_json(parsed_inv)
        return True

    # 1) Public Visitor Self-Service Plate Binding (secured by 16-char high-entropy `invite_token`)
    if path == "/api/visitor/bind-plate":
        try:
            updated = vp_mgr.bind_visitor_plate_by_token(
                invite_token=str(body.get("invite_token") or ""),
                plate_number=str(body.get("plate_number") or ""),
                visitor_phone=str(body.get("visitor_phone") or ""),
            )
            handler._send_json({"ok": True, "pass": updated})
        except ValueError as ve:
            handler._send_json({"ok": False, "error": str(ve)}, 400)
        return True

    if path == "/api/tenant/update-self":
        try:
            ten_upd = vp_mgr.update_tenant_self(
                tenant_token=str(body.get("tenant_token") or ""),
                plate_number=str(body.get("plate_number") or ""),
                tenant_phone=str(body.get("tenant_phone") or ""),
            )
            handler._send_json({"ok": True, "tenant": ten_upd})
        except ValueError as ve:
            handler._send_json({"ok": False, "error": str(ve)}, 400)
        return True

    if path == "/api/tenant/create":
        uid_t = str(body.get("unit_id") or "").strip()
        htok_t = _extract_host_verify_token(qs, handler.headers, body)
        h_sess_t = vp_mgr.verify_host_token(htok_t, required_unit_id=uid_t) if htok_t else None
        is_mgr_t = ctx.verify_patrol_token(tok) or ctx.verify_admin_token(tok)
        if vp_mgr.count_owner_roster() > 0:
            if not (h_sess_t or is_mgr_t):
                handler._send_json(
                    {
                        "ok": False,
                        "owner_verify_required": True,
                        "unit_id": uid_t,
                        "error": "生成本户租客授权前，请先核验一次本单元业主姓名",
                    },
                    401,
                )
                return True
        elif not (h_sess_t or is_mgr_t or ctx.verify_viewer_token(tok)):
            handler._send_json({"ok": False, "auth_required": True, "error": "请先验证小区访问口令后再生成租客授权"}, 401)
            return True
        units_map_t = {u["unit_id"]: u.get("name") or u["unit_id"] for u in ctx.db.list_units()}
        try:
            created_td = vp_mgr.create_tenant_delegation(
                unit_id=uid_t,
                unit_name=units_map_t.get(uid_t, uid_t),
                tenant_label=str(body.get("tenant_label") or "本户租客"),
                valid_days=int(body.get("valid_days") or 180),
                max_plates=int(body.get("max_plates") if body.get("max_plates") is not None else 1),
                allow_long_pass=bool(body.get("allow_long_pass", False)),
            )
            handler._send_json({"ok": True, "delegation": created_td})
        except ValueError as ve:
            handler._send_json({"ok": False, "error": str(ve)}, 400)
        return True

    if path == "/api/tenant/revoke":
        htok_tr = _extract_host_verify_token(qs, handler.headers, body)
        h_sess_tr = vp_mgr.verify_host_token(htok_tr) if htok_tr else None
        if not (h_sess_tr or ctx.verify_viewer_token(tok) or ctx.verify_patrol_token(tok) or ctx.verify_admin_token(tok)):
            handler._send_json({"ok": False, "error": "无权收回租客授权"}, 403)
            return True
        rev_ok = vp_mgr.revoke_tenant_delegation(str(body.get("delegation_id") or ""))
        handler._send_json({"ok": rev_ok}, 200 if rev_ok else 404)
        return True

    # 2) Host Resident OR Scoped Tenant Creating Visitor / Courier Pass
    if path == "/api/visitor/create":
        locked_v, retry_v = auth_shield.check_locked("18791_voice", ws_id, client_ip)
        if locked_v:
            handler._send_json({"ok": False, "error": f"尝试过多，请 {retry_v} 秒后再试"}, 429)
            return True
        tenant_tok_req = str(body.get("tenant_token") or "").strip()
        delegated_by_id = ""
        host_disp = ""
        host_ver = False
        uid_req = str(body.get("unit_id") or "").strip()
        req_kind = str(body.get("pass_kind") or "short_visit")
        is_pedestrian_courier = bool((VISITOR_PASS_KINDS.get(req_kind) or {}).get("pedestrian_only", False))

        if tenant_tok_req:
            ten_rec = vp_mgr.get_tenant_by_token(tenant_tok_req)
            if not ten_rec:
                handler._send_json({"ok": False, "error": "租客授权已到期或已被房东收回"}, 403)
                return True
            if uid_req and uid_req != ten_rec["unit_id"]:
                handler._send_json({"ok": False, "error": "租客授权仅限使用本户单元，不可跨户发码"}, 403)
                return True
            if req_kind == "family_long" and not ten_rec.get("allow_long_pass"):
                handler._send_json({"ok": False, "error": "当前租客授权仅支持外卖闪送、短时及过夜访客码，不含长期亲情卡"}, 403)
                return True
            uid_req = ten_rec["unit_id"]
            delegated_by_id = ten_rec["delegation_id"]
            host_disp = f"{ten_rec.get('tenant_label') or '本户租客'}（租客授权）"
            host_ver = True
        else:
            htok_c = _extract_host_verify_token(qs, handler.headers, body)
            h_sess_c = vp_mgr.verify_host_token(htok_c, required_unit_id=uid_req) if htok_c else None
            is_mgr_c = ctx.verify_patrol_token(tok) or ctx.verify_admin_token(tok)
            roster_cnt_c = vp_mgr.count_owner_roster()

            if is_mgr_c:
                host_disp = "物业管家核发"
                host_ver = True
            elif h_sess_c:
                host_disp = h_sess_c["owner_masked"]
                host_ver = bool(h_sess_c["verified"])
            elif is_pedestrian_courier:
                if not ctx.verify_viewer_token(tok):
                    handler._send_json({"ok": False, "auth_required": True, "error": "请先输入小区访问口令"}, 401)
                    return True
                raw_hn = str(body.get("host_name") or "").strip()
                host_disp = mask_owner_name(raw_hn) if raw_hn else "本户点餐寻楼"
                host_ver = False
            elif roster_cnt_c > 0:
                handler._send_json(
                    {
                        "ok": False,
                        "owner_verify_required": True,
                        "unit_id": uid_req,
                        "error": "首次签发外来车辆放行码，请先核验一次本单元业主姓名（全家设备不限绑定数量）",
                    },
                    401,
                )
                return True
            else:
                if not ctx.verify_viewer_token(tok):
                    if tok:
                        auth_shield.record_outcome("18791_voice", ws_id, client_ip, False)
                    handler._send_json({"ok": False, "auth_required": True, "error": "请先输入小区访问口令后再生成访客码"}, 401)
                    return True
                if tok:
                    auth_shield.record_outcome("18791_voice", ws_id, client_ip, True)
                raw_hn = str(body.get("host_name") or "").strip()
                host_disp = mask_owner_name(raw_hn) if raw_hn else ""
                host_ver = False

        units_map = {u["unit_id"]: u.get("name") or u["unit_id"] for u in ctx.db.list_units()}
        client_req_id = str(body.get("client_req_id") or "").strip()[:48]
        if client_req_id:
            now_idemp = time.time()
            cached_idemp = vp_mgr._idempotency_cache.get(f"{ws_id}:{client_req_id}")
            if cached_idemp and (now_idemp - cached_idemp[0]) < 45.0:
                handler._send_json({"ok": True, "idempotent_replay": True, "pass": cached_idemp[1]})
                return True
        try:
            created = vp_mgr.create_pass(
                unit_id=uid_req,
                unit_name=units_map.get(uid_req, uid_req),
                pass_kind=req_kind,
                duration_key=str(body.get("duration_key") or ("45m" if req_kind == "courier" else "today")),
                plate_number=str(body.get("plate_number") or ""),
                visitor_phone=str(body.get("visitor_phone") or ""),
                note=str(body.get("note") or ""),
                delegated_by_id=delegated_by_id,
                host_display_name=host_disp,
                host_verified=host_ver,
            )
            if client_req_id:
                if len(vp_mgr._idempotency_cache) > 256:
                    vp_mgr._idempotency_cache.clear()
                vp_mgr._idempotency_cache[f"{ws_id}:{client_req_id}"] = (time.time(), created)
            handler._send_json({"ok": True, "pass": created})
        except ValueError as ve:
            handler._send_json({"ok": False, "error": str(ve)}, 400)
        return True

    # 3) Revoke Pass (by `invite_token` OR `patrol_token`)
    if path == "/api/visitor/revoke":
        inv_t = str(body.get("invite_token") or "").strip()
        is_patrol = ctx.verify_patrol_token(tok)
        if not inv_t and not is_patrol:
            handler._send_json({"ok": False, "error": "无权作废该访客码"}, 403)
            return True
        ok_rev = vp_mgr.revoke_pass(str(body.get("pass_id") or ""), invite_token="" if is_patrol else inv_t)
        handler._send_json({"ok": ok_rev}, 200 if ok_rev else 404)
        return True

    # 4) All `/api/patrol/*` Guard / Property Steward Endpoints (`verify_patrol_token` + `auth_shield`)
    locked_p, retry_p = auth_shield.check_locked("patrol", ws_id, client_ip)
    if locked_p:
        handler._send_json({"ok": False, "error": f"口令尝试过于频繁，请 {retry_p} 秒后再试"}, 429)
        return True
    if not ctx.verify_patrol_token(tok):
        if tok:
            auth_shield.record_outcome("patrol", ws_id, client_ip, False)
        handler._send_json({"ok": False, "auth_required": True, "error": "请输入物业门岗/巡逻口令"}, 401)
        return True
    auth_shield.record_outcome("patrol", ws_id, client_ip, True)

    if path == "/api/patrol/ocr-plate":
        img_bytes = (
            _read_camera_frame_ram(ctx, str(body.get("camera_id") or ""))
            if body.get("camera_id")
            else _decode_b64_img_bytes(str(body.get("image_base64") or ""))
        )
        ocr_res = vp_mgr.recognize_plate_ram(
            img_bytes, telemetry_store=ctx.telemetry, vision_pipeline=getattr(ctx, "vision", None)
        )
        del img_bytes
        if ocr_res.get("plate"):
            ocr_res["gate_preview"] = vp_mgr.verify_or_admit_gate(
                query=ocr_res["plate"],
                confirm_admit=bool(body.get("auto_admit", False)),
                method="plate_ocr",
            )
            ocr_res["move_car_lookup"] = vp_mgr.lookup_plate_for_move_car(ocr_res["plate"])
        handler._send_json(ocr_res, 200 if ocr_res.get("ok") else 400)
        return True

    if path == "/api/patrol/verify-visitor":
        snap_plate = str(body.get("bind_plate") or "").strip()
        ocr_r: Optional[Dict[str, Any]] = None
        img_b64_in = str(body.get("image_base64") or body.get("plate_image_b64") or "")
        has_img_upload = bool(img_b64_in or body.get("camera_id"))
        if not snap_plate and has_img_upload:
            img_b = (
                _read_camera_frame_ram(ctx, str(body.get("camera_id") or ""))
                if body.get("camera_id")
                else _decode_b64_img_bytes(img_b64_in)
            )
            if not img_b and body.get("camera_id"):
                handler._send_json({"ok": False, "error": "所选入口摄像头暂无实时抓拍画面，请改用手机拍照或输码核验"}, 400)
                return True
            ocr_r = vp_mgr.recognize_plate_ram(
                img_b, telemetry_store=ctx.telemetry, vision_pipeline=getattr(ctx, "vision", None)
            )
            del img_b
            snap_plate = str(ocr_r.get("plate") or "")
        q_in = str(body.get("query") or "").strip()
        if has_img_upload and not q_in and not snap_plate:
            err_msg = str((ocr_r or {}).get("error") or (ocr_r or {}).get("message") or "未看清画面中的车牌，请对准车牌正拍或直接拨轮验码")
            handler._send_json({"ok": False, "matched": False, "ocr": ocr_r, "error": err_msg}, 200)
            return True
        res_v = vp_mgr.verify_or_admit_gate(
            query=q_in or snap_plate,
            bind_plate=snap_plate if q_in else "",
            visitor_phone=str(body.get("visitor_phone") or ""),
            confirm_admit=bool(body.get("confirm_admit", body.get("auto_admit", False))),
            method=str(body.get("method") or ("plate_ocr" if img_b64_in else "code")),
        )
        if ocr_r is not None:
            res_v["ocr"] = ocr_r
            res_v["plate_ocr"] = ocr_r
            if snap_plate and not res_v.get("extracted_plate"):
                res_v["extracted_plate"] = snap_plate
        # Attach live yard free-spot summary so guard can verbally tell visitor where to park!
        if res_v.get("matched") and isinstance(res_v.get("pass"), dict):
            rec_u = ctx.recommender.recommend(unit_id=res_v["pass"]["unit_id"], acquire_lock=bool(res_v.get("admitted")))
            res_v["parking_guide"] = {
                "total_effective_free": rec_u.get("total_effective_free", 0),
                "primary": rec_u.get("primary"),
                "voice_text": rec_u.get("voice_text", ""),
            }
        handler._send_json(res_v, 200 if res_v.get("ok", True) else 400)
        return True

    if path == "/api/patrol/lookup-plate":
        handler._send_json(vp_mgr.lookup_plate_for_move_car(str(body.get("query") or body.get("plate") or "")))
        return True

    if path == "/api/patrol/spot-audit":
        target_zone = str(body.get("zone_id") or body.get("group_code") or "").strip()
        free_cnt = max(0, min(200, int(body.get("free_count", 0))))
        spots_all = ctx.db.list_spots()
        matched_spots = [
            s for s in spots_all
            if (s.get("zone_id") == target_zone or s.get("group_code") == target_zone)
            and str(s.get("spot_type") or "") != "no_parking_zone"
        ]
        if not matched_spots:
            handler._send_json({"ok": False, "error": "未找到对应的停车片区或顺停带"}, 404)
            return True
        now_a = time.time()
        rem_free = free_cnt
        for sp in matched_spots:
            cap_s = max(1, int(sp.get("capacity") or 1))
            if sp.get("spot_type") == "elastic_strip":
                fu = min(cap_s, rem_free)
                rem_free = max(0, rem_free - fu)
                ctx.db.update_spot_state(
                    sp["spot_id"],
                    {
                        "status": "FREE" if fu > 0 else "OCCUPIED",
                        "free_units": fu,
                        "occupied_units": max(0, cap_s - fu),
                        "pending_status": None,
                        "pending_since": None,
                        "pending_free_units": None,
                        "last_changed_at": now_a,
                        "last_seen_at": now_a,
                        "last_engine": "patrol_audit",
                        "last_reason": f"巡检管家现场盘点余 {fu}/{cap_s} 位",
                    },
                )
            else:
                is_f = rem_free > 0
                if is_f:
                    rem_free -= 1
                ctx.db.update_spot_state(
                    sp["spot_id"],
                    {
                        "status": "FREE" if is_f else "OCCUPIED",
                        "free_units": 1 if is_f else 0,
                        "occupied_units": 0 if is_f else 1,
                        "pending_status": None,
                        "pending_since": None,
                        "pending_free_units": None,
                        "last_changed_at": now_a,
                        "last_seen_at": now_a,
                        "last_engine": "patrol_audit",
                        "last_reason": "巡检管家现场盘点确认",
                    },
                )
        ctx.telemetry.record_business_event(
            event_name="patrol_spot_count_audited",
            actor_role="patrol_guard",
            entity_id=target_zone,
        )
        handler._send_json({"ok": True, "zone_id": target_zone, "reported_free": free_cnt, "updated_spots": len(matched_spots)})
        return True

    if path == "/api/patrol/report-violation":
        v_type = str(body.get("violation_type") or "no_parking_violation").strip()
        zone_id = str(body.get("zone_id") or "").strip()
        loc_note = str(body.get("location_note") or "").strip()[:60]
        plate_in = normalize_cn_plate(str(body.get("plate_number") or ""))
        ocr_used = False
        if not plate_in and body.get("image_base64"):
            img_v = _decode_b64_img_bytes(str(body.get("image_base64") or ""))
            ocr_v = vp_mgr.recognize_plate_ram(
                img_v, telemetry_store=ctx.telemetry, vision_pipeline=getattr(ctx, "vision", None)
            )
            del img_v
            plate_in = str(ocr_v.get("plate") or "")
            ocr_used = True
            if ocr_v.get("violation_hint") == "multi_stall" and "violation_type" not in body:
                v_type = "multi_stall_straddle"

        type_cn = "一车跨占多车位" if v_type == "multi_stall_straddle" else "非停车区/消防通道违停"
        plate_tag = f"（车牌 {plate_in}）" if plate_in else ""
        loc_part = loc_note or zone_id or "院内巡检点"
        summary_v = f"🚨 巡逻上报{type_cn}：{loc_part}{plate_tag}，请物业及时联系劝导挪车"
        ticket_row = ctx.telemetry.create_manual_inspection_ticket(
            ticket_type="multi_stall_straddle" if v_type == "multi_stall_straddle" else "no_parking_violation",
            zone_id=zone_id,
            summary=summary_v,
            target_id=plate_in or zone_id,
        )
        visitor_lookup = vp_mgr.lookup_plate_for_move_car(plate_in) if plate_in else {"found": False, "matches": []}
        handler._send_json(
            {
                "ok": True,
                "ticket": ticket_row,
                "plate_number": plate_in,
                "ocr_used": ocr_used,
                "visitor_contact": visitor_lookup["matches"][0] if visitor_lookup.get("matches") else None,
            }
        )
        return True

    return False

