from __future__ import annotations

import hmac
import json
import math
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from app.config import DATA_DIR, config_manager, release_tokens, strict_mode
from app.database import Database

WORKSPACES_DIR = DATA_DIR / "workspaces"
REGISTRY_FILE = WORKSPACES_DIR / "registry.json"

KNOWN_CHINA_CITIES: Tuple[str, ...] = (
    "乌鲁木齐",
    "呼和浩特",
    "石家庄",
    "哈尔滨",
    "秦皇岛",
    "连云港",
    "景德镇",
    "马鞍山",
    "驻马店",
    "三门峡",
    "张家口",
    "葫芦岛",
    "攀枝花",
    "六盘水",
    "北京",
    "上海",
    "天津",
    "重庆",
    "武汉",
    "深圳",
    "广州",
    "成都",
    "杭州",
    "南京",
    "苏州",
    "西安",
    "长沙",
    "郑州",
    "东莞",
    "佛山",
    "宁波",
    "青岛",
    "合肥",
    "无锡",
    "福州",
    "厦门",
    "济南",
    "大连",
    "沈阳",
    "昆明",
    "南昌",
    "南宁",
    "贵阳",
    "太原",
    "长春",
    "海口",
    "三亚",
    "兰州",
    "银川",
    "西宁",
    "拉萨",
    "珠海",
    "中山",
    "惠州",
    "嘉兴",
    "绍兴",
    "温州",
    "金华",
    "常州",
    "南通",
    "徐州",
    "扬州",
    "泉州",
    "烟台",
    "潍坊",
    "临沂",
    "洛阳",
    "宜昌",
    "襄阳",
    "黄石",
    "十堰",
    "荆州",
    "荆门",
    "鄂州",
    "孝感",
    "黄冈",
    "咸宁",
    "随州",
    "恩施",
    "仙桃",
    "潜江",
    "天门",
    "株洲",
    "湘潭",
    "岳阳",
    "衡阳",
    "赣州",
    "九江",
    "桂林",
    "柳州",
    "保定",
    "唐山",
    "芜湖",
)

DISTRICT_TO_CITY_HINTS: Tuple[Tuple[str, str], ...] = (
    ("光谷", "武汉"),
    ("洪山", "武汉"),
    ("武昌", "武汉"),
    ("汉口", "武汉"),
    ("汉阳", "武汉"),
    ("江汉", "武汉"),
    ("江岸", "武汉"),
    ("东湖高新", "武汉"),
    ("东西湖", "武汉"),
    ("江夏", "武汉"),
    ("硚口", "武汉"),
    ("青山", "武汉"),
    ("蔡甸", "武汉"),
    ("黄陂", "武汉"),
    ("新洲", "武汉"),
    ("南山区", "深圳"),
    ("福田区", "深圳"),
    ("罗湖区", "深圳"),
    ("宝安区", "深圳"),
    ("龙岗区", "深圳"),
    ("龙华区", "深圳"),
    ("前海", "深圳"),
    ("渝中", "重庆"),
    ("江北区", "重庆"),
    ("渝北", "重庆"),
    ("沙坪坝", "重庆"),
    ("九龙坡", "重庆"),
    ("南岸区", "重庆"),
    ("解放碑", "重庆"),
    ("观音桥", "重庆"),
    ("浦东", "上海"),
    ("徐汇", "上海"),
    ("静安", "上海"),
    ("黄浦", "上海"),
    ("闵行", "上海"),
    ("陆家嘴", "上海"),
    ("天河区", "广州"),
    ("越秀区", "广州"),
    ("海珠区", "广州"),
    ("番禺区", "广州"),
    ("珠江新城", "广州"),
    ("海淀", "北京"),
    ("朝阳区", "北京"),
    ("东城区", "北京"),
    ("西城区", "北京"),
    ("丰台区", "北京"),
    ("西湖区", "杭州"),
    ("余杭", "杭州"),
    ("滨江区", "杭州"),
    ("萧山", "杭州"),
    ("武侯", "成都"),
    ("锦江区", "成都"),
    ("天府新区", "成都"),
)

CITY_CENTERS_LATLON: Tuple[Tuple[str, float, float], ...] = (
    ("武汉", 30.5928, 114.3055),
    ("深圳", 22.5431, 114.0579),
    ("广州", 23.1291, 113.2644),
    ("重庆", 29.5630, 106.5516),
    ("上海", 31.2304, 121.4737),
    ("北京", 39.9042, 116.4074),
    ("天津", 39.3434, 117.3616),
    ("成都", 30.5728, 104.0668),
    ("杭州", 30.2741, 120.1551),
    ("南京", 32.0603, 118.7969),
    ("苏州", 31.2989, 120.5853),
    ("西安", 34.3416, 108.9398),
    ("长沙", 28.2282, 112.9388),
    ("郑州", 34.7466, 113.6253),
    ("东莞", 23.0207, 113.7518),
    ("佛山", 23.0215, 113.1214),
    ("宁波", 29.8683, 121.5440),
    ("青岛", 36.0671, 120.3826),
    ("合肥", 31.8206, 117.2272),
    ("无锡", 31.4912, 120.3119),
    ("福州", 26.0745, 119.2965),
    ("厦门", 24.4798, 118.0894),
    ("济南", 36.6512, 117.1201),
    ("大连", 38.9140, 121.6147),
    ("沈阳", 41.8057, 123.4315),
    ("昆明", 24.8801, 102.8329),
    ("南昌", 28.6820, 115.8579),
    ("南宁", 22.8170, 108.3665),
    ("贵阳", 26.6470, 106.6302),
    ("宜昌", 30.6920, 111.2865),
    ("襄阳", 32.0090, 112.1224),
    ("珠海", 22.2710, 113.5767),
    ("惠州", 23.1115, 114.4162),
    ("中山", 22.5176, 113.3928),
)

PLATE_PREFIX_TO_CITY: Dict[str, str] = {
    "鄂A": "武汉",
    "鄂W": "武汉",
    "鄂B": "黄石",
    "鄂C": "十堰",
    "鄂D": "荆州",
    "鄂E": "宜昌",
    "鄂F": "襄阳",
    "鄂G": "鄂州",
    "鄂H": "荆门",
    "鄂J": "黄冈",
    "鄂K": "孝感",
    "鄂L": "咸宁",
    "鄂M": "仙桃",
    "鄂N": "潜江",
    "鄂Q": "恩施",
    "鄂R": "天门",
    "鄂S": "随州",
    "粤A": "广州",
    "粤B": "深圳",
    "粤C": "珠海",
    "粤E": "佛山",
    "粤L": "惠州",
    "粤S": "东莞",
    "粤T": "中山",
    "浙A": "杭州",
    "浙B": "宁波",
    "浙C": "温州",
    "浙D": "绍兴",
    "浙F": "嘉兴",
    "浙G": "金华",
    "苏A": "南京",
    "苏B": "无锡",
    "苏C": "徐州",
    "苏D": "常州",
    "苏E": "苏州",
    "苏U": "苏州",
    "苏F": "南通",
    "苏K": "扬州",
    "川A": "成都",
    "川G": "成都",
    "陕A": "西安",
    "湘A": "长沙",
    "湘B": "株洲",
    "湘C": "湘潭",
    "湘D": "衡阳",
    "湘F": "岳阳",
    "豫A": "郑州",
    "豫C": "洛阳",
    "鲁A": "济南",
    "鲁B": "青岛",
    "鲁U": "青岛",
    "鲁F": "烟台",
    "鲁G": "潍坊",
    "鲁Q": "临沂",
    "皖A": "合肥",
    "皖B": "芜湖",
    "闽A": "福州",
    "闽C": "泉州",
    "闽D": "厦门",
    "赣A": "南昌",
    "赣B": "赣州",
    "赣G": "九江",
    "辽A": "沈阳",
    "辽B": "大连",
    "吉A": "长春",
    "黑A": "哈尔滨",
    "云A": "昆明",
    "贵A": "贵阳",
    "桂A": "南宁",
    "桂B": "柳州",
    "桂C": "桂林",
    "琼A": "海口",
    "琼B": "三亚",
    "冀A": "石家庄",
    "冀B": "唐山",
    "冀F": "保定",
    "晋A": "太原",
    "甘A": "兰州",
    "新A": "乌鲁木齐",
    "宁A": "银川",
    "青A": "西宁",
    "蒙A": "呼和浩特",
    "藏A": "拉萨",
}

MUNICIPALITY_PLATE_TO_CITY: Dict[str, str] = {
    "京": "北京",
    "沪": "上海",
    "津": "天津",
    "渝": "重庆",
}


def normalize_city_name(raw_city: Any) -> str:
    s = re.sub(r"\s+", "", str(raw_city or "")).strip()
    if not s or s == "全国":
        return ""
    if len(s) >= 3 and s.endswith("市"):
        s = s[:-1]
    return s


def extract_city_from_text(text: Any) -> str:
    s = str(text or "").strip()
    if not s:
        return ""
    for c in KNOWN_CHINA_CITIES:
        if c in s:
            return c
    for kw, c in DISTRICT_TO_CITY_HINTS:
        if kw in s:
            return c
    return ""


def is_valid_geo_coord(lat: Any, lon: Any) -> bool:
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(lat_f) and math.isfinite(lon_f)):
        return False
    if abs(lat_f) < 0.1 and abs(lon_f) < 0.1:
        return False
    return -90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0


def infer_city_from_coords(lat: Any, lon: Any, max_km: float = 95.0) -> str:
    if not is_valid_geo_coord(lat, lon):
        return ""
    lat_f = float(lat)
    lon_f = float(lon)
    best_city = ""
    best_km = max_km
    for c_name, c_lat, c_lon in CITY_CENTERS_LATLON:
        d_lat = math.radians(c_lat - lat_f)
        d_lon = math.radians(c_lon - lon_f)
        a = (
            math.sin(d_lat / 2.0) ** 2
            + math.cos(math.radians(lat_f)) * math.cos(math.radians(c_lat)) * math.sin(d_lon / 2.0) ** 2
        )
        km = 6371.0 * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
        if km < best_km:
            best_km = km
            best_city = c_name
    return best_city


def infer_city_from_plate_prefix(plate_text: Any) -> str:
    s = re.sub(r"[\s·•.\-_*]+", "", str(plate_text or "")).upper()
    if not s:
        return ""
    if s[0] in MUNICIPALITY_PLATE_TO_CITY:
        return MUNICIPALITY_PLATE_TO_CITY[s[0]]
    if len(s) >= 2:
        return PLATE_PREFIX_TO_CITY.get(s[:2], "")
    return ""


def resolve_workspace_city(prof: Dict[str, Any], db: Any = None, workspace_id: str = "default") -> str:
    explicit_c = normalize_city_name(prof.get("arrival_city"))
    if explicit_c:
        return explicit_c

    for txt_field in ("arrival_place", "name", "short_name"):
        found_txt = extract_city_from_text(prof.get(txt_field))
        if found_txt:
            return found_txt

    found_coord = infer_city_from_coords(prof.get("arrival_lat"), prof.get("arrival_lon"))
    if found_coord:
        return found_coord

    if db is not None:
        try:
            smap = db.get_site_map(include_backdrop=False)
            for g in (smap.get("gates") or []):
                g_city = infer_city_from_coords(g.get("lat"), g.get("lon"))
                if g_city:
                    return g_city
        except Exception:
            pass
        try:
            conn = getattr(db, "_conn", None)
            lock = getattr(db, "_lock", None)
            if conn is not None and lock is not None:
                with lock:
                    rows = conn.execute(
                        "SELECT plate_masked FROM owner_roster WHERE workspace_id = ? AND plate_masked != '' LIMIT 200",
                        (str(workspace_id or "default"),),
                    ).fetchall()
                counts: Counter[str] = Counter()
                for r in rows:
                    pm = r[0] if not isinstance(r, dict) else r.get("plate_masked")
                    rc = infer_city_from_plate_prefix(pm)
                    if rc:
                        counts[rc] += 1
                if counts:
                    return counts.most_common(1)[0][0]
        except Exception:
            pass

    cfg_city = normalize_city_name(config_manager.get().get("voice_gateway", {}).get("arrival_city"))
    return cfg_city or "武汉"

SCENE_PRESETS: Dict[str, Dict[str, Any]] = {
    "community": {
        "label": "🏘️ 住宅小区",
        "role_title": "业主",
        "dest_label": "单元门",
        "greeting_template": (
            "尊贵的{site_name}{role_title}，欢迎回家！目前小区剩余停车位 {total_free} 个，"
            "优先为您推荐 {primary_zone}，当前剩余 {primary_free} 个停车位，"
            "步行到您单元门 {walk_m} 米{compact_note}。{handling_note}{backup_clause}"
        ),
        "full_template": (
            "尊贵的{site_name}{role_title}，欢迎回家！目前小区监测车位已停满，建议您前往周边备选停车场。"
        ),
        "starter_units": [
            ("1-1", "1号楼1单元", "south", 32.0, 68.0),
            ("2-1", "2号楼1单元", "south", 66.0, 68.0),
        ],
        "starter_zone": ("Z_MAIN", "主干道地面停车带", "小区内部主干道地面车位"),
    },
    "office": {
        "label": "🏢 办公园区",
        "role_title": "同仁与访客",
        "dest_label": "楼座大堂",
        "greeting_template": (
            "欢迎莅临{site_name}！目前园区剩余停车位 {total_free} 个，"
            "优先为您推荐 {primary_zone}，当前剩余 {primary_free} 个停车位，"
            "步行到{unit_name} {walk_m} 米{compact_note}。{handling_note}{backup_clause}"
        ),
        "full_template": (
            "欢迎莅临{site_name}！目前园区车位已停满，请前往访客备选停车区。"
        ),
        "starter_units": [
            ("A-1", "A座办公大堂", "south", 34.0, 64.0),
            ("B-1", "B座研发大堂", "east", 68.0, 48.0),
        ],
        "starter_zone": ("Z_OFFICE_A", "A座地面访客停车区", "靠近A座大堂地面标准位"),
    },
    "hospital": {
        "label": "🏥 医院院区",
        "role_title": "患者及家属",
        "dest_label": "门诊/住院楼",
        "greeting_template": (
            "欢迎来到{site_name}，祝您安康！目前院区剩余停车位 {total_free} 个，"
            "优先为您推荐 {primary_zone}，当前剩余 {primary_free} 个停车位，"
            "步行到{unit_name} {walk_m} 米{compact_note}。{handling_note}{backup_clause}"
        ),
        "full_template": (
            "{site_name}提示您：目前院内车位已满，即停即走通道正常开放，长时间停放请前往周边车场。"
        ),
        "starter_units": [
            ("1-1", "门诊医技楼大厅", "south", 36.0, 66.0),
            ("2-1", "住院部1号楼入口", "east", 68.0, 42.0),
        ],
        "starter_zone": ("Z_CLINIC", "门诊楼前地面停车区", "靠近门诊大厅无障碍通道"),
    },
    "school": {
        "label": "🏫 学校园区",
        "role_title": "家长与师生",
        "dest_label": "校门/教学楼",
        "greeting_template": (
            "欢迎来到{site_name}！目前校区剩余停车位 {total_free} 个，"
            "优先为您推荐 {primary_zone}，当前剩余 {primary_free} 个停车位，"
            "步行到{unit_name} {walk_m} 米{compact_note}。{handling_note}{backup_clause}"
        ),
        "full_template": (
            "{site_name}提示您：目前校区车位已满，接送车辆请沿外侧通道即停即走。"
        ),
        "starter_units": [
            ("1-1", "东校门接送等候区", "east", 74.0, 52.0),
            ("2-1", "综合行政楼入口", "south", 42.0, 66.0),
        ],
        "starter_zone": ("Z_CAMPUS_EAST", "东门访客与接送停车带", "学校东门外侧缓冲停车带"),
    },
    "venue": {
        "label": "🏛️ 场馆景区",
        "role_title": "贵宾与游客",
        "dest_label": "场馆检票口",
        "greeting_template": (
            "尊贵的{site_name}{role_title}，欢迎光临！目前场馆剩余停车位 {total_free} 个，"
            "优先为您推荐 {primary_zone}，当前剩余 {primary_free} 个停车位，"
            "步行到{unit_name} {walk_m} 米{compact_note}。{handling_note}{backup_clause}"
        ),
        "full_template": (
            "欢迎光临{site_name}！目前主场馆车位已满，请前往应急生态停车场。"
        ),
        "starter_units": [
            ("1-1", "1号主展馆检票口", "south", 38.0, 64.0),
            ("2-1", "2号会议中心入口", "east", 70.0, 48.0),
        ],
        "starter_zone": ("Z_VENUE_P1", "P1贵宾地面停车场", "距离1号主展馆最近地面车位"),
    },
}

BROADCAST_STYLE_TEMPLATES: Dict[str, Dict[str, str]] = {
    "vip_community": {
        "label": "尊享业主欢迎版（默认）",
        "greeting_template": SCENE_PRESETS["community"]["greeting_template"],
        "full_template": SCENE_PRESETS["community"]["full_template"],
    },
    "office_welcome": {
        "label": "商务办公园区版",
        "greeting_template": SCENE_PRESETS["office"]["greeting_template"],
        "full_template": SCENE_PRESETS["office"]["full_template"],
    },
    "classic": {
        "label": "经典亲切回家版",
        "greeting_template": (
            "欢迎回家！目前小区剩余停车位 {total_free} 个，优先为您推荐 {primary_zone}，"
            "当前剩余 {primary_free} 个停车位，步行到您单元门 {walk_m} 米{compact_note}。"
            "{handling_note}{backup_clause}"
        ),
        "full_template": "抱歉，目前小区地面车位已停满，建议前往周边备选停车场。",
    },
    "concise": {
        "label": "极简老司机速报版",
        "greeting_template": (
            "目前剩余 {total_free} 个停车位，优先推荐 {primary_zone}，"
            "当前剩余 {primary_free} 个停车位，步行到您单元门 {walk_m} 米{compact_note}。{handling_note}{backup_clause}"
        ),
        "full_template": "{site_name}车位已满，请前往周边备选停车场。",
    },
}


def extract_short_site_name(full_name: str) -> str:
    raw = str(full_name or "").strip()
    if not raw:
        return "本小区"
    part = re.split(r"\s*[·.．｜|—\-]\s*", raw)[0].strip()
    return part or raw


def sanitize_workspace_slug(raw_slug: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(raw_slug or "").strip().lower()).strip("-_")
    if not s:
        return ""
    return s[:40]


class _SafeFormatDict(dict):
    def __missing__(self, key: str) -> str:
        return ""


def render_workspace_broadcast_text(
    profile: Optional[Dict[str, Any]],
    *,
    has_recommendation: bool,
    total_free: int,
    total_raw_free: int,
    total_spots: int,
    unit_name: str,
    unit_id: str,
    primary: Optional[Dict[str, Any]] = None,
    backup: Optional[Dict[str, Any]] = None,
    compact_note: str = "",
    handling_note: str = "",
) -> str:
    prof = profile or {}
    cfg_comm_name = str(config_manager.get().get("community_name") or "邻里停")
    full_name = str(prof.get("name") or cfg_comm_name).strip()
    short_name = str(prof.get("short_name") or "").strip() or extract_short_site_name(full_name)
    scene_type = str(prof.get("scene_type") or "community").strip().lower()
    preset = SCENE_PRESETS.get(scene_type, SCENE_PRESETS["community"])
    role_title = str(prof.get("role_title") or preset["role_title"]).strip()

    if not has_recommendation or not primary:
        if total_raw_free > 0:
            return (
                f"{short_name}仅剩的 {total_raw_free} 个空位当前均有前车正在驶往，"
                "建议在主干道临时等候或前往备选停车区。"
            )
        full_tpl = str(prof.get("full_template") or preset["full_template"]).strip()
        vars_full = _SafeFormatDict(
            site_name=short_name,
            community_name=full_name,
            role_title=role_title,
            total_free=total_free,
            total_spots=total_spots,
            unit_name=unit_name,
            unit_id=unit_id,
        )
        try:
            rendered = full_tpl.format_map(vars_full).strip()
            if rendered:
                return rendered
        except Exception:
            pass
        return f"抱歉，当前{short_name}地面监测车位已全部停满，建议直接前往周边备选停车场。"

    backup_clause = ""
    b_zone = ""
    b_free = 0
    b_walk = 0
    if backup:
        b_zone = str(backup.get("zone_name") or "")
        b_free = int(backup.get("effective_free") or 0)
        b_walk = int(backup.get("walk_meters") or 0)
        backup_clause = f"备选 {b_zone}，剩余 {b_free} 个，步行 {b_walk} 米。"

    tpl = str(prof.get("greeting_template") or preset["greeting_template"]).strip()
    vars_ok = _SafeFormatDict(
        site_name=short_name,
        community_name=full_name,
        role_title=role_title,
        total_free=total_free,
        total_spots=total_spots,
        unit_name=unit_name,
        unit_id=unit_id,
        primary_zone=primary.get("zone_name", ""),
        primary_free=primary.get("effective_free", 0),
        walk_m=primary.get("walk_meters", 0),
        compact_note=compact_note,
        handling_note=handling_note,
        backup_clause=backup_clause,
        backup_zone=b_zone,
        backup_free=b_free,
        backup_walk_m=b_walk,
    )
    try:
        rendered_ok = tpl.format_map(vars_ok).strip()
        if rendered_ok:
            return rendered_ok
    except Exception:
        pass
    return (
        f"尊贵的{short_name}{role_title}，欢迎回家！目前小区剩余停车位 {total_free} 个，"
        f"优先为您推荐 {primary['zone_name']}，当前剩余 {primary['effective_free']} 个停车位，"
        f"步行到您单元门 {primary['walk_meters']} 米{compact_note}。"
        f"{handling_note}{backup_clause}"
    )


_GREETING_LEAD_RE = re.compile(
    r"^(?:"
    r"(?:尊贵的[^！!。，,]+[，,]?\s*)?(?:欢迎(?:回家|光临|莅临|来到)[^！!。]*[！!。]\s*)"
    r"|(?:早安|午安|晚安|您好)[！!，,。]\s*"
    r")+",
)


def strip_greeting_for_repeat(single_text: str) -> str:
    """
    Strip leading welcome/greeting salutations so a 2nd spoken pass only
    repeats the concrete parking guidance without repeating '欢迎回家' etc.
    """
    clean = str(single_text or "").strip()
    if not clean:
        return ""
    stripped = _GREETING_LEAD_RE.sub("", clean, count=1).strip()
    return stripped or clean


def render_workspace_repeat_core_text(
    profile: Optional[Dict[str, Any]],
    *,
    has_recommendation: bool,
    total_raw_free: int,
    unit_name: str,
    primary: Optional[Dict[str, Any]] = None,
    backup: Optional[Dict[str, Any]] = None,
    compact_note: str = "",
) -> str:
    """
    Build a concise, natural 2nd-pass speech string without greeting/salutation:
    '优先推荐 XX停车带，剩余 X 个停车位，备选 YY停车带，剩余 Y 个。'
    """
    prof = profile or {}
    cfg_comm_name = str(config_manager.get().get("community_name") or "邻里停")
    full_name = str(prof.get("name") or cfg_comm_name).strip()
    short_name = str(prof.get("short_name") or "").strip() or extract_short_site_name(full_name)

    if not has_recommendation or not primary:
        if total_raw_free > 0:
            return f"剩余 {total_raw_free} 个车位均有前车正在驶往，建议稍候或前往备选区。"
        return f"目前{short_name}车位已停满，建议前往周边备选停车场。"

    p_zone = str(primary.get("zone_name") or "")
    p_free = int(primary.get("effective_free") or 0)
    if backup and str(backup.get("zone_name") or ""):
        return f"优先推荐 {p_zone}，剩余 {p_free} 个停车位，备选 {backup['zone_name']}，剩余 {int(backup.get('effective_free') or 0)} 个。"
    return f"优先推荐 {p_zone}，剩余 {p_free} 个停车位。"


def render_workspace_display_card_text(
    profile: Optional[Dict[str, Any]],
    *,
    has_recommendation: bool,
    total_free: int,
    total_raw_free: int,
    unit_name: str,
    primary: Optional[Dict[str, Any]] = None,
    backup: Optional[Dict[str, Any]] = None,
    handling_note: str = "",
) -> str:
    """
    Build a clean, single-copy visual popup summary (NEVER duplicated even when repeat=2).
    """
    prof = profile or {}
    cfg_comm_name = str(config_manager.get().get("community_name") or "邻里停")
    full_name = str(prof.get("name") or cfg_comm_name).strip()
    short_name = str(prof.get("short_name") or "").strip() or extract_short_site_name(full_name)

    if not has_recommendation or not primary:
        if total_raw_free > 0:
            return f"📍 {short_name} · {unit_name}\n剩余 {total_raw_free} 位均有前车驶往，请稍候或转备选区"
        return f"📍 {short_name} · {unit_name}\n院内监测车位已停满，请前往周边备选车场"

    p_zone = str(primary.get("zone_name") or "")
    p_free = int(primary.get("effective_free") or 0)
    p_walk = int(primary.get("walk_meters") or 0)
    lines = [
        f"📍 {short_name} · {unit_name}（总余 {total_free} 位）",
        f"推荐：{p_zone}（余 {p_free} 位 · 步行 {p_walk}m）",
    ]
    if backup and str(backup.get("zone_name") or ""):
        lines.append(
            f"备选：{backup['zone_name']}（余 {int(backup.get('effective_free') or 0)} 位 · 步行 {int(backup.get('walk_meters') or 0)}m）"
        )
    if handling_note:
        lines.append(handling_note.rstrip("。"))
    return "\n".join(lines)


class WorkspaceNotFound(ValueError):
    """A named site must never silently resolve to the root site's data."""


class WorkspaceRequestMixin:
    def handle_one_request(self):
        try:
            super().handle_one_request()
        except WorkspaceNotFound:
            self.close_connection = True
            self._send_json({"ok": False, "error": "工作区不存在"}, 404)


class WorkspaceRegistry:
    """
    Multi-site / Multi-community Workspace Registry.
    - `default` workspace seamlessly wraps the root `ParkingAppContext` (`data/parking.db`).
    - Additional workspaces live in `data/workspaces/<workspace_id>/parking.db` with full
      isolation of floor-plan site maps, units, zones, cameras, custom greeting templates,
      and viewer/admin identity passcodes.
    """

    def __init__(
        self,
        root_ctx: Any,
        context_factory: Callable[..., Any],
        workspaces_dir: Optional[Path] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._root_ctx = root_ctx
        self._context_factory = context_factory
        self._base_dir = workspaces_dir or WORKSPACES_DIR
        self._registry_path = self._base_dir / "registry.json"
        self._profiles: Dict[str, Dict[str, Any]] = {}
        self._contexts: Dict[str, Any] = {"default": root_ctx}
        self._load_or_init()

    def _default_profile_template(self) -> Dict[str, Any]:
        cfg = config_manager.get()
        vg = cfg.get("voice_gateway", {})
        comm_name = str(cfg.get("community_name") or "邻里停").strip()
        return {
            "workspace_id": "default",
            "name": comm_name,
            "short_name": extract_short_site_name(comm_name),
            "scene_type": "community",
            "role_title": "业主",
            "greeting_template": SCENE_PRESETS["community"]["greeting_template"],
            "full_template": SCENE_PRESETS["community"]["full_template"],
            "preferred_voice_lang": "",
            "arrival_city": normalize_city_name(vg.get("arrival_city")),
            "arrival_place": str(vg.get("arrival_place") or ""),
            "arrival_radius_m": int(vg.get("arrival_radius_m") or 200),
            "access_token": "" if strict_mode() else str(vg.get("access_token") or ""),
            "admin_token": "",
            "default_unit_id": str(vg.get("default_unit_id") or "8-1"),
            "created_at": time.time(),
            "updated_at": time.time(),
        }

    def _load_or_init(self) -> None:
        with self._lock:
            self._base_dir.mkdir(parents=True, exist_ok=True)
            def_prof = self._default_profile_template()
            loaded: Dict[str, Dict[str, Any]] = {}
            if self._registry_path.is_file():
                try:
                    raw = json.loads(self._registry_path.read_text(encoding="utf-8"))
                    for wid, profile in raw["workspaces"].items():
                        if not isinstance(profile, dict) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", wid):
                            raise ValueError("invalid workspace entry")
                        loaded[wid] = {**profile, "workspace_id": wid}
                except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
                    # Never overwrite a corrupt registry with an empty default site.
                    raise RuntimeError("工作区注册表读取失败，请检查或从备份恢复") from exc
            if "default" in loaded:
                merged_def = {**def_prof, **loaded["default"], "workspace_id": "default"}
                # Keep default workspace name synced with runtime_config community_name if not explicitly diverged
                cfg_name = str(config_manager.get().get("community_name") or "").strip()
                if cfg_name and merged_def.get("name") != cfg_name:
                    merged_def["name"] = cfg_name
                    if not loaded["default"].get("custom_short_name"):
                        merged_def["short_name"] = extract_short_site_name(cfg_name)
                loaded["default"] = merged_def
            else:
                loaded["default"] = def_prof
            if strict_mode():
                loaded["default"]["access_token"] = ""
                self._check_release_profiles(loaded)
            if self._registry_path.exists():
                self._profiles = loaded
            else:
                self._save_locked(loaded)
            self._root_ctx.workspace_id = "default"
            self._root_ctx.workspace_registry = self

    @staticmethod
    def _check_release_profiles(profiles: Dict[str, Dict[str, Any]]) -> None:
        admin, viewer = release_tokens()
        used = {admin, viewer}
        for wid, profile in profiles.items():
            if profile.get("demo_mode"):
                raise ValueError(f"正式环境不能启用演示工作区：{wid}")
            for role in ("access_token", "admin_token", "patrol_token"):
                value = str(profile.get(role) or "").strip()
                if role == "access_token" and wid == "default":
                    continue  # The default viewer is managed by the release environment.
                if not value and role != "access_token":
                    continue
                if len(value) < 16 or value in used:
                    raise ValueError(f"工作区 {wid} 需要独立口令（{role}，至少 16 个字符且不可复用）")
                used.add(value)

    def _save_locked(self, profiles: Dict[str, Dict[str, Any]]) -> None:
        # Publish the in-memory snapshot only after a successful atomic replacement.
        if strict_mode():
            self._check_release_profiles(profiles)
        payload = {"version": 1, "workspaces": profiles}
        with tempfile.NamedTemporaryFile(dir=self._base_dir, mode="w", encoding="utf-8", delete=False) as out:
            tmp = Path(out.name)
            try:
                json.dump(payload, out, ensure_ascii=False, indent=2)
                out.flush()
                os.fsync(out.fileno())
            except Exception:
                tmp.unlink(missing_ok=True)
                raise
        try:
            os.replace(tmp, self._registry_path)
            self._profiles = profiles
        finally:
            tmp.unlink(missing_ok=True)

    @staticmethod
    def _mask_secret(sec: str) -> str:
        s = str(sec or "")
        if not s:
            return ""
        return (s[:2] + "****" + s[-2:]) if len(s) > 4 else "****"

    def serialize_public_profile(self, ws_id: str, include_templates: bool = True) -> Dict[str, Any]:
        with self._lock:
            prof = self._profiles.get(ws_id) or self._profiles["default"]
            scene_type = str(prof.get("scene_type") or "community")
            preset = SCENE_PRESETS.get(scene_type, SCENE_PRESETS["community"])
            raw_tok = str(prof.get("access_token") or "").strip()
            if ws_id == "default" and not raw_tok:
                raw_tok = str(config_manager.get().get("voice_gateway", {}).get("access_token") or "").strip()
            raw_adm = str(prof.get("admin_token") or "").strip()
            ws_ctx = self._contexts.get(prof["workspace_id"])
            ws_db = getattr(ws_ctx, "db", None) if ws_ctx is not None else None
            has_valid_coords = is_valid_geo_coord(prof.get("arrival_lat"), prof.get("arrival_lon"))
            out: Dict[str, Any] = {
                "workspace_id": prof["workspace_id"],
                "name": prof.get("name") or "邻里公益寻位",
                "short_name": prof.get("short_name") or extract_short_site_name(prof.get("name") or ""),
                "scene_type": scene_type,
                "scene_label": preset["label"],
                "dest_label": preset["dest_label"],
                "role_title": prof.get("role_title") or preset["role_title"],
                "preferred_voice_lang": prof.get("preferred_voice_lang") or "",
                "brand_logo_preset": prof.get("brand_logo_preset") or "",
                "arrival_city": resolve_workspace_city(prof, db=ws_db, workspace_id=prof["workspace_id"]),
                "arrival_city_configured": normalize_city_name(prof.get("arrival_city")),
                "arrival_place": prof.get("arrival_place") or "",
                "arrival_radius_m": int(prof.get("arrival_radius_m") or 250),
                "arrival_lat": float(prof["arrival_lat"]) if has_valid_coords else None,
                "arrival_lon": float(prof["arrival_lon"]) if has_valid_coords else None,
                "default_unit_id": prof.get("default_unit_id") or "",
                "demo_mode": bool(ws_db.demo_mode if ws_db is not None else prof.get("demo_mode")),
                "has_access_token": bool(raw_tok),
                "access_token_masked": self._mask_secret(raw_tok),
                "has_admin_token": bool(raw_adm),
                "admin_token_masked": self._mask_secret(raw_adm),
                "has_patrol_token": bool(prof.get("patrol_token")),
                "patrol_token_masked": self._mask_secret(str(prof.get("patrol_token") or "")),
                "is_default": prof["workspace_id"] == "default",
            }
            if include_templates:
                out["greeting_template"] = prof.get("greeting_template") or preset["greeting_template"]
                out["full_template"] = prof.get("full_template") or preset["full_template"]
            return out

    def get_raw_profile(self, ws_id: str) -> Dict[str, Any]:
        with self._lock:
            prof = dict(self._profiles.get(ws_id) or self._profiles["default"])
            if prof["workspace_id"] == "default":
                cfg = config_manager.get()
                vg = cfg.get("voice_gateway", {})
                if cfg.get("community_name"):
                    prof["name"] = cfg["community_name"]
                if "access_token" in vg:
                    prof["access_token"] = str(vg.get("access_token") or "")
                if vg.get("arrival_city") and not prof.get("arrival_city"):
                    prof["arrival_city"] = normalize_city_name(vg["arrival_city"])
                if vg.get("arrival_place") and not prof.get("arrival_place"):
                    prof["arrival_place"] = vg["arrival_place"]
                if vg.get("default_unit_id") and not prof.get("default_unit_id"):
                    prof["default_unit_id"] = vg["default_unit_id"]
            return prof

    def list_workspaces(self, scoped_admin_ws: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            ids = list(self._profiles.keys())
        if scoped_admin_ws and scoped_admin_ws in self._profiles:
            ids = [scoped_admin_ws]
        items: List[Dict[str, Any]] = []
        for wid in ids:
            pub = self.serialize_public_profile(wid, include_templates=True)
            ctx = self.get_context(wid)
            zones = ctx.recommender.get_zone_summaries()
            pub["total_capacity"] = sum(int(z.get("total_capacity") or 0) for z in zones)
            pub["total_effective_free"] = sum(int(z.get("effective_free") or 0) for z in zones)
            pub["units_count"] = len(ctx.db.list_units())
            pub["cameras_count"] = len(ctx.db.list_cameras())
            items.append(pub)
        return items

    def exists(self, ws_id: str) -> bool:
        with self._lock:
            return ws_id in self._profiles

    def get_context(self, ws_id: Optional[str] = None) -> Any:
        target = str(ws_id or "default").strip() or "default"
        with self._lock:
            if target not in self._profiles:
                raise WorkspaceNotFound("工作区不存在")
            if target in self._contexts:
                return self._contexts[target]
            db_file = self._base_dir / target / "parking.db"
            if not db_file.is_file() or not db_file.stat().st_size:
                raise RuntimeError(f"工作区 {target} 缺少数据文件，请检查挂载或恢复备份")
            ws_db = Database(str(db_file), seed_default=self._profiles[target].get("demo_mode") is True)
            new_ctx = self._context_factory(
                database=ws_db,
                workspace_id=target,
                workspace_registry=self,
            )
            if self._root_ctx.camera_ingestor.is_running:
                new_ctx.start_camera_ingestor()
                new_ctx.start_calib_scheduler()
            self._contexts[target] = new_ctx
            return new_ctx

    def verify_viewer_token(self, ws_id: str, provided_token: str) -> bool:
        prof = self.get_raw_profile(ws_id)
        expected = str(prof.get("access_token") or "").strip()
        if not expected:
            return True
        cand = str(provided_token or "").strip()
        if not cand:
            return False
        return hmac.compare_digest(expected.encode("utf-8"), cand.encode("utf-8"))

    def verify_admin_token(self, ws_id: str, provided_admin_token: str) -> bool:
        prof = self.get_raw_profile(ws_id)
        ws_expected = str(prof.get("admin_token") or "").strip()
        global_expected = str(config_manager.get().get("admin_token") or "").strip()
        if not ws_expected and not global_expected:
            return True
        cand = str(provided_admin_token or "").strip()
        if not cand:
            return False
        if global_expected and hmac.compare_digest(global_expected.encode("utf-8"), cand.encode("utf-8")):
            return True
        if ws_expected and hmac.compare_digest(ws_expected.encode("utf-8"), cand.encode("utf-8")):
            return True
        return False

    def verify_global_admin_token(self, provided_admin_token: str) -> bool:
        """Verify platform super-admin token. Never allows a sub-workspace or default property token to escalate when global token is set."""
        global_expected = str(config_manager.get().get("admin_token") or "").strip()
        if global_expected:
            cand = str(provided_admin_token or "").strip()
            return bool(cand) and hmac.compare_digest(global_expected.encode("utf-8"), cand.encode("utf-8"))
        default_expected = str(self.get_raw_profile("default").get("admin_token") or "").strip()
        if not default_expected:
            return True
        cand = str(provided_admin_token or "").strip()
        return bool(cand) and hmac.compare_digest(default_expected.encode("utf-8"), cand.encode("utf-8"))

    def verify_patrol_token(self, ws_id: str, provided_token: str) -> bool:
        """Verify guard patrol token (or workspace/global admin token) for `/patrol` ticket & emergency notice ops."""
        if self.verify_admin_token(ws_id, provided_token):
            cand = str(provided_token or "").strip()
            prof = self.get_raw_profile(ws_id)
            if cand or (not prof.get("patrol_token") and not prof.get("admin_token") and not config_manager.get().get("admin_token")):
                return True
        prof = self.get_raw_profile(ws_id)
        pat_expected = str(prof.get("patrol_token") or "").strip()
        if not pat_expected:
            return self.verify_admin_token(ws_id, provided_token)
        cand = str(provided_token or "").strip()
        return bool(cand) and hmac.compare_digest(pat_expected.encode("utf-8"), cand.encode("utf-8"))

    def create_workspace(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        raw_id = str(payload.get("workspace_id") or payload.get("slug") or "").strip()
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValueError("请输入工作空间（小区/园区）名称")
        ws_id = sanitize_workspace_slug(raw_id)
        if not ws_id:
            ws_id = f"ws-{secrets.token_hex(4)}"
        if ws_id == "default":
            raise ValueError("workspace_id 不能为保留标识 default")

        scene_type = str(payload.get("scene_type") or "community").strip().lower()
        if scene_type not in SCENE_PRESETS:
            scene_type = "community"
        preset = SCENE_PRESETS[scene_type]
        short_name = str(payload.get("short_name") or "").strip() or extract_short_site_name(name)
        role_title = str(payload.get("role_title") or preset["role_title"]).strip()
        greeting_tpl = str(payload.get("greeting_template") or preset["greeting_template"]).strip()
        full_tpl = str(payload.get("full_template") or preset["full_template"]).strip()
        template_mode = str(payload.get("template_mode") or "blank").strip().lower()

        if strict_mode() and template_mode == "demo":
            raise ValueError("正式环境不能创建演示工作区")
        with self._lock:
            if ws_id in self._profiles:
                raise ValueError(f"工作空间标识 '{ws_id}' 已存在，请换一个英文标识")
            ws_dir = self._base_dir / ws_id
            try:
                ws_dir.mkdir()
            except FileExistsError as exc:
                raise ValueError("已有同名工作区目录，请先核对备份或更换标识") from exc
            seed_demo = template_mode == "demo"
            ws_db = None
            try:
                ws_db = Database(str(ws_dir / "parking.db"), seed_default=seed_demo)
                if not seed_demo:
                    self._seed_clean_starter_workspace(ws_db, preset)

                now = time.time()
                starter_units = ws_db.list_units()
                def_uid = str(payload.get("default_unit_id") or (starter_units[0]["unit_id"] if starter_units else "1-1"))
                prof = {
                    "workspace_id": ws_id,
                    "demo_mode": seed_demo,
                    "name": name,
                    "short_name": short_name,
                    "custom_short_name": bool(payload.get("short_name")),
                    "scene_type": scene_type,
                    "role_title": role_title,
                    "greeting_template": greeting_tpl,
                    "full_template": full_tpl,
                    "preferred_voice_lang": str(payload.get("preferred_voice_lang") or "").strip(),
                    "arrival_city": normalize_city_name(payload.get("arrival_city")),
                    "arrival_place": str(payload.get("arrival_place") or "").strip(),
                    "arrival_radius_m": int(payload.get("arrival_radius_m") or 200),
                    **(
                        {
                            "arrival_lat": float(payload["arrival_lat"]),
                            "arrival_lon": float(payload["arrival_lon"]),
                        }
                        if is_valid_geo_coord(payload.get("arrival_lat"), payload.get("arrival_lon"))
                        else {}
                    ),
                    "access_token": str(payload.get("access_token") or "").strip(),
                    "admin_token": str(payload.get("admin_token") or "").strip(),
                    "default_unit_id": def_uid,
                    "created_at": now,
                    "updated_at": now,
                }
                new_ctx = self._context_factory(
                    database=ws_db,
                    workspace_id=ws_id,
                    workspace_registry=self,
                )
                self._save_locked({**self._profiles, ws_id: prof})
            except Exception:
                if ws_db is not None:
                    ws_db.close()
                # Only the directory created above belongs to this failed attempt.
                shutil.rmtree(ws_dir, ignore_errors=True)
                raise
            self._contexts[ws_id] = new_ctx
            if self._root_ctx.camera_ingestor.is_running:
                new_ctx.start_camera_ingestor()
                new_ctx.start_calib_scheduler()
            return self.serialize_public_profile(ws_id, include_templates=True)

    @staticmethod
    def _seed_clean_starter_workspace(ws_db: Database, preset: Dict[str, Any]) -> None:
        z_id, z_name, z_desc = preset["starter_zone"]
        ws_db.upsert_zone(
            zone_id=z_id,
            name=z_name,
            description=z_desc,
            gate_access="south,east",
            dead_end_penalty=0.0,
            map_x=28.0,
            map_y=46.0,
            map_w=36.0,
            map_h=10.0,
        )
        for uid, uname, ugate, ux, uy in preset["starter_units"]:
            ws_db.upsert_unit(
                unit_id=uid,
                name=uname,
                default_gate=ugate,
                map_x=ux,
                map_y=uy,
            )

    def update_workspace(self, ws_id: str, patch: Dict[str, Any]) -> Dict[str, Any]:
        target = str(ws_id or "default").strip() or "default"
        with self._lock:
            if target not in self._profiles:
                raise ValueError(f"工作空间 '{target}' 不存在")
            prof = dict(self._profiles[target])
            if "name" in patch and str(patch["name"]).strip():
                prof["name"] = str(patch["name"]).strip()
                if "short_name" not in patch and not prof.get("custom_short_name"):
                    prof["short_name"] = extract_short_site_name(prof["name"])
            if "short_name" in patch:
                sn = str(patch["short_name"]).strip()
                prof["short_name"] = sn or extract_short_site_name(prof["name"])
                prof["custom_short_name"] = bool(sn)
            if "scene_type" in patch and str(patch["scene_type"]).strip() in SCENE_PRESETS:
                new_sc = str(patch["scene_type"]).strip()
                prof["scene_type"] = new_sc
                if patch.get("apply_scene_preset"):
                    sc_p = SCENE_PRESETS[new_sc]
                    prof["role_title"] = sc_p["role_title"]
                    prof["greeting_template"] = sc_p["greeting_template"]
                    prof["full_template"] = sc_p["full_template"]
            for field in (
                "role_title",
                "greeting_template",
                "full_template",
                "preferred_voice_lang",
                "brand_logo_preset",
                "arrival_place",
                "default_unit_id",
            ):
                if field in patch and patch[field] is not None:
                    prof[field] = str(patch[field]).strip()
            if "arrival_city" in patch and patch["arrival_city"] is not None:
                prof["arrival_city"] = normalize_city_name(patch["arrival_city"])
            if "arrival_radius_m" in patch and patch["arrival_radius_m"] is not None:
                prof["arrival_radius_m"] = max(50, min(2000, int(patch["arrival_radius_m"])))
            if "arrival_lat" in patch or "arrival_lon" in patch:
                cand_lat = patch.get("arrival_lat", prof.get("arrival_lat"))
                cand_lon = patch.get("arrival_lon", prof.get("arrival_lon"))
                if (
                    patch.get("arrival_lat") in (None, "")
                    or patch.get("arrival_lon") in (None, "")
                    or not is_valid_geo_coord(cand_lat, cand_lon)
                ):
                    prof.pop("arrival_lat", None)
                    prof.pop("arrival_lon", None)
                else:
                    prof["arrival_lat"] = float(cand_lat)
                    prof["arrival_lon"] = float(cand_lon)

            if strict_mode() and target == "default" and (
                patch.get("clear_access_token") or str(patch.get("access_token") or "").strip()
            ):
                raise ValueError("正式环境的主站查看口令只能通过部署环境更新")
            if patch.get("clear_access_token"):
                prof["access_token"] = ""
            elif "access_token" in patch and str(patch["access_token"]).strip():
                prof["access_token"] = str(patch["access_token"]).strip()

            if patch.get("clear_admin_token"):
                prof["admin_token"] = ""
            elif "admin_token" in patch and str(patch["admin_token"]).strip():
                prof["admin_token"] = str(patch["admin_token"]).strip()

            if patch.get("clear_patrol_token"):
                prof["patrol_token"] = ""
            elif "patrol_token" in patch and str(patch["patrol_token"]).strip():
                prof["patrol_token"] = str(patch["patrol_token"]).strip()

            prof["updated_at"] = time.time()
            self._save_locked({**self._profiles, target: prof})

            if target == "default":
                cfg_patch: Dict[str, Any] = {"community_name": prof["name"]}
                vg_patch: Dict[str, Any] = {
                    "arrival_place": prof.get("arrival_place", ""),
                    "arrival_radius_m": int(prof.get("arrival_radius_m") or 200),
                }
                if patch.get("clear_access_token"):
                    vg_patch["clear_access_token"] = True
                elif "access_token" in patch and str(patch["access_token"]).strip():
                    vg_patch["access_token"] = prof["access_token"]
                if prof.get("default_unit_id"):
                    vg_patch["default_unit_id"] = prof["default_unit_id"]
                cfg_patch["voice_gateway"] = vg_patch
                config_manager.update(cfg_patch)

            return self.serialize_public_profile(target, include_templates=True)

    def delete_workspace(self, ws_id: str) -> Dict[str, Any]:
        target = str(ws_id or "").strip()
        if not target or target == "default":
            raise ValueError("默认主工作空间不支持删除")
        with self._lock:
            if target not in self._profiles:
                raise ValueError(f"工作空间 '{target}' 不存在")
            self._save_locked({wid: prof for wid, prof in self._profiles.items() if wid != target})
            ctx = self._contexts.pop(target, None)
            if ctx is not None:
                try:
                    ctx.stop_camera_ingestor()
                    ctx.stop_calib_scheduler()
                    ctx.voice_gateway.stop_background_workers()
                    ctx.db.checkpoint_wal("TRUNCATE")
                    if getattr(ctx, "_telemetry_store", None) is not None:
                        ctx._telemetry_store.checkpoint_wal("TRUNCATE")
                        ctx._telemetry_store.close()
                    ctx.db.close()
                except Exception:
                    pass
            ws_dir = self._base_dir / target
            if ws_dir.is_dir():
                shutil.rmtree(ws_dir, ignore_errors=True)
            return {"ok": True, "deleted_workspace_id": target}

    def start_all_ingestors(self, tick_seconds: float = 1.5) -> None:
        with self._lock:
            all_ids = list(self._profiles.keys())
        for wid in all_ids:
            c = self.get_context(wid)
            c.start_camera_ingestor(tick_seconds=tick_seconds)
            c.start_calib_scheduler()

    def stop_all_ingestors(self) -> None:
        with self._lock:
            contexts = list(self._contexts.values())
        for ctx in contexts:
            ctx.stop_camera_ingestor()
            ctx.stop_calib_scheduler()

    def stop_all_and_checkpoint(self) -> None:
        with self._lock:
            ctxs = list(self._contexts.values())
        for c in ctxs:
            try:
                c.stop_camera_ingestor()
                c.stop_calib_scheduler()
                c.voice_gateway.stop_background_workers()
                c.db.checkpoint_wal("TRUNCATE")
                if getattr(c, "_telemetry_store", None) is not None:
                    c._telemetry_store.checkpoint_wal("TRUNCATE")
                    c._telemetry_store.close()
                c.db.close()
            except Exception:
                pass
