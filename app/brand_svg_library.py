"""Official Pure-Code Geometric SVG Brand Logo, QR Code & WeChat OG Share Card Library.

Crafted in the ListingWorker / Rental-Steward (`业财售`) geometric squircle design language:
- 6 role- & scene-specific SVG brand marks (`64x64` viewBox, `rx="16"` squircle, inner rim highlight,
  bold 4.4~5px rounded strokes, crisp from `16px` favicon to `4K` print):
  1. `canopy-stall-radar`    — 邻里寻位主标（翠绿屋檐 + U型车位框 + 实时呼吸信标，`parking.*` 默认）
  2. `sonic-carplay-wave`    — 声波伴航标（深海蓝动态导航环 + 3道律动语音声波柱，`voice.*` 默认）
  3. `vip-shield-pass`       — 贵宾通行印（靛蓝尊享卡印 + 四芒星核 + 核验勾弧，开车访客 `?visit=` 专属）
  4. `express-arrow-pin`     — 闪送寻楼标（青碧高反差车头朝向指针 + 单元门靶点，外卖骑手 `?visit=` 专属）
  5. `steward-patrol-shield` — 智巡护院盾（曜石黑几何盾印 + 翠绿零原图视觉瞳孔，`/patrol` 物业门岗专属）
  6. `omni-park-loop`        — 智联活链环（曜石黑底 + 双环咬合活链 ∞ + AI 星芒，`:8790` 平台管理中枢）
- Zero-dependency ISO/IEC 18004 QR Code SVG generator (Versions 1..7, Byte mode, up to 154 UTF-8 bytes)
- Dynamic RAM-only WeChat OpenGraph PNG card synthesizer (`render_wechat_og_card_png`).
"""

from __future__ import annotations

import html
import io
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

DEFAULT_PRESET_ID = "canopy-stall-radar"

_THEME_DEFS: Dict[str, str] = {
    "emerald": """  <defs>
    <linearGradient id="cpBgEm" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0AD168"/>
      <stop offset="55%" stop-color="#07C160"/>
      <stop offset="100%" stop-color="#047857"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="url(#cpBgEm)"/>
  <rect x="1" y="1" width="62" height="62" rx="15" fill="none" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="1.5"/>""",
    "ocean": """  <defs>
    <linearGradient id="cpBgOc" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#38BDF8"/>
      <stop offset="52%" stop-color="#0A84FF"/>
      <stop offset="100%" stop-color="#005BB5"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="url(#cpBgOc)"/>
  <rect x="1" y="1" width="62" height="62" rx="15" fill="none" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="1.5"/>""",
    "indigo": """  <defs>
    <linearGradient id="cpBgIn" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#818CF8"/>
      <stop offset="55%" stop-color="#4F46E5"/>
      <stop offset="100%" stop-color="#312E81"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="url(#cpBgIn)"/>
  <rect x="1" y="1" width="62" height="62" rx="15" fill="none" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="1.5"/>""",
    "teal": """  <defs>
    <linearGradient id="cpBgTl" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#2DD4BF"/>
      <stop offset="55%" stop-color="#0D9488"/>
      <stop offset="100%" stop-color="#115E59"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="url(#cpBgTl)"/>
  <rect x="1" y="1" width="62" height="62" rx="15" fill="none" stroke="#FFFFFF" stroke-opacity="0.22" stroke-width="1.5"/>""",
    "obsidian": """  <defs>
    <linearGradient id="cpBgOb" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#1E293B"/>
      <stop offset="100%" stop-color="#09090B"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="url(#cpBgOb)"/>
  <rect x="1" y="1" width="62" height="62" rx="15" fill="none" stroke="#FFFFFF" stroke-opacity="0.16" stroke-width="1.5"/>""",
}


BRAND_SVG_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "canopy-stall-radar",
        "code": "01",
        "name": "屋檐寻位标",
        "en_name": "Canopy Stall Radar",
        "scene": "parking_18790",
        "scene_label": "全屏态势大图 (parking.*)",
        "tags": ["默认主标", "公益寻位", "实时余位"],
        "desc": "现代社区人字屋脊 + 标准 U 型泊位线框 + 右上角 1:1 实时绿波呼吸点，一眼传达回家有位",
        "theme": "emerald",
        "inner_svg": """  <path d="M13 28L32 13.5L51 28" fill="none" stroke="#FFFFFF" stroke-width="4.8" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="48.5" cy="17" r="3.4" fill="#BBF7D0"/>
  <path d="M20.5 33.5V46.5C20.5 49 22.5 51 25 51H39C41.5 51 43.5 49 43.5 46.5V33.5" fill="none" stroke="#A7F3D0" stroke-width="4.4" stroke-linecap="round"/>
  <circle cx="32" cy="40.5" r="4.2" fill="#FFFFFF"/>""",
    },
    {
        "id": "sonic-carplay-wave",
        "code": "02",
        "name": "声波伴航标",
        "en_name": "Sonic CarPlay Wave",
        "scene": "voice_18791",
        "scene_label": "车载语音伴航 (voice.*)",
        "tags": ["车载免手", "AI 语音", "Siri 伴航"],
        "desc": "深海蓝动态开口伴航环内嵌 3 道律动 AI 语音声波柱，直击上车开口即播、全程免看屏幕体验",
        "theme": "ocean",
        "inner_svg": """  <path d="M48.5 21A20 20 0 1 0 50.5 40" fill="none" stroke="#BAE6FD" stroke-width="4.4" stroke-linecap="round"/>
  <circle cx="50" cy="30.5" r="3.3" fill="#FFFFFF"/>
  <line x1="23.5" y1="28.5" x2="23.5" y2="37.5" stroke="#BAE6FD" stroke-width="4.4" stroke-linecap="round"/>
  <line x1="31.5" y1="21.5" x2="31.5" y2="42.5" stroke="#FFFFFF" stroke-width="4.6" stroke-linecap="round"/>
  <line x1="39.5" y1="26" x2="39.5" y2="39" stroke="#BAE6FD" stroke-width="4.4" stroke-linecap="round"/>""",
    },
    {
        "id": "vip-shield-pass",
        "code": "03",
        "name": "贵宾通行印",
        "en_name": "VIP Visitor Pass",
        "scene": "visitor_pass",
        "scene_label": "亲友来访通行证 (?visit=)",
        "tags": ["尊享访客", "4位通行码", "拍牌秒过"],
        "desc": "圆角贵宾卡券轮廓融合右上尊享星芒与顺滑放行勾弧，转发微信尽显体面礼遇",
        "theme": "indigo",
        "inner_svg": """  <rect x="14" y="18" width="36" height="28" rx="7" fill="none" stroke="#C7D2FE" stroke-width="4.2"/>
  <path d="M24 32.5L29.5 38L40.5 26.5" fill="none" stroke="#FFFFFF" stroke-width="4.8" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M48 11.5Q48 16.5 53 16.5Q48 16.5 48 21.5Q48 16.5 43 16.5Q48 16.5 48 11.5Z" fill="#FFFFFF"/>""",
    },
    {
        "id": "express-arrow-pin",
        "code": "04",
        "name": "闪送寻楼标",
        "en_name": "Express Wayfinding Pin",
        "scene": "courier_wayfinding",
        "scene_label": "外卖快递寻楼卡 (骑手专享)",
        "tags": ["车头朝向", "秒找单元门", "纯人行隔离"],
        "desc": "高反差青碧底色配第一视角导航飞镖与单元门锚点，户外强光下骑手一瞥即辨方向",
        "theme": "teal",
        "inner_svg": """  <circle cx="46.5" cy="17.5" r="4.2" fill="#99F6E4"/>
  <path d="M32 14.5L47.5 47.5L32 39.5L16.5 47.5L32 14.5Z" fill="none" stroke="#FFFFFF" stroke-width="4.6" stroke-linejoin="round"/>""",
    },
    {
        "id": "steward-patrol-shield",
        "code": "05",
        "name": "智巡护院盾",
        "en_name": "Steward Patrol Shield",
        "scene": "patrol_console",
        "scene_label": "物业门岗巡检台 (/patrol)",
        "tags": ["零原图落盘", "三色看板", "极速核验"],
        "desc": "曜石黑安全盾牌中央镶嵌 #07C160 翡翠视觉智巡核，象征隐私守护与秩序治理兼备",
        "theme": "obsidian",
        "inner_svg": """  <path d="M32 12.5L49 19V32.5C49 43 41.5 50 32 52.5C22.5 50 15 43 15 32.5V19L32 12.5Z" fill="none" stroke="#FFFFFF" stroke-opacity="0.88" stroke-width="4.2" stroke-linejoin="round"/>
  <circle cx="32" cy="32" r="7.5" fill="#07C160"/>
  <circle cx="32" cy="32" r="2.8" fill="#FFFFFF"/>""",
    },
    {
        "id": "omni-park-loop",
        "code": "06",
        "name": "智联活链环",
        "en_name": "OmniLink Admin Core",
        "scene": "admin_8790",
        "scene_label": "平台管理后台 (admin.*)",
        "tags": ["家族同源", "多院协同", "AI 中枢"],
        "desc": "承袭业财售 ListingWorker 家族基因：曜石黑方印 + 双环咬合活链 + 翠绿 AI 四芒星枢",
        "theme": "obsidian",
        "inner_svg": """  <path d="M18.5 12Q18.5 18.5 25 18.5Q18.5 18.5 18.5 25Q18.5 18.5 12 18.5Q18.5 18.5 18.5 12Z" fill="#07C160"/>
  <g transform="rotate(-28 33 35)">
    <rect x="13.5" y="27.5" width="22" height="15" rx="7.5" fill="none" stroke="#07C160" stroke-width="4.4"/>
    <rect x="28.5" y="27.5" width="22" height="15" rx="7.5" fill="none" stroke="#FFFFFF" stroke-width="4.4"/>
  </g>""",
    },
]

PRESET_BY_ID: Dict[str, Dict[str, Any]] = {p["id"]: p for p in BRAND_SVG_PRESETS}

SCENE_DEFAULT_PRESET: Dict[str, str] = {
    "parking_18790": "canopy-stall-radar",
    "voice_18791": "sonic-carplay-wave",
    "visitor_pass": "vip-shield-pass",
    "courier_wayfinding": "express-arrow-pin",
    "patrol_console": "steward-patrol-shield",
    "admin_8790": "omni-park-loop",
}


def build_brand_svg(
    preset_id: str = DEFAULT_PRESET_ID,
    *,
    variant: str = "mark",
    cn_title: str = "邻里寻位",
    en_title: str = "Community Parking",
) -> str:
    """Build standalone SVG XML for `mark` (512x512), `favicon` (32x32), `lockup_light`, `lockup_dark`, or `mono`."""
    preset = PRESET_BY_ID.get(preset_id) or PRESET_BY_ID[DEFAULT_PRESET_ID]
    bg_block = _THEME_DEFS.get(preset["theme"], _THEME_DEFS["emerald"])
    inner = preset["inner_svg"]

    if variant == "favicon":
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="32" height="32">\n'
            f"{bg_block}\n{inner}\n</svg>\n"
        )

    if variant == "mono":
        mono_inner = inner
        for c_hex in ("#FFFFFF", "#A7F3D0", "#BBF7D0", "#BAE6FD", "#C7D2FE", "#99F6E4", "#07C160"):
            mono_inner = mono_inner.replace(c_hex, "#0F172A")
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="512" height="512">\n'
            '  <rect x="3" y="3" width="58" height="58" rx="14" fill="none" stroke="#0F172A" stroke-width="3.5"/>\n'
            f"{mono_inner}\n</svg>\n"
        )

    if variant in ("lockup_light", "lockup_dark"):
        is_dark = variant == "lockup_dark"
        bg_rect = '  <rect width="380" height="80" rx="16" fill="#0F172A"/>\n' if is_dark else ""
        cn_col = "#FFFFFF" if is_dark else "#0F172A"
        en_col = "#94A3B8" if is_dark else "#64748B"
        div_col = "rgba(255,255,255,0.22)" if is_dark else "rgba(15,23,42,0.16)"
        safe_cn = html.escape((cn_title or "邻里寻位").strip()[:16])
        safe_en = html.escape((en_title or "Community Parking").strip()[:26])
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 380 80" width="760" height="160" '
            'font-family="-apple-system, BlinkMacSystemFont, \'SF Pro Display\', \'PingFang SC\', \'Microsoft YaHei\', sans-serif">\n'
            f"{bg_rect}"
            '  <g transform="translate(14, 12) scale(0.875)">\n'
            f"{bg_block}\n{inner}\n"
            "  </g>\n"
            f'  <text x="84" y="47" font-size="22" font-weight="800" letter-spacing="-0.4" fill="{cn_col}">{safe_cn}</text>\n'
            f'  <line x1="192" y1="29" x2="192" y2="51" stroke="{div_col}" stroke-width="1.5"/>\n'
            f'  <text x="204" y="46" font-size="15.5" font-weight="600" fill="{en_col}">{safe_en}</text>\n'
            "</svg>\n"
        )

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="512" height="512">\n'
        f"{bg_block}\n{inner}\n</svg>\n"
    )


def ensure_static_brand_svgs(static_dir: Path) -> Path:
    """Materialize all 6 scene SVG logos + canonical lockup/favicon kit into `static/brand/`."""
    brand_dir = static_dir / "brand"
    brand_dir.mkdir(parents=True, exist_ok=True)
    files_map: Dict[str, str] = {
        "logo-mark.svg": build_brand_svg(DEFAULT_PRESET_ID, variant="mark"),
        "favicon.svg": build_brand_svg(DEFAULT_PRESET_ID, variant="favicon"),
        "logo-lockup-light.svg": build_brand_svg(DEFAULT_PRESET_ID, variant="lockup_light"),
        "logo-lockup-dark.svg": build_brand_svg(DEFAULT_PRESET_ID, variant="lockup_dark"),
        "logo-mono.svg": build_brand_svg(DEFAULT_PRESET_ID, variant="mono"),
    }
    for p in BRAND_SVG_PRESETS:
        pid = p["id"]
        files_map[f"{pid}.svg"] = build_brand_svg(pid, variant="mark")
    for fname, svg_txt in files_map.items():
        target = brand_dir / fname
        if not target.exists() or target.read_text(encoding="utf-8") != svg_txt:
            target.write_text(svg_txt, encoding="utf-8")
    return brand_dir


def list_brand_logo_presets_public(active_preset_id: str = "") -> List[Dict[str, Any]]:
    eff_id = active_preset_id if active_preset_id in PRESET_BY_ID else DEFAULT_PRESET_ID
    return [
        {
            "id": p["id"],
            "code": p["code"],
            "name": p["name"],
            "en_name": p["en_name"],
            "scene": p["scene"],
            "scene_label": p["scene_label"],
            "tags": p["tags"],
            "desc": p["desc"],
            "theme": p["theme"],
            "url": f"/brand/{p['id']}.svg",
            "is_active": p["id"] == eff_id,
            "download_mark_url": f"/api/public/brand/export-svg?preset={p['id']}&variant=mark&download=1",
            "download_lockup_url": f"/api/public/brand/export-svg?preset={p['id']}&variant=lockup_light&download=1",
        }
        for p in BRAND_SVG_PRESETS
    ]


# ---------------------------------------------------------------------------
# Zero-Dependency ISO/IEC 18004 QR Code SVG Generator (Versions 1..7, Level L)
# Supports URLs up to 154 UTF-8 bytes (multi-block RS interleaving included)
# ---------------------------------------------------------------------------

# Version -> (data_codewords_total, ec_per_block, num_blocks, alignment_centers)
_QR_V_L_BLOCKS: Dict[int, Tuple[int, int, int, List[int]]] = {
    1: (19, 7, 1, []),
    2: (34, 10, 1, [6, 18]),
    3: (55, 15, 1, [6, 22]),
    4: (80, 20, 1, [6, 26]),
    5: (108, 26, 1, [6, 30]),
    6: (136, 18, 2, [6, 34]),
    7: (156, 20, 2, [6, 22, 38]),
}
_FORMAT_BITS_L_MASK0 = 0x77C4
_VERSION7_BITS = 0x07C94


def _gf_tables() -> Tuple[List[int], List[int]]:
    exp = [0] * 512
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


_GF_EXP, _GF_LOG = _gf_tables()


def _gf_mul(a: int, b: int) -> int:
    return 0 if (a == 0 or b == 0) else _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_encode(data: List[int], nsym: int) -> List[int]:
    g = [1]
    for i in range(nsym):
        ng = [0] * (len(g) + 1)
        root = _GF_EXP[i]
        for j, coef in enumerate(g):
            ng[j] ^= coef
            ng[j + 1] ^= _gf_mul(coef, root)
        g = ng
    res = list(data) + [0] * nsym
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(g)):
                res[i + j] ^= _gf_mul(g[j], coef)
    return res[len(data) :]


def build_qr_matrix(text: str) -> List[List[int]]:
    payload = str(text or "").encode("utf-8")[:152]
    n = len(payload)
    ver = 7
    for v in range(1, 8):
        dcw, _ec, _nb, _al = _QR_V_L_BLOCKS[v]
        if n <= dcw - 2:
            ver = v
            break
    data_cw_len, ec_per_blk, num_blks, align_centers = _QR_V_L_BLOCKS[ver]

    bits: List[int] = [0, 1, 0, 0]
    for shift in range(7, -1, -1):
        bits.append((n >> shift) & 1)
    for b in payload:
        for shift in range(7, -1, -1):
            bits.append((b >> shift) & 1)
    for _ in range(min(4, data_cw_len * 8 - len(bits))):
        bits.append(0)
    while len(bits) % 8 != 0:
        bits.append(0)

    data_bytes = [sum(bits[i + k] << (7 - k) for k in range(8)) for i in range(0, len(bits), 8)]
    pad_seq = (0xEC, 0x11)
    idx_p = 0
    while len(data_bytes) < data_cw_len:
        data_bytes.append(pad_seq[idx_p % 2])
        idx_p += 1

    blk_len = data_cw_len // num_blks
    d_blocks = [data_bytes[i * blk_len : (i + 1) * blk_len] for i in range(num_blks)]
    e_blocks = [_rs_encode(b, ec_per_blk) for b in d_blocks]
    interleaved: List[int] = []
    for col_i in range(blk_len):
        for bi in range(num_blks):
            interleaved.append(d_blocks[bi][col_i])
    for col_i in range(ec_per_blk):
        for bi in range(num_blks):
            interleaved.append(e_blocks[bi][col_i])

    stream_bits = [(cw >> s) & 1 for cw in interleaved for s in range(7, -1, -1)]
    size = 17 + 4 * ver
    grid: List[List[int]] = [[0] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def _set_fn(r: int, c: int, val: int) -> None:
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = val
            reserved[r][c] = True

    def _finder(r0: int, c0: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                rr, cc = r0 + dr, c0 + dc
                if 0 <= rr < size and 0 <= cc < size:
                    on = 0 <= dr <= 6 and 0 <= dc <= 6 and (dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4))
                    _set_fn(rr, cc, 1 if on else 0)

    _finder(0, 0)
    _finder(0, size - 7)
    _finder(size - 7, 0)

    for i in range(8, size - 8):
        if not reserved[6][i]:
            _set_fn(6, i, 1 if i % 2 == 0 else 0)
        if not reserved[i][6]:
            _set_fn(i, 6, 1 if i % 2 == 0 else 0)

    if align_centers:
        for ar in align_centers:
            for ac in align_centers:
                if (ar <= 8 and ac <= 8) or (ar <= 8 and ac >= size - 9) or (ar >= size - 9 and ac <= 8):
                    continue
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        _set_fn(ar + dr, ac + dc, 1 if max(abs(dr), abs(dc)) in (0, 2) else 0)

    _set_fn(size - 8, 8, 1)
    for i in range(9):
        reserved[8][i] = True
        reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True

    if ver == 7:
        for i in range(18):
            vb = (_VERSION7_BITS >> i) & 1
            r_v, c_v = i // 3, size - 11 + (i % 3)
            _set_fn(r_v, c_v, vb)
            _set_fn(c_v, r_v, vb)

    bit_i = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    b = stream_bits[bit_i] if bit_i < len(stream_bits) else 0
                    bit_i += 1
                    if (r + c) % 2 == 0:
                        b ^= 1
                    grid[r][c] = b
        upward = not upward
        col -= 2

    f_bits = [(_FORMAT_BITS_L_MASK0 >> (14 - i)) & 1 for i in range(15)]
    pos_tl = [
        (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
        (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8),
    ]
    for idx_b, (rr, cc) in enumerate(pos_tl):
        grid[rr][cc] = f_bits[idx_b]
    for idx_b in range(7):
        grid[size - 1 - idx_b][8] = f_bits[idx_b]
    for idx_b in range(7, 15):
        grid[8][size - 15 + idx_b] = f_bits[idx_b]

    return grid


def render_qr_svg(text: str, pixel_size: int = 240, fg: str = "#0F172A", bg: str = "#FFFFFF") -> str:
    mat = build_qr_matrix(text)
    n = len(mat)
    quiet = 3
    vb = n + quiet * 2
    rects = []
    for r, row in enumerate(mat):
        c = 0
        while c < n:
            if row[c]:
                run = 1
                while c + run < n and row[c + run]:
                    run += 1
                rects.append(f'<rect x="{c + quiet}" y="{r + quiet}" width="{run}" height="1"/>')
                c += run
            else:
                c += 1
    body = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb} {vb}" width="{int(pixel_size)}" height="{int(pixel_size)}" shape-rendering="crispEdges">'
        f'<rect width="{vb}" height="{vb}" rx="2.5" fill="{html.escape(bg, quote=True)}"/>'
        f'<g fill="{html.escape(fg, quote=True)}">{body}</g></svg>'
    )


def _load_pil_cjk_font(px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for fpath, idx in (
        ("/System/Library/Fonts/PingFang.ttc", 0),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
        ("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", 0),
    ):
        try:
            return ImageFont.truetype(fpath, px, index=idx)
        except Exception:
            continue
    return ImageFont.load_default()


def render_wechat_og_card_png(
    community_name: str,
    pass_code: str = "",
    unit_name: str = "",
    is_courier: bool = False,
    free_spots: Optional[int] = None,
) -> bytes:
    """Synthesize a crisp `400x400` square PNG card in RAM for WeChat link forwarding thumbnails (`og:image`)."""
    S = 400
    if is_courier:
        bg_top, bg_bot, accent = (13, 148, 136), (17, 94, 89), (153, 246, 228)
        badge_txt = "骑手极速寻楼卡"
    elif pass_code:
        bg_top, bg_bot, accent = (55, 48, 163), (30, 27, 75), (199, 210, 254)
        badge_txt = "贵宾来访通行证"
    else:
        bg_top, bg_bot, accent = (5, 150, 105), (4, 120, 87), (167, 243, 208)
        badge_txt = "实时公益寻位"

    im = Image.new("RGB", (S, S), bg_top)
    draw = ImageDraw.Draw(im)
    for y in range(S):
        t = y / float(S - 1)
        col = tuple(int(bg_top[i] * (1.0 - t) + bg_bot[i] * t) for i in range(3))
        draw.line([(0, y), (S, y)], fill=col)

    draw.rounded_rectangle([18, 18, S - 18, S - 18], radius=36, outline=(255, 255, 255), width=3)
    f_sm = _load_pil_cjk_font(24)
    f_md = _load_pil_cjk_font(30)
    f_hero = _load_pil_cjk_font(92 if pass_code else 76)

    comm_short = str(community_name or "邻里寻位").split("·")[0].strip()[:10]
    draw.text((42, 46), comm_short, font=f_md, fill=(255, 255, 255))
    draw.text((42, 88), badge_txt, font=f_sm, fill=accent)

    if pass_code:
        draw.rounded_rectangle([40, 142, S - 40, 286], radius=24, fill=(255, 255, 255))
        code_spaced = " ".join(list(str(pass_code)[:4]))
        draw.text((70, 162), code_spaced, font=f_hero, fill=bg_bot)
        sub_line = f"受访：{str(unit_name or '')[:12]}" if unit_name else "凭码或绑牌入园"
        draw.text((42, 314), sub_line, font=f_md, fill=(255, 255, 255))
    else:
        num_txt = f"余 {free_spots}" if free_spots is not None else "语音寻位"
        draw.text((42, 178), num_txt, font=f_hero, fill=(255, 255, 255))
        draw.text((42, 308), "上车即播 · 零原图隐私保护", font=f_sm, fill=accent)

    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def try_handle_public_brand_and_qr_get(
    handler: Any,
    ctx: Any,
    path: str,
    qs: Dict[str, List[str]],
) -> bool:
    """Serve `/brand/<name>.svg`, `/manifest.webmanifest`, `/api/public/brand/*`, `/api/public/qr.svg`, and `/api/public/og-card.png`."""
    if path == "/manifest.webmanifest":
        comm_full = str(ctx.community_name() or "邻里寻位").strip()
        comm_short = re.split(r"[·.．\s]+", comm_full)[0].strip()[:8] or "邻里寻位"
        ws_id = getattr(ctx, "workspace_id", "default")
        start_u = f"/?ws={ws_id}" if ws_id and ws_id != "default" else "/"
        host_h = str(handler.headers.get("X-Forwarded-Host") or handler.headers.get("Host") or "").lower()
        is_voice_host = host_h.startswith("voice.") or ":18791" in host_h
        svg_ic = "/brand/sonic-carplay-wave.svg" if is_voice_host else "/brand/canopy-stall-radar.svg"
        manifest_obj = {
            "name": f"{comm_short} · 智慧寻位与通行",
            "short_name": comm_short,
            "description": f"{comm_full} 实时空车位语音伴航与访客数字通行证",
            "start_url": start_u,
            "display": "standalone",
            "background_color": "#0B0F17",
            "theme_color": "#0A84FF" if is_voice_host else "#059669",
            "lang": "zh-CN",
            "icons": [
                {"src": svg_ic, "sizes": "any", "type": "image/svg+xml", "purpose": "any"},
                {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
                {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
            ],
        }
        raw_m = json.dumps(manifest_obj, ensure_ascii=False).encode("utf-8")
        try:
            handler.send_response(200)
            handler.send_header("Content-Type", "application/manifest+json; charset=utf-8")
            handler.send_header("Content-Length", str(len(raw_m)))
            handler.send_header("Cache-Control", "no-cache")
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(raw_m)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

    if path.startswith("/brand/") and path.endswith(".svg"):
        fname = path[len("/brand/") :].strip("/")
        if "/" in fname or ".." in fname:
            return False
        stem = fname[:-4]
        if stem == "logo-mark":
            svg_txt = build_brand_svg(DEFAULT_PRESET_ID, variant="mark", cn_title=ctx.community_name().split("·")[0].strip())
        elif stem == "favicon":
            svg_txt = build_brand_svg(DEFAULT_PRESET_ID, variant="favicon")
        elif stem == "logo-lockup-light":
            svg_txt = build_brand_svg(DEFAULT_PRESET_ID, variant="lockup_light", cn_title=ctx.community_name().split("·")[0].strip())
        elif stem == "logo-lockup-dark":
            svg_txt = build_brand_svg(DEFAULT_PRESET_ID, variant="lockup_dark", cn_title=ctx.community_name().split("·")[0].strip())
        elif stem == "logo-mono":
            svg_txt = build_brand_svg(DEFAULT_PRESET_ID, variant="mono")
        elif stem in PRESET_BY_ID:
            svg_txt = build_brand_svg(stem, variant="mark")
        else:
            return False
        raw = svg_txt.encode("utf-8")
        try:
            handler.send_response(200)
            handler.send_header("Content-Type", "image/svg+xml; charset=utf-8")
            handler.send_header("Content-Length", str(len(raw)))
            handler.send_header("Cache-Control", "public, max-age=86400")
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

    if path == "/api/public/brand/presets":
        ws_prof = ctx.get_public_workspace_profile(include_templates=False)
        active_pid = str(ws_prof.get("brand_logo_preset") or DEFAULT_PRESET_ID)
        handler._send_json(
            {
                "ok": True,
                "active_preset_id": active_pid if active_pid in PRESET_BY_ID else DEFAULT_PRESET_ID,
                "scene_defaults": SCENE_DEFAULT_PRESET,
                "presets": list_brand_logo_presets_public(active_pid),
            }
        )
        return True

    if path == "/api/public/brand/export-svg":
        pid = str((qs.get("preset") or [DEFAULT_PRESET_ID])[0]).strip()
        var = str((qs.get("variant") or ["mark"])[0]).strip()
        dl = str((qs.get("download") or ["0"])[0]).strip() == "1"
        cn = ctx.community_name().split("·")[0].strip()
        svg_out = build_brand_svg(pid, variant=var, cn_title=cn).encode("utf-8")
        safe_pid = pid if pid in PRESET_BY_ID else DEFAULT_PRESET_ID
        try:
            handler.send_response(200)
            handler.send_header("Content-Type", "image/svg+xml; charset=utf-8")
            if dl:
                handler.send_header("Content-Disposition", f'attachment; filename="{safe_pid}-{var}.svg"')
            handler.send_header("Content-Length", str(len(svg_out)))
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(svg_out)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

    if path == "/api/public/qr.svg":
        txt_q = str((qs.get("text") or qs.get("url") or [""])[0]).strip()
        if not txt_q:
            handler._send_json({"ok": False, "error": "missing text"}, 400)
            return True
        sz_q = max(120, min(600, int((qs.get("size") or ["240"])[0] or 240)))
        svg_qr = render_qr_svg(txt_q, pixel_size=sz_q).encode("utf-8")
        try:
            handler.send_response(200)
            handler.send_header("Content-Type", "image/svg+xml; charset=utf-8")
            handler.send_header("Content-Length", str(len(svg_qr)))
            handler.send_header("Cache-Control", "public, max-age=3600")
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(svg_qr)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

    if path == "/api/public/og-card.png":
        v_tok = str((qs.get("visit") or qs.get("invite_token") or [""])[0]).strip()
        p_code = ""
        u_name = ""
        is_cour = False
        free_n: Optional[int] = None
        if v_tok and hasattr(ctx, "visitor_passes"):
            v_rec = ctx.visitor_passes.get_by_invite_token(v_tok)
            if v_rec:
                p_code = str(v_rec.get("pass_code") or "")
                u_name = str(v_rec.get("unit_name") or "")
                is_cour = bool(v_rec.get("pedestrian_only"))
        else:
            try:
                zs = ctx.recommender.get_zone_summaries()
                free_n = sum(int(z.get("effective_free") or 0) for z in zs)
            except Exception:
                free_n = None
        png_b = render_wechat_og_card_png(
            community_name=ctx.community_name(),
            pass_code=p_code,
            unit_name=u_name,
            is_courier=is_cour,
            free_spots=free_n,
        )
        try:
            handler.send_response(200)
            handler.send_header("Content-Type", "image/png")
            handler.send_header("Content-Length", str(len(png_b)))
            handler.send_header("Cache-Control", "no-cache")
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(png_b)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return True

    return False
