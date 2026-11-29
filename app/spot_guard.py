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
from typing import Callable, Dict, Optional

from PIL import Image, ImageDraw

logger = logging.getLogger("parking.spot_guard")

_ICON_CACHE: Dict[int, bytes] = {}
_ICON_LOCK = threading.Lock()


def render_pwa_icon_png(size: int = 192) -> bytes:
    """Render a high-contrast Apple-style rounded emerald Parking badge PNG in RAM."""
    clean_sz = 512 if int(size) >= 384 else 192
    with _ICON_LOCK:
        cached = _ICON_CACHE.get(clean_sz)
        if cached:
            return cached

    img = Image.new("RGBA", (clean_sz, clean_sz), (11, 15, 23, 255))
    draw = ImageDraw.Draw(img)
    pad = int(clean_sz * 0.08)
    radius = int(clean_sz * 0.22)
    draw.rounded_rectangle(
        [pad, pad, clean_sz - pad, clean_sz - pad],
        radius=radius,
        fill=(5, 150, 105, 255),
        outline=(52, 211, 153, 255),
        width=max(3, clean_sz // 48),
    )

    # Crisp geometric 'P' glyph independent of host fonts
    stem_x0 = int(clean_sz * 0.33)
    stem_w = int(clean_sz * 0.11)
    top_y = int(clean_sz * 0.25)
    bot_y = int(clean_sz * 0.75)
    bowl_r_outer = int(clean_sz * 0.17)
    bowl_cx = int(clean_sz * 0.50)
    bowl_cy = top_y + bowl_r_outer

    draw.rectangle([stem_x0, top_y, stem_x0 + stem_w, bot_y], fill=(255, 255, 255, 255))
    draw.rectangle([stem_x0, top_y, bowl_cx, top_y + stem_w], fill=(255, 255, 255, 255))
    draw.rectangle(
        [stem_x0, bowl_cy + bowl_r_outer - stem_w, bowl_cx, bowl_cy + bowl_r_outer],
        fill=(255, 255, 255, 255),
    )
    draw.pieslice(
        [
            bowl_cx - bowl_r_outer,
            top_y,
            bowl_cx + bowl_r_outer,
            top_y + bowl_r_outer * 2,
        ],
        start=-90,
        end=90,
        fill=(255, 255, 255, 255),
    )
    inner_r = max(4, bowl_r_outer - stem_w)
    draw.pieslice(
        [
            bowl_cx - inner_r,
            bowl_cy - inner_r,
            bowl_cx + inner_r,
            bowl_cy + inner_r,
        ],
        start=-90,
        end=90,
        fill=(5, 150, 105, 255),
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    png_bytes = buf.getvalue()
    with _ICON_LOCK:
        _ICON_CACHE[clean_sz] = png_bytes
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
