"""Read-time availability policy shared by map, voice and dispatch."""
import math
from typing import Any, Dict, List, Optional


# Editing a layout is not a camera observation, even if it set status=FREE.
PLACEHOLDERS = frozenset(('', 'seed', 'scaffold', 'map_editor', 'calibration', 'manual_ground_workspace', 'auto_calibrate', 'sandbox_init'))
NOTICES = {
    'not_configured': ('待配置', '尚未配置监测车位或目的地，请联系物业。', 'Parking guidance is not configured yet.'),
    'invalid_unit': ('请选择单元', '原目的地无效，请重新选择单元。', 'Please select a valid destination.'),
    'unverified': ('待核验', '暂无已确认空位，部分车位状态未知，请留意现场。', 'No verified spaces. Some observations are unavailable.'),
    'in_transit': ('已有车前往', '剩余名额已有车辆前往，请稍后再试。', 'Other drivers are already on the way. Please try again later.'),
    'no_alternative': ('暂无备选', '暂无其他已确认空位，请留意现场。', 'No other verified parking area is available.'),
    'unavailable': ('暂无可用', '暂无适合的已确认车位，请留意现场。', 'No suitable space is currently verified.'),
    'busy': ('稍后重试', '当前引导名额已用完，请稍后重试。', 'Dispatch is busy. Please try again shortly.'),
}


def valid_until(spot: Dict[str, Any], camera: Optional[dict], now: float, timeout: float, demo: bool) -> Optional[float]:
    if not camera or spot.get('camera_id') == 'UNASSIGNED' or spot.get('status') == 'UNKNOWN':
        return None
    if str((camera.get('calib_health') or {}).get('status')).lower() == 'drifted':
        return None
    if not demo:
        engine = str(spot.get('last_engine') or '').strip().lower()
        # Older databases stamped reference-image auto-calibration with the upload time.
        if (engine in PLACEHOLDERS or engine.startswith(('opencv_perspective_auto', 'opencv_auto'))
                or (engine.startswith('azure/vlm') and ') + ' in engine)):
            return None
    try:
        seen = float(spot['last_seen_at'])
    except (TypeError, ValueError, KeyError):
        return None
    deadline = seen + timeout
    if not math.isfinite(deadline) or seen <= 0 or deadline <= now or timeout <= 0:
        return None
    if not demo and seen > now + 5:
        return None
    return deadline


def availability(zones: List[dict]) -> str:
    if not any(z['total_capacity'] for z in zones):
        return 'not_configured'
    if any(z['effective_free'] for z in zones):
        return 'available'
    if any(z['raw_free'] for z in zones):
        return 'in_transit'
    if any(z['unknown'] for z in zones):
        return 'unverified'
    if any(z['blocked'] or z['pending_confirming'] or z['compact_free'] for z in zones):
        return 'unavailable'
    return 'full'
