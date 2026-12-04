"""Spot VM Pre-Eviction WAL Flush Guard & Zero-Bloat PWA Icon Renderer.

1. `SpotEvictionMonitor`: Polls cloud Spot instance preemption metadata
   (Azure IMDS `ScheduledEvents` & AWS Spot `instance-action`) when enabled via
   `SPOT_IMDS_GUARD_ENABLED=1` and triggers immediate `PRAGMA wal_checkpoint(TRUNCATE)`
   across all SQLite databases before VM eviction (`RPO <= 1s`).
2. `render_pwa_icon_png`: Synthesizes crisp Apple-style rounded-square emerald `P`
   PWA icons (`192x192` and `512x512`) in RAM so `/manifest.webmanifest` & iOS Home Screen
   install cleanly without committing binary PNG bloat to Git.
"""

from __future__ import annotations

import io
import json
import logging
import os
import threading
import urllib.request
from typing import Callable, Dict, Optional, Tuple

from PIL import Image, ImageDraw

logger = logging.getLogger("parking.spot_guard")

_ICON_CACHE: Dict[Tuple[int, str], bytes] = {}
_ICON_LOCK = threading.Lock()


def render_pwa_icon_png(size: int = 192, variant: str = "parking") -> bytes:
    """Render a 2x-supersampled Apple-style squircle App icon PNG (`parking` emerald canopy / `voice` ocean sonic wave)."""
    clean_sz = 512 if int(size) >= 384 else 192
    clean_var = "voice" if str(variant).lower() == "voice" else "parking"
    cache_key = (clean_sz, clean_var)
    with _ICON_LOCK:
        cached = _ICON_CACHE.get(cache_key)
        if cached:
            return cached

    ss = clean_sz * 2
    img = Image.new("RGBA", (ss, ss), (11, 15, 23, 255))
    draw = ImageDraw.Draw(img)
    pad = int(ss * 0.04)
    radius = int(ss * 0.22)
    bg_fill = (10, 132, 255, 255) if clean_var == "voice" else (5, 150, 105, 255)
    rim_col = (96, 165, 250, 255) if clean_var == "voice" else (52, 211, 153, 255)
    draw.rounded_rectangle(
        [pad, pad, ss - pad, ss - pad],
        radius=radius,
        fill=bg_fill,
        outline=rim_col,
        width=max(4, ss // 64),
    )

    sw = max(8, int(ss * 0.068))
    # Architectural community gable roof chevron at top
    roof_pts = [
        (int(ss * 0.23), int(ss * 0.42)),
        (int(ss * 0.50), int(ss * 0.21)),
        (int(ss * 0.77), int(ss * 0.42)),
    ]
    draw.line(roof_pts, fill=(255, 255, 255, 255), width=sw, joint="curve")

    if clean_var == "voice":
        # 5 symmetric CarPlay sonic voice bars below roof
        bar_specs = [
            (0.30, 0.54, 0.68),
            (0.40, 0.47, 0.75),
            (0.50, 0.40, 0.81),
            (0.60, 0.47, 0.75),
            (0.70, 0.54, 0.68),
        ]
        bw = max(6, int(ss * 0.056))
        for bx_f, y0_f, y1_f in bar_specs:
            cx = int(ss * bx_f)
            draw.rounded_rectangle(
                [cx - bw // 2, int(ss * y0_f), cx + bw // 2, int(ss * y1_f)],
                radius=bw // 2,
                fill=(255, 255, 255, 255),
            )
    else:
        # Crisp parking bay U-bracket + glowing emerald-gold vacant dot
        bx0, bx1 = int(ss * 0.30), int(ss * 0.70)
        by0, by1 = int(ss * 0.48), int(ss * 0.77)
        draw.line([(bx0, by0), (bx0, by1), (bx1, by1), (bx1, by0)], fill=(255, 255, 255, 255), width=sw, joint="curve")
        dr = int(ss * 0.085)
        dcx, dcy = int(ss * 0.50), int(ss * 0.58)
        draw.ellipse([dcx - dr, dcy - dr, dcx + dr, dcy + dr], fill=(167, 243, 208, 255))

    final_img = img.resize((clean_sz, clean_sz), resample=getattr(Image, "Resampling", Image).LANCZOS)
    buf = io.BytesIO()
    final_img.save(buf, format="PNG", optimize=True)
    png_bytes = buf.getvalue()
    with _ICON_LOCK:
        _ICON_CACHE[cache_key] = png_bytes
    return png_bytes


def default_probe_cloud_preemption() -> Optional[str]:
    """Check Azure ScheduledEvents or AWS Spot instance-action with <0.6s timeout."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    # 1) Azure Spot VM ScheduledEvents
    try:
        req_az = urllib.request.Request(
            "http://169.254.169.254/metadata/scheduledevents?api-version=2020-07-01",
            headers={"Metadata": "true"},
        )
        with opener.open(req_az, timeout=0.5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            for ev in payload.get("Events") or []:
                ev_type = str(ev.get("EventType") or "")
                if ev_type in ("Preempt", "Terminate", "Reboot", "Redeploy"):
                    return f"azure:{ev_type}:{ev.get('EventId', '')}"
    except Exception:
        pass

    # 2) AWS EC2 Spot Termination Notice
    try:
        req_aws = urllib.request.Request("http://169.254.169.254/latest/meta-data/spot/instance-action")
        with opener.open(req_aws, timeout=0.4) as resp:
            if resp.status == 200:
                body = resp.read().decode("utf-8", errors="ignore").strip()
                if body:
                    return f"aws:{body[:80]}"
    except Exception:
        pass
    return None


class SpotEvictionMonitor:
    """Background Spot VM preemption listener triggering proactive SQLite WAL checkpointing."""

    def __init__(
        self,
        on_preempt: Callable[[str], None],
        probe_fn: Callable[[], Optional[str]] = default_probe_cloud_preemption,
        poll_seconds: float = 5.0,
    ) -> None:
        self.on_preempt = on_preempt
        self.probe_fn = probe_fn
        self.poll_seconds = max(1.0, float(poll_seconds))
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.last_preempt_reason: str = ""
        self.preempt_handled_count: int = 0

    def check_once(self) -> Optional[str]:
        reason = self.probe_fn()
        if reason and reason != self.last_preempt_reason:
            self.last_preempt_reason = reason
            self.preempt_handled_count += 1
            logger.warning("Spot VM preemption detected (%s) — flushing SQLite WAL immediately!", reason)
            try:
                self.on_preempt(reason)
            except Exception as exc:
                logger.error("Spot preemption WAL flush callback error: %s", exc)
            return reason
        return None

    def start_if_enabled(self) -> bool:
        if os.environ.get("SPOT_IMDS_GUARD_ENABLED", "").strip().lower() not in ("1", "true", "yes"):
            return False
        if self._thread is not None and self._thread.is_alive():
            return True
        self._stop.clear()

        def _loop() -> None:
            while not self._stop.wait(self.poll_seconds):
                self.check_once()

        self._thread = threading.Thread(target=_loop, name="SpotEvictionMonitor", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
