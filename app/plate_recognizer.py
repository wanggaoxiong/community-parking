"""2-Tier OpenCV (>=90% Fast Path) + VLM Crop Plate Recognizer & Phonetic Speech Intent Hub.

1. `recognize_plate_hybrid_ram`:
   - Decodes camera/album photos up to `1440px` strictly in RAM (`0` disk writes).
   - Tier 1 (`OpenCV`): Locates blue/yellow (7-char oil car) & green-gradient (8-char NEV) plates via
     HSV color masks + Sobel-X vertical stroke morphology, deskews via 4-point `warpPerspective`,
     applies 7-vs-8 Poka-Yoke (`I`/`O` forbidden in slots 2..N; slot 2 strictly `A-HJ-NP-Z`), and matches
     segmented characters using multi-prototype templates + topological hole invariants + workspace priors.
   - If `confidence >= 0.90`, returns immediately (`engine="opencv_fast"`, `<25ms`, `¥0`).
   - Tier 2 (`VLM Escalation` when `< 0.90`): Sends a stitched high-clarity `2x` rectified plate crop +
     vehicle context through `VisionPipeline._post_vlm_completions` (compatible with Azure AI Foundry
     `/openai/responses`, `gpt-5` `max_completion_tokens`, and OpenAI `/chat/completions`).
2. `decode_spoken_plate_phonetics` & `classify_voice_intent_hub`:
   - Syllable-level Chinese phonetic decoder for spoken license plates (`今天下午呃额13Q7X9汇过来` ->
     `鄂A13Q7X9` 8-char NEV / `鄂A3Q7X9` 7-char oil + Top province/letter candidates).
   - Hybrid AI + deterministic intent router (`arrange_visitor`, `arrange_courier`, `today_brief`, `parking_qa`)
     eliminating off-topic parking broadcasts when residents mention incoming guests.
"""

from __future__ import annotations

import base64
import json
import math
import os
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

CN_PROVINCES = "京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼"
VALID_PLATE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # GA36-2018: 'I' and 'O' are strictly forbidden
VALID_PLATE_ALNUM = "0123456789" + VALID_PLATE_LETTERS

_RE_STRICT_OIL_7 = re.compile(rf"^[{CN_PROVINCES}][{VALID_PLATE_LETTERS}][{VALID_PLATE_ALNUM}]{{5}}$")
_RE_STRICT_NEV_8 = re.compile(rf"^[{CN_PROVINCES}][{VALID_PLATE_LETTERS}][{VALID_PLATE_ALNUM}]{{6}}$")

# Inner topological hole counts for GA36-2018 uppercase alphanumeric glyphs
_GLYPH_HOLES: Dict[str, int] = {
    "8": 2,
    "B": 2,
    "0": 1,
    "4": 1,
    "6": 1,
    "9": 1,
    "A": 1,
    "D": 1,
    "P": 1,
    "Q": 1,
    "R": 1,
}

# Comprehensive 31-Province Mandarin/Dialect Spoken Homophone Lattice
PROVINCE_PHONETIC_CLUSTERS: List[Tuple[str, Tuple[str, ...]]] = [
    ("鄂", ("鄂", "呃", "额", "饿", "恶", "俄", "鹅", "哦", "二")),
    ("粤", ("粤", "月", "越", "乐", "岳", "悦", "阅", "曰")),
    ("沪", ("沪", "护", "户", "胡", "湖", "互", "壶", "虎")),
    ("京", ("京", "金", "精", "惊", "晶", "今", "津")),
    ("浙", ("浙", "这", "哲", "折", "者", "着")),
    ("苏", ("苏", "书", "叔", "殊", "酥", "舒", "输")),
    ("川", ("川", "穿", "船", "传", "串")),
    ("豫", ("豫", "玉", "雨", "鱼", "育", "遇", "裕", "誉")),
    ("鲁", ("鲁", "路", "鹿", "陆", "露", "录", "芦")),
    ("湘", ("湘", "香", "乡", "箱", "相", "襄")),
    ("皖", ("皖", "晚", "碗", "宛", "万", "湾")),
    ("闽", ("闽", "敏", "民", "皿", "悯")),
    ("赣", ("赣", "干", "淦", "敢", "感")),
    ("渝", ("渝", "于", "余", "榆", "娱")),
    ("陕", ("陕", "闪", "山", "扇")),
    ("冀", ("冀", "记", "季", "计", "纪", "寄", "技")),
    ("津", ("津", "斤", "筋", "巾")),
    ("辽", ("辽", "聊", "疗", "僚")),
    ("吉", ("吉", "急", "及", "级", "集")),
    ("黑", ("黑", "嘿")),
    ("贵", ("贵", "柜", "桂", "跪")),
    ("桂", ("桂", "柜", "贵")),
    ("晋", ("晋", "近", "进", "劲", "尽")),
    ("蒙", ("蒙", "盟", "萌", "猛")),
    ("甘", ("甘", "肝", "竿", "柑")),
    ("青", ("青", "清", "轻", "倾")),
    ("琼", ("琼", "穷", "穹")),
    ("云", ("云", "匀", "芸")),
    ("藏", ("藏", "葬")),
    ("宁", ("宁", "凝", "柠")),
    ("新", ("新", "心", "辛", "欣")),
]

# Spoken Mandarin phonetic approximations for license plate letters (A-Z excluding I, O)
LETTER_PHONETIC_TOKENS: List[Tuple[Tuple[str, ...], str]] = [
    (("艾弗", "爱抚"), "F"),
    (("艾尺", "爱吃"), "H"),
    (("艾勒", "爱乐"), "L"),
    (("艾姆", "爱母"), "M"),
    (("艾丝", "爱思"), "S"),
    (("埃克斯", "爱克斯"), "X"),
    (("达不溜", "双优"), "W"),
    (("额", "诶", "欸", "艾", "哎", "唉"), "A"),
    (("币", "比", "必", "壁", "毕", "闭"), "B"),
    (("西", "塞", "溪", "熙", "吸"), "C"),
    (("弟", "的", "地", "帝", "蒂", "笛"), "D"),
    (("伊", "衣", "医", "依", "揖"), "E"),
    (("吉", "鸡", "机", "基", "姬"), "G"),
    (("杰", "姐", "节", "捷"), "J"),
    (("凯", "开", "慨"), "K"),
    (("恩", "嗯"), "N"),
    (("屁", "批", "披"), "P"),
    (("扣", "球", "丘", "秋", "求"), "Q"),
    (("啊", "阿尔", "耳"), "R"),
    (("替", "梯", "踢", "提"), "T"),
    (("优", "悠", "幽", "尤"), "U"),
    (("维", "微", "威", "薇"), "V"),
    (("叉", "差", "插"), "X"),
    (("歪", "外"), "Y"),
    (("贼", "泽", "则"), "Z"),
]

SPOKEN_DIGIT_MAP = str.maketrans(
    {
        "零": "0",
        "洞": "0",
        "圈": "0",
        "一": "1",
        "幺": "1",
        "妖": "1",
        "壹": "1",
        "二": "2",
        "两": "2",
        "贰": "2",
        "三": "3",
        "叁": "3",
        "四": "4",
        "肆": "4",
        "五": "5",
        "伍": "5",
        "六": "6",
        "陆": "6",
        "七": "7",
        "拐": "7",
        "柒": "7",
        "八": "8",
        "捌": "8",
        "九": "9",
        "勾": "9",
        "玖": "9",
    }
)


def validate_plate_poka_yoke(raw_plate: str) -> Dict[str, Any]:
    """
    GA36-2018 Chinese License Plate Poka-Yoke Validator:
    - Oil vehicles (`oil_7`): exactly 7 chars `[Province][A-HJ-NP-Z][5 alnum without I/O]`
    - NEV vehicles (`nev_8`): exactly 8 chars `[Province][A-HJ-NP-Z][6 alnum without I/O]`
    Auto-sanitizes common human typos (`I -> 1`, `O -> 0` in slots 3..N; `0 -> D`, `1 -> A` in slot 2).
    """
    clean = re.sub(r"[\s·•\-_.,，。！？]+", "", str(raw_plate or "").strip()).upper()
    if not clean:
        return {"valid": False, "plate": "", "energy_type": "oil_7", "length": 0, "hint": "请输入7位蓝牌或8位绿牌"}

    chars = list(clean)
    fixes: List[str] = []
    if chars and chars[0] in CN_PROVINCES:
        if len(chars) >= 2:
            if chars[1] == "0":
                chars[1] = "D"
                fixes.append("第2位发牌字母自动纠偏 0→D")
            elif chars[1] == "1":
                chars[1] = "A"
                fixes.append("第2位发牌字母自动纠偏 1→A")
            elif chars[1] == "I":
                chars[1] = "J"
                fixes.append("国标车牌不含字母 I")
            elif chars[1] == "O":
                chars[1] = "D"
                fixes.append("国标车牌不含字母 O")
        for idx in range(2, len(chars)):
            if chars[idx] == "I":
                chars[idx] = "1"
                fixes.append("车牌序号不含字母 I，已自动转为 1")
            elif chars[idx] == "O":
                chars[idx] = "0"
                fixes.append("车牌序号不含字母 O，已自动转为 0")

    norm = "".join(chars)
    if _RE_STRICT_OIL_7.match(norm):
        return {
            "valid": True,
            "plate": norm,
            "energy_type": "oil_7",
            "length": 7,
            "label": "7位燃油蓝/黄牌",
            "fixes": fixes,
            "hint": "；".join(fixes) if fixes else "7位燃油车牌格式正确",
        }
    if _RE_STRICT_NEV_8.match(norm):
        return {
            "valid": True,
            "plate": norm,
            "energy_type": "nev_8",
            "length": 8,
            "label": "8位新能源绿牌",
            "fixes": fixes,
            "hint": "；".join(fixes) if fixes else "8位新能源车牌格式正确",
        }
    return {
        "valid": False,
        "plate": norm[:8],
        "energy_type": "nev_8" if len(norm) >= 8 else "oil_7",
        "length": len(norm),
        "fixes": fixes,
        "hint": "国内油车需满7位、新能源需满8位（首字省份简称 + 发牌字母，不含I/O）",
    }


def decode_spoken_plate_phonetics(
    raw_speech: str,
    default_prov: str = "鄂",
    known_plates: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """
    Syllable-lattice phonetic plate decoder for noisy Mandarin/dialect ASR transcripts:
    - Recovers `鄂A3Q7X9` from `'今天亲戚过来，他的车牌号是2A3Q7X9。'` (ASR heard `'鄂'` `è` as `'2'` `èr` before `A3Q7X9`!).
    - Recovers `鄂A13Q7X9` & `鄂A3Q7X9` from `'今天下午呃额13Q7X9汇过来。'`.
    - Detects omitted province (`'车牌是A3Q7X9'`) -> `province_missing=True`, `partial_slots=['', 'A', '3', 'Q', '7', 'X', '9']`
      so the UI highlights Slot 1 (`省?`) and prompts the user to pick the province instead of silently inventing one!
    """
    s0 = str(raw_speech or "").strip()
    if not s0:
        return {
            "found": False,
            "best_plate": "",
            "energy_type": "oil_7",
            "uncertain": False,
            "province_missing": False,
            "partial_slots": [],
            "phonetic_hint": "",
            "prov_candidates": [],
            "letter_candidates": [],
            "alt_plates": [],
        }

    # Strip trailing time/visitor verbs before scanning plate tokens so '3栋' or '4小时' isn't glued into the plate
    s_work = re.sub(r"(\d+)\s*(?:号楼|栋|幢|座|单元|室|小时|分钟|天)", " ", s0)
    s_work = re.sub(r"[\s·•\-_.,，。！？、!?:：;；\"'“”‘’]+", "", s_work)

    # Check if an exact valid 7/8-char plate already exists
    m_exact = re.search(rf"([{CN_PROVINCES}][A-Za-z][A-Za-z0-9]{{5,6}})", s_work)
    if m_exact:
        chk = validate_plate_poka_yoke(m_exact.group(1))
        if chk["valid"]:
            p = chk["plate"]
            return {
                "found": True,
                "best_plate": p,
                "energy_type": chk["energy_type"],
                "uncertain": False,
                "province_missing": False,
                "partial_slots": list(p),
                "phonetic_hint": "",
                "prov_candidates": list(dict.fromkeys([p[0], default_prov, "粤", "沪", "浙", "京", "苏", "川"])),
                "letter_candidates": list(dict.fromkeys([p[1], "A", "B", "C", "D"])),
                "alt_plates": [],
            }

    detected_prov = ""
    detected_letter = ""
    tail_raw = ""
    phonetic_hint = ""
    matched_homophone_char = ""

    prov_lookup: Dict[str, str] = {}
    for real_p, homos in PROVINCE_PHONETIC_CLUSTERS:
        for h in homos:
            prov_lookup.setdefault(h, real_p)

    # Digit-to-province ASR homophone table ONLY when followed immediately by `[CityLetter][5~6 alnum]` (e.g. `2A3Q7X9` -> `鄂A3Q7X9`!)
    digit_prov_homophones: Dict[str, str] = {
        "2": "鄂",  # èr ≈ è (most common ASR error for 鄂!)
        "4": "川",  # sì -> 四川
        "6": "鲁",  # liù ≈ lǔ
        "7": "青",  # qī ≈ qīng
        "9": "津",  # jiǔ ≈ jīn
    }

    # Multi-char letter tokens first (`艾弗`->`F`, etc.), then 1-char letter homophones ONLY right after a province char/homophone
    s_letters = s_work
    for multi_toks, ltr in LETTER_PHONETIC_TOKENS:
        for tok in multi_toks:
            if len(tok) >= 2 and tok in s_letters:
                s_letters = s_letters.replace(tok, ltr)

    s_digits = s_letters.translate(SPOKEN_DIGIT_MAP)
    letter_1char: Dict[str, str] = {}
    for single_toks, ltr in LETTER_PHONETIC_TOKENS:
        for tok in single_toks:
            if len(tok) == 1:
                letter_1char.setdefault(tok, ltr)

    # Step 1A: Check `[ASR-digit-homophone][ValidLetter][5~6 alnum]` (e.g. `2A3Q7X9` or `2AD3Q7X9`)!
    m_dig_prov = re.search(r"(?<![A-Za-z0-9])([24679])([A-HJ-NP-Za-hj-np-z])([A-Za-z0-9]{5,6})(?![A-Za-z0-9])", s_digits)
    if m_dig_prov:
        d_ch, l_ch, t_part = m_dig_prov.group(1), m_dig_prov.group(2).upper(), m_dig_prov.group(3).upper()
        if any(c.isdigit() for c in t_part):
            detected_prov = digit_prov_homophones.get(d_ch, default_prov)
            detected_letter = l_ch
            tail_raw = t_part.replace("I", "1").replace("O", "0")
            matched_homophone_char = d_ch
            phonetic_hint = f"语音首字「{d_ch}」已匹配省简称「{detected_prov}」，如有误请点第 1 格修改"

    # Step 1B: Scan `[Chinese province / homophone] + [letter / homophone] + [alnum]{4,6}` (e.g. `呃额13Q7X9`)
    if not tail_raw:
        best_span_score = -1
        for i, ch in enumerate(s_digits):
            p_cand = prov_lookup.get(ch, "")
            if not p_cand or i + 1 >= len(s_digits):
                continue
            nxt = s_digits[i + 1]
            l_cand = ""
            rest_start = i + 1
            if nxt.upper() in VALID_PLATE_LETTERS:
                l_cand = nxt.upper()
                rest_start = i + 2
            elif nxt in letter_1char:
                l_cand = letter_1char[nxt]
                rest_start = i + 2
            elif nxt in ("1", "2") and i + 7 <= len(s_digits):
                l_cand = "A"
                rest_start = i + 2

            m_tail = re.match(r"([A-Za-z0-9]{4,7})", s_digits[rest_start:])
            if m_tail:
                t_str = m_tail.group(1).upper().replace("I", "1").replace("O", "0")
                score = len(t_str) + (3 if l_cand else 0) + (2 if ch in CN_PROVINCES else 1)
                if score > best_span_score and len(t_str) >= 4:
                    best_span_score = score
                    detected_prov = p_cand
                    detected_letter = l_cand or "A"
                    tail_raw = t_str[:6]
                    matched_homophone_char = ch
                    if ch not in CN_PROVINCES:
                        phonetic_hint = f"已根据同音匹配「{detected_prov}{detected_letter}」，请核对车牌"

    # Step 2: User spoke `[Letter][5~6 alnum]` (`A3Q7X9` / `AD3Q7X9`) or `[5~6 alnum]` (`3Q7X9`) WITHOUT saying a province!
    if not tail_raw:
        m_no_prov_ltr = re.search(r"(?<![A-Za-z0-9])([A-HJ-NP-Za-hj-np-z])([A-Za-z0-9]{5,6})(?![A-Za-z0-9])", s_digits)
        if m_no_prov_ltr and any(c.isdigit() for c in m_no_prov_ltr.group(2)):
            ltr_only = m_no_prov_ltr.group(1).upper()
            t_clean = m_no_prov_ltr.group(2).upper().replace("I", "1").replace("O", "0")
            p_slots = ["", ltr_only, *list(t_clean[:6])]
            # Check if workspace known_plates uniquely resolves the missing province!
            if known_plates:
                kp_hits = [
                    str(kp).strip().upper()
                    for kp in known_plates
                    if len(str(kp).strip()) == (1 + 1 + len(t_clean)) and str(kp).strip().upper()[1:] == f"{ltr_only}{t_clean}"
                ]
                if len(kp_hits) == 1:
                    hit_p = kp_hits[0]
                    return {
                        "found": True,
                        "best_plate": hit_p,
                        "energy_type": "nev_8" if len(hit_p) == 8 else "oil_7",
                        "uncertain": True,
                        "province_missing": False,
                        "partial_slots": list(hit_p),
                        "phonetic_hint": f"已按本院常客记录自动补全省简称「{hit_p[0]}」，请确认",
                        "prov_candidates": list(dict.fromkeys([hit_p[0], default_prov, "粤", "沪", "京", "浙", "苏", "川"])),
                        "letter_candidates": list(dict.fromkeys([ltr_only, "A", "B", "C", "D"])),
                        "alt_plates": [],
                    }
            return {
                "found": True,
                "best_plate": "",
                "energy_type": "nev_8" if len(t_clean) == 6 else "oil_7",
                "uncertain": True,
                "province_missing": True,
                "partial_slots": p_slots,
                "phonetic_hint": "未识别到首字省份简称，请点选第 1 格补全",
                "prov_candidates": list(dict.fromkeys([default_prov, "鄂", "粤", "沪", "京", "浙", "苏", "川", "豫"])),
                "letter_candidates": list(dict.fromkeys([ltr_only, "A", "B", "C", "D", "E"])),
                "alt_plates": [],
            }

        m_bare = re.search(r"(?<![A-Za-z0-9])([A-Za-z0-9]{5,6})(?![A-Za-z0-9])", s_digits)
        if m_bare and any(c.isdigit() for c in m_bare.group(1)):
            t_only = m_bare.group(1).upper().replace("I", "1").replace("O", "0")
            return {
                "found": True,
                "best_plate": "",
                "energy_type": "nev_8" if len(t_only) == 6 else "oil_7",
                "uncertain": True,
                "province_missing": True,
                "partial_slots": ["", "", *list(t_only[:6])],
                "phonetic_hint": "未听清省份简称与发牌字母，请点选前 2 格补全",
                "prov_candidates": list(dict.fromkeys([default_prov, "鄂", "粤", "沪", "京", "浙", "苏", "川", "豫"])),
                "letter_candidates": ["A", "B", "C", "D", "E", "F"],
                "alt_plates": [],
            }

    if not tail_raw:
        return {
            "found": False,
            "best_plate": "",
            "energy_type": "oil_7",
            "uncertain": False,
            "province_missing": False,
            "partial_slots": [],
            "phonetic_hint": "",
            "prov_candidates": [default_prov, "粤", "沪", "京", "浙", "苏", "川"],
            "letter_candidates": ["A", "B", "C", "D", "E"],
            "alt_plates": [],
        }

    # Build 7-char oil vs 8-char NEV candidates cleanly without duplicating slot-1/slot-2!
    alt_plates: List[str] = []
    if len(tail_raw) >= 6:
        primary_plate = f"{detected_prov}{detected_letter}{tail_raw[:6]}"
        energy = "nev_8"
        # Only offer `tail_raw[1:6]` 7-char oil alternative when slot-3 digit `1`/`2` could be ASR bleed of `A` (`呃额13Q7X9` -> `鄂A3Q7X9`)
        if matched_homophone_char not in digit_prov_homophones:
            alt_7 = f"{detected_prov}{detected_letter}{tail_raw[1:6]}"
            if len(alt_7) == 7 and validate_plate_poka_yoke(alt_7)["valid"]:
                alt_plates.append(alt_7)
    else:
        primary_plate = f"{detected_prov}{detected_letter}{tail_raw}"
        energy = "oil_7"

    if known_plates:
        for kp in known_plates:
            kp_u = str(kp or "").strip().upper()
            if len(kp_u) in (7, 8) and kp_u[-4:] == primary_plate[-4:]:
                if kp_u != primary_plate:
                    alt_plates.insert(0, primary_plate)
                    primary_plate = kp_u
                    energy = "nev_8" if len(kp_u) == 8 else "oil_7"
                break

    prov_cands = list(dict.fromkeys([detected_prov, default_prov, "鄂", "粤", "沪", "京", "浙", "苏", "川", "豫", "鲁"]))[:9]
    ltr_cands = list(dict.fromkeys([detected_letter, "A", "B", "C", "D", "E", "F"]))[:6]

    return {
        "found": True,
        "best_plate": primary_plate,
        "energy_type": energy,
        "uncertain": True,
        "province_missing": False,
        "partial_slots": list(primary_plate),
        "phonetic_hint": phonetic_hint,
        "prov_candidates": prov_cands,
        "letter_candidates": ltr_cands,
        "alt_plates": [ap for ap in alt_plates if ap != primary_plate][:3],
    }


# ==============================================================================
# Tier-1 OpenCV Geometric Glyph Bank & Plate Locator / Character Segmenter
# ==============================================================================
_TEMPLATE_LOCK = threading.Lock()
_ALNUM_TEMPLATES: Dict[str, List[np.ndarray]] = {}
_PROV_TEMPLATES: Dict[str, List[np.ndarray]] = {}


def _render_tight_glyph(
    text: str,
    pil_font: Optional[Any] = None,
    cv_font: Optional[int] = None,
    thickness: int = 2,
    out_size: Tuple[int, int] = (24, 44),
    dilate_px: int = 0,
    keep_grayscale: bool = False,
) -> Optional[np.ndarray]:
    if pil_font is not None:
        canvas = Image.new("L", (96, 96), 0)
        draw = ImageDraw.Draw(canvas)
        draw.text((12, 8), text, fill=255, font=pil_font)
        arr = np.array(canvas, dtype=np.uint8)
    else:
        arr = np.zeros((96, 96), dtype=np.uint8)
        cv2.putText(arr, text, (14, 72), cv_font or cv2.FONT_HERSHEY_SIMPLEX, 2.0, 255, thickness, cv2.LINE_AA)
    if dilate_px > 0:
        arr = cv2.dilate(arr, np.ones((dilate_px + 1, dilate_px + 1), dtype=np.uint8), iterations=1)
    ys, xs = np.where(arr > (60 if keep_grayscale else 90))
    if len(xs) < 8:
        return None
    crop = arr[max(0, int(ys.min()) - 1) : int(ys.max()) + 2, max(0, int(xs.min()) - 1) : int(xs.max()) + 2]
    norm = cv2.resize(crop, out_size, interpolation=cv2.INTER_AREA)
    if keep_grayscale:
        return norm
    _, bw = cv2.threshold(norm, 105, 255, cv2.THRESH_BINARY)
    return bw


def _ensure_glyph_templates() -> None:
    if _ALNUM_TEMPLATES:
        return
    with _TEMPLATE_LOCK:
        if _ALNUM_TEMPLATES:
            return
        font_paths = [
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        ]
        loaded_pil_fonts: List[Any] = []
        for fp in font_paths:
            if os.path.exists(fp) and len(loaded_pil_fonts) < 3:
                try:
                    loaded_pil_fonts.append(ImageFont.truetype(fp, 54))
                except Exception:
                    pass

        for ch in VALID_PLATE_ALNUM:
            variants: List[np.ndarray] = []
            for cv_f, th in ((cv2.FONT_HERSHEY_SIMPLEX, 5), (cv2.FONT_HERSHEY_DUPLEX, 4), (cv2.FONT_HERSHEY_SIMPLEX, 4)):
                g = _render_tight_glyph(ch, cv_font=cv_f, thickness=th)
                if g is not None:
                    variants.append(g)
            for pf in loaded_pil_fonts:
                for dp in (0, 2):
                    g_p = _render_tight_glyph(ch, pil_font=pf, out_size=(24, 44), dilate_px=dp)
                    if g_p is not None:
                        variants.append(g_p)
            _ALNUM_TEMPLATES[ch] = variants

        if loaded_pil_fonts:
            for pch in CN_PROVINCES:
                p_vars: List[np.ndarray] = []
                for pf in loaded_pil_fonts:
                    for dp in (0, 1):
                        g_prov = _render_tight_glyph(
                            pch, pil_font=pf, out_size=(32, 48), dilate_px=dp, keep_grayscale=True
                        )
                        if g_prov is not None:
                            p_vars.append(g_prov)
                if p_vars:
                    _PROV_TEMPLATES[pch] = p_vars


def _count_inner_holes(bw_glyph: np.ndarray) -> int:
    padded = cv2.copyMakeBorder(bw_glyph, 3, 3, 3, 3, cv2.BORDER_CONSTANT, value=0)
    bg = (padded == 0).astype(np.uint8)
    num_bg, lbl_bg, stats_bg, _ = cv2.connectedComponentsWithStats(bg, connectivity=4)
    if num_bg <= 2:
        return 0
    # Label of the outer border background (`(0, 0)` is guaranteed background due to 3px zero border)
    outer_lbl = int(lbl_bg[0, 0])
    holes = 0
    for lid in range(1, num_bg):
        if lid == outer_lbl:
            continue
        if int(stats_bg[lid, cv2.CC_STAT_AREA]) >= 6:
            holes += 1
    return min(2, holes)


def _match_single_glyph(
    bw_char: np.ndarray,
    templates_map: Dict[str, List[np.ndarray]],
    enforce_holes: bool = True,
) -> Tuple[str, float, List[str]]:
    if not templates_map:
        return "", 0.0, []
    obs_holes = _count_inner_holes(bw_char) if enforce_holes else -1
    obs_f = bw_char.astype(np.float32) / 255.0
    h_w_ratio = bw_char.shape[0] / max(1.0, float(bw_char.shape[1]))

    # CJK 31-Province Slot (`enforce_holes == False`):
    # Use ±2px shift-invariant zero-mean Pearson correlation (`cv2.matchTemplate(..., TM_CCOEFF_NORMED)`)
    # on anti-aliased (5,5) Gaussian-smoothed 32x48 grayscale glyphs (preserves thin internal CJK strokes!).
    if not enforce_holes:
        obs_blur = cv2.GaussianBlur(bw_char, (5, 5), 1.1).astype(np.float32)
        bg_val = float(np.percentile(obs_blur, 10))
        obs_pad = cv2.copyMakeBorder(obs_blur, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=bg_val)
        prov_scored: List[Tuple[float, str]] = []
        for ch, t_list in templates_map.items():
            best_ncc = -1.0
            for tpl in t_list:
                tp_blur = cv2.GaussianBlur(tpl, (5, 5), 1.1).astype(np.float32)
                ncc = float(cv2.matchTemplate(obs_pad, tp_blur, cv2.TM_CCOEFF_NORMED).max())
                if ncc > best_ncc:
                    best_ncc = ncc
            prov_scored.append((best_ncc, ch))
        prov_scored.sort(key=lambda x: x[0], reverse=True)
        top_ncc, top_p = prov_scored[0]
        sec_ncc = prov_scored[1][0] if len(prov_scored) > 1 else 0.0
        p_margin = max(0.0, top_ncc - sec_ncc)
        p_conf = min(0.99, max(0.0, top_ncc * 1.06 + p_margin * 0.90))
        if top_ncc < 0.55 or p_margin < 0.03:
            p_conf = min(p_conf, 0.74)
        return top_p, p_conf, [c for _, c in prov_scored[:3]]

    # Narrow glyph fast-path (`1` has uniquely slim bounding width before resize!)
    obs_pad1 = cv2.copyMakeBorder(obs_f, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0.0)
    scored: List[Tuple[float, str]] = []
    for ch, t_list in templates_map.items():
        if ch == "1" and h_w_ratio >= 3.4:
            scored.append((0.96, "1"))
            continue
        best_iou = 0.0
        for tpl in t_list:
            tp_f = tpl.astype(np.float32) / 255.0
            inter = float(np.sum(np.minimum(obs_f, tp_f)))
            union = float(np.sum(np.maximum(obs_f, tp_f))) + 1e-5
            iou = inter / union
            ncc1 = max(0.0, float(cv2.matchTemplate(obs_pad1, tp_f, cv2.TM_CCOEFF_NORMED).max()))
            comb = max(iou, 0.45 * iou + 0.55 * ncc1)
            if comb > best_iou:
                best_iou = comb
        if enforce_holes and ch != "1":
            exp_holes = _GLYPH_HOLES.get(ch, 0)
            if exp_holes != obs_holes:
                if exp_holes == 2 and obs_holes == 1:
                    best_iou -= 0.03
                else:
                    best_iou -= 0.14
        scored.append((best_iou, ch))

    # Structural feature disambiguation for classic license-plate lookalikes (`C`/`G`, `E`/`F`, `P`/`R`)
    gh, gw = obs_f.shape[:2]
    if enforce_holes and gh == 44 and gw == 24:
        mid_right_fill = float(np.mean(obs_f[19:28, 12:23]))   # `G` inward bar vs open `C`
        bot_left_bar = float(np.mean(obs_f[36:44, 4:21]))      # `E` bottom bar vs open `F`
        bot_right_leg = float(np.mean(obs_f[27:43, 13:23]))    # `R` diagonal leg vs open `P`
    else:
        mid_right_fill = bot_left_bar = bot_right_leg = 0.0
    adjusted: List[Tuple[float, str]] = []
    for sc, ch in scored:
        bonus = 0.0
        if enforce_holes and gh == 44 and gw == 24:
            if ch == "C":
                bonus = 0.06 if mid_right_fill < 0.22 else -0.08
            elif ch == "G":
                bonus = 0.06 if mid_right_fill >= 0.28 else -0.08
            elif ch == "E":
                bonus = 0.05 if bot_left_bar >= 0.35 else -0.07
            elif ch == "F":
                bonus = 0.05 if bot_left_bar < 0.25 else -0.07
            elif ch == "R":
                bonus = 0.05 if bot_right_leg >= 0.25 else -0.06
            elif ch == "P":
                bonus = 0.05 if bot_right_leg < 0.18 else -0.06
        adjusted.append((sc + bonus, ch))

    adjusted.sort(key=lambda x: x[0], reverse=True)
    if not adjusted:
        return "", 0.0, []
    top_score, top_ch = adjusted[0]
    second_score = adjusted[1][0] if len(adjusted) > 1 else 0.0
    margin = max(0.0, top_score - second_score)
    # Calibrate IoU + top-2 margin into [0.0, 0.99] probability score
    conf = min(0.99, max(0.0, top_score * 1.18 + margin * 0.90))
    top3 = [c for _, c in adjusted[:3]]
    return top_ch, conf, top3


def _order_quad_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def _locate_plate_candidates_opencv(bgr: np.ndarray) -> List[Tuple[np.ndarray, str]]:
    """Locate & perspective-rectify (`320x96`) candidate license plate regions (`blue_7`, `green_8`, `yellow_7`)."""
    h_img, w_img = bgr.shape[:2]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

    # HSV masks for standard Chinese plates: Blue (oil 7), Green/White-Green (NEV 8), Yellow (commercial/large 7)
    mask_blue = cv2.inRange(hsv, np.array([98, 70, 50]), np.array([134, 255, 255]))
    mask_green = cv2.inRange(hsv, np.array([34, 42, 60]), np.array([92, 255, 255]))
    mask_yellow = cv2.inRange(hsv, np.array([14, 80, 70]), np.array([33, 255, 255]))

    candidates: List[Tuple[float, np.ndarray, str]] = []
    kern_close = cv2.getStructuringElement(cv2.MORPH_RECT, (max(11, w_img // 45), max(3, h_img // 130)))

    for p_color, raw_mask in (("blue_7", mask_blue), ("green_8", mask_green), ("yellow_7", mask_yellow)):
        closed = cv2.morphologyEx(raw_mask, cv2.MORPH_CLOSE, kern_close)
        closed = cv2.morphologyEx(closed, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 3)))
        cnts, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in cnts:
            area = cv2.contourArea(cnt)
            if area < max(480.0, h_img * w_img * 0.0008) or area > h_img * w_img * 0.65:
                continue
            rect = cv2.minAreaRect(cnt)
            (cx, cy), (rw, rh), ang = rect
            if rw < rh:
                rw, rh = rh, rw
                ang += 90.0
            # minAreaRect can describe a horizontal plate as (short, long, 90°).
            # The long axis is unoriented: 180° is the same direction as 0°.
            ang = (ang + 90.0) % 180.0 - 90.0
            if rh < 14 or abs(ang) > 38.0:
                continue
            aspect = rw / max(1.0, rh)
            if not (2.1 <= aspect <= 5.8):
                continue
            orig_w, orig_h = rect[1]
            box = cv2.boxPoints(((cx, cy), (orig_w * 1.03, orig_h * 1.06), rect[2]))
            ordered = _order_quad_points(box.astype(np.float32))
            dst = np.array([[0, 0], [319, 0], [319, 95], [0, 95]], dtype=np.float32)
            M = cv2.getPerspectiveTransform(ordered, dst)
            warped = cv2.warpPerspective(bgr, M, (320, 96), flags=cv2.INTER_CUBIC)
            # Check vertical stroke energy inside rectified patch (real plates have strong vertical character edges!)
            gray_w = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
            sobel_x = np.abs(cv2.Sobel(gray_w, cv2.CV_32F, 1, 0, ksize=3))
            edge_score = float(np.mean(sobel_x[14:82, 16:304]))
            if edge_score < 14.0:
                continue
            # Also check if upper-white / lower-green gradient NEV plate got cropped only on its bottom green band
            if p_color == "green_8" and aspect > 4.2:
                tall_w = orig_w * 1.03 if orig_w >= orig_h else orig_w * 1.52
                tall_h = orig_h * 1.52 if orig_w >= orig_h else orig_h * 1.03
                box_tall = cv2.boxPoints(((cx, cy - rh * 0.22), (tall_w, tall_h), rect[2]))
                M_t = cv2.getPerspectiveTransform(_order_quad_points(box_tall.astype(np.float32)), dst)
                warped_t = cv2.warpPerspective(bgr, M_t, (320, 96), flags=cv2.INTER_CUBIC)
                candidates.append((edge_score * 1.05, warped_t, "green_8"))
            candidates.append((edge_score * min(1.3, area / 2400.0), warped, p_color))

    # Whole-image close-up fallback (if user cropped tightly to just the plate itself!)
    img_aspect = w_img / max(1.0, float(h_img))
    if 2.2 <= img_aspect <= 5.2 and not candidates:
        warped_full = cv2.resize(bgr, (320, 96), interpolation=cv2.INTER_CUBIC)
        mean_b, mean_g, mean_r = [float(np.mean(warped_full[:, :, i])) for i in range(3)]
        guess_c = "green_8" if (mean_g > mean_b * 1.08 and mean_g > mean_r * 1.12) else "blue_7"
        candidates.append((50.0, warped_full, guess_c))

    candidates.sort(key=lambda x: x[0], reverse=True)
    return [(w_patch, p_col) for _, w_patch, p_col in candidates[:4]]


def _read_rectified_plate_opencv(
    plate_bgr: np.ndarray,
    plate_color: str,
    known_plates: Optional[Sequence[str]] = None,
) -> Tuple[str, float, str]:
    """Segment 7 (oil) or 8 (NEV) characters from `320x96` rectified plate and compute calibrated confidence."""
    _ensure_glyph_templates()
    gray = cv2.cvtColor(plate_bgr, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 4))
    eq = clahe.apply(gray)

    # Blue plates have white chars on dark ground; Green NEV & Yellow plates have black chars on light ground
    thresh_flags = cv2.THRESH_BINARY + cv2.THRESH_OTSU if plate_color == "blue_7" else cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    _, bw = cv2.threshold(eq, 0, 255, thresh_flags)
    # Trim outer frame border & mounting rivets (prevents dark car bumper from inverting as fake edge chars on green/yellow plates!)
    bw[:8, :] = 0
    bw[-8:, :] = 0
    bw[:, :11] = 0
    bw[:, -11:] = 0

    # Clear outer rectangular plate border frames (`lw_c > 80` or `lh_c > 78`), rivets (`larea < 10`),
    # isolated spacer dot (`·` between slot 2 and slot 3), and edge bumper bleed BEFORE 1D projection!
    num_lbl, lbl_img, stats, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    for lid in range(1, num_lbl):
        lx, ly, lw_c, lh_c, larea = stats[lid]
        if lw_c > 80 or lh_c > 78 or larea < 10:
            bw[lbl_img == lid] = 0
        elif lw_c <= 15 and lh_c <= 15 and 68 <= lx <= 152 and 24 <= ly <= 68:
            # Circular spacer dot `·` (`沪C·13Q7X` / `粤B·D23568`) — prevent merging into slot 2 (`C` -> `G`)!
            bw[lbl_img == lid] = 0
        elif (lx <= 12 or (lx + lw_c) >= 308) and lw_c < 22:
            bw[lbl_img == lid] = 0

    # Find active vertical character band `[y_top, y_bot]` via horizontal transition density
    # Pad `±7px` so tall Chinese province top/bottom radicals (`粤`, `京`, `沪`, `宁`, `渝`) are NEVER clipped!
    row_trans = np.sum(np.abs(np.diff((bw > 0).astype(np.int16), axis=1)), axis=1)
    active_rows = np.where(row_trans >= 6)[0]
    if len(active_rows) < 18:
        return "", 0.0, "nev_8" if plate_color == "green_8" else "oil_7"
    y_top = max(4, int(active_rows[0]) - 7)
    y_bot = min(92, int(active_rows[-1]) + 7)
    if (y_bot - y_top) < 20:
        return "", 0.0, "nev_8" if plate_color == "green_8" else "oil_7"

    band = bw[y_top:y_bot, :]
    col_counts = np.sum(band > 0, axis=0)
    col_active = col_counts >= max(2, int((y_bot - y_top) * 0.08))

    raw_spans: List[Tuple[int, int]] = []
    in_span = False
    s_x = 0
    for x_i, is_on in enumerate(col_active):
        if is_on and not in_span:
            s_x = x_i
            in_span = True
        elif not is_on and in_span:
            if (x_i - s_x) >= 3:
                raw_spans.append((s_x, x_i))
            in_span = False
    if in_span and (320 - s_x) >= 3:
        raw_spans.append((s_x, 320))

    # Split touching 2-character spans:
    # - Leftmost CJK province slot (`sx0 < 44`) can naturally reach `48px` wide on rotated full-width CJK fonts (`wqy-zenhei`),
    #   so only split when `w_sp >= 54` (`Province + Letter`) and search the inter-char boundary `[48%..76%]` (never inside CJK!).
    # - Alphanumeric slots (`sx0 >= 44`) are narrower (`20..34px`), so split touching pairs at `w_sp >= 45`.
    split_spans: List[Tuple[int, int]] = []
    for sx0, sx1 in raw_spans:
        w_sp = sx1 - sx0
        if sx0 < 44 and w_sp >= 54:
            lo_x = sx0 + max(18, int(w_sp * 0.48))
            hi_x = sx0 + min(w_sp - 12, int(w_sp * 0.76))
            valley_rel = int(np.argmin(col_counts[lo_x:hi_x]))
            v_x = lo_x + valley_rel
            split_spans.append((sx0, v_x))
            split_spans.append((v_x + 1, sx1))
        elif sx0 >= 44 and w_sp >= 45:
            valley_rel = int(np.argmin(col_counts[sx0 + 11 : sx1 - 11]))
            v_x = sx0 + 11 + valley_rel
            split_spans.append((sx0, v_x))
            split_spans.append((v_x + 1, sx1))
        else:
            split_spans.append((sx0, sx1))

    # Merge multi-radical Chinese province strokes (`川`, `沪`, `鄂`, `湘`) strictly inside the leftmost province slot (`x1 <= 68`)
    merged_spans: List[Tuple[int, int]] = []
    for sx0, sx1 in split_spans:
        if merged_spans and len(merged_spans) == 1:
            px0, px1 = merged_spans[0]
            if px0 < 44 and sx1 <= 68 and (sx0 - px1) <= 10 and (sx1 - px0) <= 50:
                merged_spans[0] = (px0, sx1)
                continue
        merged_spans.append((sx0, sx1))

    # Filter out tiny spacer dot (`·` between char 2 and char 3, which has tiny pixel height `< 45%` of band height!)
    boxes: List[Tuple[int, int, int, int]] = []
    band_h = y_bot - y_top
    for sx0, sx1 in merged_spans:
        sub = band[:, sx0:sx1]
        ys_c, xs_c = np.where(sub > 0)
        if len(ys_c) < 10:
            continue
        cy0 = y_top + int(ys_c.min())
        cy1 = y_top + int(ys_c.max()) + 1
        ch_h = cy1 - cy0
        ch_w = int(xs_c.max()) - int(xs_c.min()) + 1
        if ch_h < max(16, int(band_h * 0.52)) or ch_w > 50:
            continue
        boxes.append((sx0 + int(xs_c.min()), cy0, ch_w, ch_h))

    expected_len = 8 if plate_color == "green_8" else 7
    # Poka-Yoke: Domestic oil plates (blue/yellow) are STRICTLY 7 chars; NEV green plates are STRICTLY 8 chars!
    # If left/right radicals of char 0 (`鄂`, `豫`, `湘`, `赣`, `鲁`) split into 2 boxes (`expected_len + 1`), fuse boxes[0] + boxes[1]!
    if len(boxes) == expected_len + 1 and (boxes[1][0] + boxes[1][2] - boxes[0][0]) <= 64:
        bx0 = min(boxes[0][0], boxes[1][0])
        by0 = min(boxes[0][1], boxes[1][1])
        bx1 = max(boxes[0][0] + boxes[0][2], boxes[1][0] + boxes[1][2])
        by1 = max(boxes[0][1] + boxes[0][3], boxes[1][1] + boxes[1][3])
        boxes = [(bx0, by0, bx1 - bx0, by1 - by0)] + boxes[2:]

    if len(boxes) != expected_len:
        return "", 0.0, "nev_8" if expected_len == 8 else "oil_7"

    # Recover thin 2~3px horizontal stroke overhangs on CJK slot 0 (`粤`, `京`, `宁`, `晋`, `豫`) clipped by `col_counts >= 4`!
    b0_x, b0_y, b0_w, b0_h = boxes[0]
    scan_x0 = max(13, b0_x - 8)
    scan_x1 = min(boxes[1][0] - 2, b0_x + b0_w + 8)
    if scan_x1 > scan_x0:
        ys_p0, xs_p0 = np.where(bw[y_top:y_bot, scan_x0:scan_x1] > 0)
        if len(xs_p0) >= 12:
            boxes[0] = (
                scan_x0 + int(xs_p0.min()),
                y_top + int(ys_p0.min()),
                int(xs_p0.max()) - int(xs_p0.min()) + 1,
                int(ys_p0.max()) - int(ys_p0.min()) + 1,
            )

    actual_len = expected_len
    energy_type = "nev_8" if actual_len == 8 else "oil_7"
    letter_templates = {k: v for k, v in _ALNUM_TEMPLATES.items() if k in VALID_PLATE_LETTERS}

    fg_gray = eq if plate_color == "blue_7" else (255 - eq)
    chars_out: List[str] = []
    confs: List[float] = []
    for idx, (x, y, w, h) in enumerate(boxes):
        raw_crop = bw[y : y + h, x : x + w]
        # Preserve slim aspect ratio for '1' before resizing to 24x44
        if idx >= 2 and (h / max(1.0, float(w))) >= 3.35:
            chars_out.append("1")
            confs.append(0.95)
            continue
        if idx == 0:
            if _PROV_TEMPLATES:
                gray_crop0 = fg_gray[y : y + h, x : x + w]
                norm_p = cv2.resize(gray_crop0, (32, 48), interpolation=cv2.INTER_AREA)
                pch, pconf, _ = _match_single_glyph(norm_p, _PROV_TEMPLATES, enforce_holes=False)
                chars_out.append(pch or "鄂")
                confs.append(pconf)
            else:
                chars_out.append("鄂")
                confs.append(0.55)
        elif idx == 1:
            norm_c = cv2.resize(raw_crop, (24, 44), interpolation=cv2.INTER_AREA)
            _, norm_bw = cv2.threshold(norm_c, 105, 255, cv2.THRESH_BINARY)
            lch, lconf, _ = _match_single_glyph(norm_bw, letter_templates, enforce_holes=True)
            chars_out.append(lch or "A")
            confs.append(lconf)
        else:
            norm_c = cv2.resize(raw_crop, (24, 44), interpolation=cv2.INTER_AREA)
            _, norm_bw = cv2.threshold(norm_c, 105, 255, cv2.THRESH_BINARY)
            ach, aconf, _ = _match_single_glyph(norm_bw, _ALNUM_TEMPLATES, enforce_holes=True)
            chars_out.append(ach or "0")
            confs.append(aconf)

    alnum_tail = "".join(chars_out[1:])
    alnum_conf = sum(confs[1:]) / max(1, len(confs) - 1)
    full_plate = "".join(chars_out)
    # Per-slot weakest-link guard: if ANY character (including province!) is low-confidence, cap below 0.90 so VLM verifies!
    weakest_cap = min(confs) + 0.14 if confs else 0.0
    overall_conf = min((confs[0] * 0.28) + (alnum_conf * 0.72), weakest_cap)

    # Workspace Active-Pass / Tenant Prior Boost: if slots 2..N match a known expected plate in this community!
    if known_plates and alnum_conf >= 0.80:
        matched_known = [
            str(kp).upper()
            for kp in known_plates
            if len(str(kp)) == actual_len and str(kp).upper()[1:] == alnum_tail
        ]
        if len(matched_known) == 1:
            full_plate = matched_known[0]
            overall_conf = max(overall_conf, min(0.98, alnum_conf + 0.08))

    chk = validate_plate_poka_yoke(full_plate)
    if not chk["valid"]:
        return "", 0.0, energy_type
    return chk["plate"], round(overall_conf, 3), chk["energy_type"]


def recognize_plate_hybrid_ram(
    raw_image_bytes: bytes,
    vision_pipeline: Optional[Any] = None,
    known_plates: Optional[Sequence[str]] = None,
    telemetry_store: Optional[Any] = None,
    ws_id: str = "default",
    opencv_threshold: float = 0.90,
    post_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    2-Tier Privacy-Safe RAM Plate Recognizer:
    - Tier 1 (`OpenCV`): If `confidence >= 0.90`, returns immediately (`0` cloud calls, `<25ms`).
    - Tier 2 (`VLM Crop Verification`): Escalates sharpened OpenCV plate crop + context frame when `< 0.90`.
    """
    t0 = time.perf_counter()
    if not raw_image_bytes:
        return {"ok": False, "error": "未收到图片数据", "raw_images_written_to_disk": 0}
    if len(raw_image_bytes) > 6 * 1024 * 1024:
        return {"ok": False, "error": "图片超过 6MB 内存安全上限", "raw_images_written_to_disk": 0}

    best_cv_plate = ""
    best_cv_conf = 0.0
    best_energy = "oil_7"
    vlm_data_uris: List[str] = []

    try:
        buf = np.frombuffer(raw_image_bytes, dtype=np.uint8)
        img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if img is None or img.size == 0:
            return {"ok": False, "error": "无法解码车牌照片，请重拍清晰画面", "raw_images_written_to_disk": 0}

        # Keep up to 1440px in RAM so distant plates stay sharp for OpenCV & VLM!
        h, w = img.shape[:2]
        if max(h, w) > 1440:
            sc = 1440.0 / float(max(h, w))
            img = cv2.resize(img, (max(32, int(w * sc)), max(32, int(h * sc))), interpolation=cv2.INTER_AREA)

        plate_patches = _locate_plate_candidates_opencv(img)
        best_patch: Optional[np.ndarray] = None
        for patch_bgr, p_col in plate_patches:
            if best_patch is None:
                best_patch = patch_bgr
            cand_p, cand_c, cand_e = _read_rectified_plate_opencv(patch_bgr, p_col, known_plates=known_plates)
            if cand_c > best_cv_conf and cand_p:
                best_cv_plate = cand_p
                best_cv_conf = cand_c
                best_energy = cand_e
                best_patch = patch_bgr

        # TIER 1 FAST EXIT: OpenCV confidence >= 90%!
        if best_cv_plate and best_cv_conf >= opencv_threshold:
            del img, buf
            return {
                "ok": True,
                "ocr_available": True,
                "engine": "opencv_fast",
                "confidence": best_cv_conf,
                "plate": best_cv_plate,
                "energy_type": best_energy,
                "plate_length": len(best_cv_plate),
                "violation_hint": "none",
                "raw_images_written_to_disk": 0,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
            }

        # Prepare high-clarity RAM JPEG(s) for Tier-2 VLM Verification:
        # 1) If OpenCV located a plate quad, upscale 2x (`640x192`) with light unsharp mask so VLM reads tiny/angled plates effortlessly!
        if best_patch is not None:
            zoom_patch = cv2.resize(best_patch, (640, 192), interpolation=cv2.INTER_CUBIC)
            blur_p = cv2.GaussianBlur(zoom_patch, (0, 0), 1.2)
            sharp_patch = cv2.addWeighted(zoom_patch, 1.45, blur_p, -0.45, 0)
            ok_p, enc_p = cv2.imencode(".jpg", sharp_patch, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
            if ok_p:
                vlm_data_uris.append("data:image/jpeg;base64," + base64.b64encode(enc_p.tobytes()).decode("ascii"))

        # 2) Context frame (`<=1120px`, quality 84 — NEVER 640px detail:low!)
        ctx_img = img
        if max(ctx_img.shape[:2]) > 1120:
            sc2 = 1120.0 / float(max(ctx_img.shape[:2]))
            ctx_img = cv2.resize(ctx_img, (int(ctx_img.shape[1] * sc2), int(ctx_img.shape[0] * sc2)), interpolation=cv2.INTER_AREA)
        ok_c, enc_c = cv2.imencode(".jpg", ctx_img, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
        if ok_c:
            vlm_data_uris.append("data:image/jpeg;base64," + base64.b64encode(enc_c.tobytes()).decode("ascii"))
        del img, ctx_img, buf
    finally:
        del raw_image_bytes

    # TIER 2: VLM High-Clarity Verification (supports Azure Foundry `/responses`, `gpt-5`, and custom `post_fn` tests)
    from app.ai_mesh import ai_mesh
    from app.config import config_manager
    from app.vision_pipeline import VisionPipeline

    vlm_cfg = config_manager.get().get("vlm") or {}
    if str(vlm_cfg.get("mode") or "hybrid") == "local_only" and post_fn is None:
        return {
            "ok": True,
            "ocr_available": bool(best_cv_plate),
            "engine": "opencv_candidate" if best_cv_plate else "local_only",
            "confidence": best_cv_conf,
            "plate": best_cv_plate,
            "energy_type": best_energy,
            "violation_hint": "none",
            "raw_images_written_to_disk": 0,
            "message": "已填入本地图像预识结果，请核对" if best_cv_plate else "当前为纯本地模式，请对准车牌近拍或直接输码",
        }

    cv_hint_txt = f"（OpenCV初筛候选：{best_cv_plate}，置信度 {best_cv_conf:.2f}，请严格以图片真实字符为准核验）" if best_cv_plate else ""
    sys_prompt = (
        "你是高精度中国机动车号牌与停车规范核验专家。\n"
        "防呆规则：国内燃油蓝/黄牌严格为7位（如 鄂A88990），新能源绿牌严格为8位（如 粤BD123456），第2位必为字母且车牌不含字母 I 和 O。\n"
        '请仅输出一行严格JSON：{"plate":"鄂A88990","energy_type":"oil_7","violation_hint":"none"}；'
        "其中 energy_type 为 oil_7 或 nev_8，violation_hint 为 none / multi_stall / no_parking_zone；若画面无车牌则 plate 填 \"\"。"
    )
    usr_prompt = f"请识别图中中国车牌号与停车状态{cv_hint_txt}，仅输出JSON："

    raw_vlm_txt: Optional[str] = None
    last_err = "尚未配置云端视觉密钥"

    if vision_pipeline is not None and post_fn is None:
        raw_vlm_txt, vlm_err, _ = vision_pipeline._post_vlm_completions(
            vlm_cfg,
            prompt_text=usr_prompt,
            image_data_uri=vlm_data_uris,
            max_tokens=160,
            reasoning_effort="low",
            timeout_override=7.5,
            system_prompt=sys_prompt,
        )
        if vlm_err:
            last_err = vlm_err
    else:
        nodes = ai_mesh.resolve_candidate_nodes(vlm_cfg, role="vlm")
        http_post = post_fn or requests.post
        for node in nodes[:3]:
            nid = node["_mesh_id"]
            url, api_style, pri_h, fb_h = VisionPipeline.resolve_vlm_request_target(node)
            try:
                if api_style == "responses":
                    c_blocks: List[Dict[str, Any]] = [{"type": "input_text", "text": usr_prompt}]
                    for u_img in vlm_data_uris:
                        c_blocks.append({"type": "input_image", "image_url": u_img, "detail": "high"})
                    payload: Dict[str, Any] = {
                        "model": node.get("model", "gpt-4o"),
                        "max_output_tokens": 256,
                        "input": [
                            {"role": "system", "content": [{"type": "input_text", "text": sys_prompt}]},
                            {"role": "user", "content": c_blocks},
                        ],
                    }
                else:
                    c_blocks = [{"type": "text", "text": usr_prompt}]
                    for u_img in vlm_data_uris:
                        c_blocks.append({"type": "image_url", "image_url": {"url": u_img, "detail": "high"}})
                    payload = {
                        "model": node.get("model", "gpt-4o"),
                        "temperature": 0.0,
                        "max_tokens": 140,
                        "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": c_blocks}],
                    }
                resp = http_post(url, headers=pri_h, json=payload, timeout=(2.0, 7.0))
                if resp.status_code == 401 and fb_h and fb_h != pri_h:
                    resp = http_post(url, headers=fb_h, json=payload, timeout=(2.0, 7.0))
                if resp.status_code == 400 and api_style != "responses":
                    payload.pop("temperature", None)
                    payload["max_completion_tokens"] = payload.pop("max_tokens", 140)
                    resp = http_post(url, headers=pri_h, json=payload, timeout=(2.0, 7.0))
                if 200 <= resp.status_code < 300:
                    rj = resp.json()
                    raw_vlm_txt = VisionPipeline._extract_responses_api_text(rj)
                    ai_mesh.mark_node_success(nid, (time.perf_counter() - t0) * 1000.0)
                    break
                last_err = f"HTTP {resp.status_code}"
            except Exception as exc:
                last_err = str(exc)[:100]

    del vlm_data_uris

    if raw_vlm_txt:
        m_j = re.search(r"\{.*\}", raw_vlm_txt, re.DOTALL)
        parsed = {}
        if m_j:
            try:
                parsed = json.loads(m_j.group(0))
            except Exception:
                parsed = {}
        raw_pl = str(parsed.get("plate") or raw_vlm_txt or "").strip()
        chk_v = validate_plate_poka_yoke(raw_pl)
        final_p = chk_v["plate"] if chk_v["valid"] else best_cv_plate
        vio_h = str(parsed.get("violation_hint") or "none").strip().lower()
        if vio_h not in ("none", "multi_stall", "no_parking_zone"):
            vio_h = "none"
        return {
            "ok": True,
            "ocr_available": True,
            "engine": "vlm_verified" if chk_v["valid"] else ("opencv_candidate" if best_cv_plate else "vlm_empty"),
            "confidence": 0.96 if chk_v["valid"] else best_cv_conf,
            "plate": final_p,
            "energy_type": chk_v["energy_type"] if chk_v["valid"] else best_energy,
            "plate_length": len(final_p),
            "violation_hint": vio_h,
            "raw_images_written_to_disk": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        }

    return {
        "ok": True,
        "ocr_available": bool(best_cv_plate),
        "engine": "opencv_candidate" if best_cv_plate else "unavailable",
        "confidence": best_cv_conf,
        "plate": best_cv_plate,
        "energy_type": best_energy,
        "violation_hint": "none",
        "raw_images_written_to_disk": 0,
        "message": "已填入本地预识车牌，请核对" if best_cv_plate else f"未看清车牌（{last_err}），请靠近车牌正拍或直接输4位码",
    }


def classify_voice_intent_hub(
    raw_text: str,
    units: List[Dict[str, Any]],
    current_unit_id: str = "",
    known_plates: Optional[Sequence[str]] = None,
    ws_id: str = "default",
    allow_llm: bool = True,
    post_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Hybrid AI + Phonetic Voice Intent Classifier (`/api/voice/intent-hub`):
    Eliminates '答非所问' (answering parking-full when the resident actually said a visitor/friend/plate is coming):
    - Classifies into: `arrange_visitor` | `arrange_courier` | `today_brief` | `parking_qa`
    - Runs phonetic plate lattice decoding (`呃额13Q7X9汇过来` -> `鄂A13Q7X9` / `鄂A3Q7X9`) + optional LLM refinement.
    """
    from app.ai_mesh import ai_mesh
    from app.config import config_manager
    from app.vision_pipeline import VisionPipeline
    from app.visitor_pass import parse_spoken_visitor_invite

    q = str(raw_text or "").strip()
    if not q:
        return {"ok": False, "error": "请输入或说出内容"}

    # Fast-path 0: Mic-check / Greeting (`"hello hello"`, `"喂喂"`, `"你好"`, `"在吗"`) -> <0.5ms, 0 LLM calls!
    q_compact = re.sub(r"[，。！？,.!?、~\-_\s]+", "", q).lower()
    if re.fullmatch(r"(?:hello|hi|hey|ok|test|testing|哈喽|嗨|喂|你好|您好|在吗|在不在|听到吗|能听到吗|测试)+", q_compact):
        return {
            "ok": True,
            "intent": "greeting_check",
            "engine": "fast_greeting",
            "raw_speech": q,
            "reply_text": "我在呢！您可以直接说「回几号楼停哪」、「附近哪里有加油站」，或报车牌号生成访客通行码。",
            "unit_id": current_unit_id or (units[0]["unit_id"] if units else "1-1"),
            "pass_kind": "short_visit",
            "duration_key": "4h",
            "plate": "",
            "energy_type": "oil_7",
            "province_missing": False,
            "partial_slots": [],
            "phonetic_hint": "",
            "plate_uncertain": False,
            "prov_candidates": ["鄂", "粤", "沪", "京", "浙", "苏"],
            "letter_candidates": ["A", "B", "C", "D"],
            "alt_plates": [],
        }

    phonetic_res = decode_spoken_plate_phonetics(q, default_prov="鄂", known_plates=known_plates)
    base_inv = parse_spoken_visitor_invite(q, units)

    # Deterministic high-recall semantic scoring before/alongside AI
    is_poi_or_status_q = any(
        k in q
        for k in (
            "驿站", "菜鸟", "丰巢", "取快递", "寄快递", "拿快递", "哪里有", "在哪",
            "加油站", "加油", "超充", "快充站", "洗车", "补胎", "汽修", "保养", "药店", "超市",
            "还有多久", "什么时候到期", "过期了吗", "几张码", "有效码",
        )
    )
    is_courier_kw = (not is_poi_or_status_q) and any(k in q for k in ("外卖", "快递", "闪送", "跑腿", "送餐", "美团", "饿了么", "骑手"))
    is_today_kw = any(k in q for k in ("今日", "今天有什么", "待办", "快到期", "简报", "物业通知", "租期", "剩几天"))
    is_parking_kw = is_poi_or_status_q or any(k in q for k in ("停哪", "空位", "车位", "好停车", "充电桩", "充电位", "宽位", "SUV", "招租", "优惠"))
    is_visitor_kw = (not is_poi_or_status_q) and any(
        k in q
        for k in (
            "访客", "来客", "客人", "朋友", "亲戚", "爸妈", "父母", "岳父", "岳母",
            "过来", "汇过来", "会过来", "到访", "来访", "探访", "探亲", "做客", "串门",
            "放行", "通行码", "访客码", "预约", "过夜", "住几", "搬家", "装修", "师傅", "接人", "送货",
        )
    )

    det_intent = "parking_qa"
    if is_courier_kw and not is_parking_kw:
        det_intent = "arrange_courier"
    elif is_today_kw and not is_visitor_kw and not phonetic_res["found"]:
        det_intent = "today_brief"
    elif is_visitor_kw or (phonetic_res["found"] and not is_parking_kw):
        det_intent = "arrange_visitor"

    # Optional AI Intent & Plate Disambiguation ONLY when genuinely ambiguous or homophone-uncertain:
    # When an exact standard plate (`粤B34567`, `uncertain=False`) or clear keyword is already matched,
    # skip the cloud LLM round-trip so the slot card pops up in <5ms even under high cloud latency!
    vlm_cfg = config_manager.get().get("vlm") or {}
    ai_intent = ""
    ai_plate = ""
    ai_unit = ""
    ai_kind = ""
    ai_dur = ""
    has_uncertain_plate = bool(phonetic_res["found"] and phonetic_res.get("uncertain") and not phonetic_res.get("province_missing"))
    is_ambiguous_sentence = not (is_parking_kw or is_courier_kw or is_today_kw or is_visitor_kw or phonetic_res["found"])
    need_ai_refine = allow_llm and (post_fn is not None or has_uncertain_plate or is_ambiguous_sentence)
    if need_ai_refine and (str(vlm_cfg.get("mode") or "hybrid") != "local_only" or post_fn is not None):
        nodes = ai_mesh.resolve_candidate_nodes(vlm_cfg, role="llm") or ai_mesh.resolve_candidate_nodes(vlm_cfg, role="vlm")
        if nodes and config_manager.has_finops_headroom("vlm", cost_cny=0.001, workspace_id=ws_id)[0]:
            node = nodes[0]
            nid = node.get("_mesh_id") or "primary"
            cooldown_s = float(vlm_cfg.get("cooldown_seconds") or 60.0)
            url, api_style, pri_h, fb_h = VisionPipeline.resolve_vlm_request_target(node)
            unit_ids_sample = ", ".join(str(u.get("unit_id") or "") for u in (units or [])[:20])
            sys_p = (
                "你是智慧社区语音意图与车牌同音纠偏路由器。请判断业主这句话的真实意图，切勿把『有访客/朋友/某车牌要过来』误判为查空车位！\n"
                "意图枚举：\n"
                "- arrange_visitor：有访客/亲友/车辆要过来、办通行码、探亲、过夜、搬家装修\n"
                "- arrange_courier：外卖、快递、闪送、跑腿寻楼\n"
                "- today_brief：询问今日通知、待办、通行码或租约到期情况\n"
                "- parking_qa：询问空车位、停哪最近、充电桩、SUV宽位、周边洗车优惠\n"
                "车牌纠偏铁律：\n"
                "1. 语音常把首字『鄂』听成数字『2』或『呃/饿』（如『2A3Q7X9』实为7位油车『鄂A3Q7X9』，严禁在2A前再套鄂A导致吞掉末位9！）；『粤B』常听成『月币』。\n"
                "2. 若用户完全没说首字省份（如只说『车牌A3Q7X9』或『3Q7X9』），plate必须填空字符串\"\"，不要擅自编造省份。\n"
                f"本小区单元号参考：[{unit_ids_sample}]。\n"
                '仅输出一行JSON：{"intent":"arrange_visitor","plate":"鄂A3Q7X9","unit_id":"","pass_kind":"short_visit","duration_key":"4h"}'
            )
            http_post = post_fn or requests.post
            t_llm0 = time.perf_counter()
            try:
                if api_style == "responses":
                    pl_body: Dict[str, Any] = {
                        "model": node.get("model", "gpt-4o-mini"),
                        "max_output_tokens": 160,
                        "input": [
                            {"role": "system", "content": [{"type": "input_text", "text": sys_p}]},
                            {"role": "user", "content": [{"type": "input_text", "text": q}]},
                        ],
                    }
                else:
                    pl_body = {
                        "model": node.get("model", "gpt-4o-mini"),
                        "temperature": 0.0,
                        "max_tokens": 120,
                        "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": q}],
                    }
                resp = http_post(url, headers=pri_h or fb_h, json=pl_body, timeout=(1.2, 2.2))
                if resp.status_code == 400 and api_style != "responses":
                    pl_body.pop("temperature", None)
                    pl_body["max_completion_tokens"] = pl_body.pop("max_tokens", 120)
                    resp = http_post(url, headers=pri_h or fb_h, json=pl_body, timeout=(1.2, 2.2))
                if 200 <= resp.status_code < 300:
                    ai_mesh.mark_node_success(nid, (time.perf_counter() - t_llm0) * 1000.0)
                    txt_ai = VisionPipeline._extract_responses_api_text(resp.json())
                    mj = re.search(r"\{.*\}", txt_ai, re.DOTALL)
                    if mj:
                        obj = json.loads(mj.group(0))
                        cand_i = str(obj.get("intent") or "").strip()
                        if cand_i in ("arrange_visitor", "arrange_courier", "today_brief", "parking_qa"):
                            ai_intent = cand_i
                        chk_ai_p = validate_plate_poka_yoke(str(obj.get("plate") or ""))
                        if chk_ai_p["valid"]:
                            ai_plate = chk_ai_p["plate"]
                        ai_unit = str(obj.get("unit_id") or "").strip()
                        ai_kind = str(obj.get("pass_kind") or "").strip()
                        ai_dur = str(obj.get("duration_key") or "").strip()
                elif resp.status_code in (429, 500, 502, 503, 504) and post_fn is None:
                    ai_mesh.mark_node_failure(nid, f"HTTP {resp.status_code}", cooldown_sec=cooldown_s)
            except Exception as exc:
                if post_fn is None:
                    ai_mesh.mark_node_failure(nid, str(exc), cooldown_sec=cooldown_s)

    final_intent = ai_intent or det_intent
    prov_missing = bool(phonetic_res.get("province_missing"))
    if prov_missing:
        # User omitted province in speech -> NEVER let LLM silently invent a province; prompt user on Slot 1!
        eff_plate = ""
        partial_slots = list(phonetic_res.get("partial_slots") or [])
    else:
        ph_best = phonetic_res["best_plate"]
        # Guard against LLM shifting `2A3Q7X9` -> `鄂A2A3Q7X` (dropping trailing char of phonetic lattice!)
        if ph_best and ai_plate and ph_best[-1] != ai_plate[-1] and ph_best[-1] in q.upper():
            best_plate = ph_best
        else:
            best_plate = ai_plate or ph_best or base_inv.get("plate_number") or ""
        p_check = validate_plate_poka_yoke(best_plate) if best_plate else {"valid": False, "plate": "", "energy_type": phonetic_res["energy_type"]}
        eff_plate = p_check["plate"] if p_check["valid"] else best_plate
        partial_slots = list(eff_plate) if eff_plate else list(phonetic_res.get("partial_slots") or [])

    eff_energy = "nev_8" if len(eff_plate) == 8 else ("oil_7" if len(eff_plate) == 7 else phonetic_res["energy_type"])
    eff_unit = ai_unit or base_inv.get("unit_id") or current_unit_id or (units[0]["unit_id"] if units else "1-1")
    base_kind = base_inv.get("pass_kind") or "short_visit"
    base_dur = base_inv.get("duration_key") or "4h"
    if final_intent == "arrange_courier":
        eff_kind = "courier"
        eff_dur = base_dur if base_kind == "courier" else "60m"
    elif base_kind != "short_visit" or base_dur != "4h":
        # Deterministic spoken time words ("明天"->48h, "送货"->2h, "7天"->7d) take precedence over generic LLM defaults
        eff_kind = base_kind
        eff_dur = base_dur
    else:
        eff_kind = ai_kind if ai_kind in ("short_visit", "overnight", "family_long", "service") else base_kind
        eff_dur = ai_dur if ai_dur and ai_dur != "today" else base_dur

    return {
        "ok": True,
        "intent": final_intent,
        "engine": "ai_plus_phonetic" if ai_intent else "phonetic_lattice",
        "raw_speech": q,
        "unit_id": eff_unit,
        "pass_kind": eff_kind,
        "duration_key": eff_dur,
        "plate": eff_plate,
        "energy_type": eff_energy,
        "province_missing": prov_missing,
        "partial_slots": partial_slots,
        "phonetic_hint": str(phonetic_res.get("phonetic_hint") or ""),
        "plate_uncertain": bool(prov_missing or phonetic_res["uncertain"] or (eff_plate and len(eff_plate) not in (7, 8))),
        "prov_candidates": phonetic_res["prov_candidates"],
        "letter_candidates": phonetic_res["letter_candidates"],
        "alt_plates": [p for p in phonetic_res["alt_plates"] if p != eff_plate][:3],
    }
