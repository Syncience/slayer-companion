"""Passive read-only BlueStacks ADB telemetry collector & wave-bar clear-time tracker.

Safety contract:
- NEVER sends touch, swipe, text, or keyevent commands to BlueStacks.
- Only reads display frames via `shell screencap -p /sdcard/sl_cap.png` + `pull`.
"""

from __future__ import annotations

import shutil
import struct
import subprocess
import tempfile
import threading
import time
import zlib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from ..core.history_store import HistoryStore

CANDIDATE_ADB_PATHS = [
    r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe",
    r"C:\Program Files\BlueStacks\HD-Adb.exe",
]


@dataclass(slots=True)
class OrangeBarReading:
    width: int
    height: int
    orange_px: int
    track_px: int
    progress_pct: float
    timestamp: float

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def discover_adb_binary() -> str | None:
    on_path = shutil.which("adb")
    if on_path:
        return on_path
    for p in CANDIDATE_ADB_PATHS:
        if Path(p).exists():
            return p
    return None


def _iter_decoded_rows(png_bytes: bytes, max_y: int) -> tuple[int, int, int, list[tuple[int, bytearray]]]:
    """Decode PNG scanlines 0..max_y in pure Python (no PIL)."""
    if len(png_bytes) < 33 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG stream")

    pos = 8
    idat = bytearray()
    w = h = ct = 0
    while pos + 8 <= len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        cdata = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, _bd, ct = struct.unpack(">IIBB", cdata[:10])
        elif ctype == b"IDAT":
            idat.extend(cdata)
        elif ctype == b"IEND":
            break

    if w <= 0 or h <= 0 or not idat:
        raise ValueError("PNG missing IHDR or IDAT chunks")

    raw = zlib.decompress(bytes(idat))
    bpp = 4 if ct == 6 else 3
    stride = w * bpp
    end_y = max(0, min(h - 1, max_y))
    prev = bytearray(stride)
    rows: list[tuple[int, bytearray]] = []

    for y in range(end_y + 1):
        start = y * (stride + 1)
        f = raw[start]
        row = bytearray(raw[start + 1 : start + 1 + stride])
        if f == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif f == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        prev = row
        rows.append((y, row))
    return w, h, bpp, rows


def is_power_save_screen(png_bytes: bytes, threshold: float = 0.85) -> bool:
    """Detect Slayer Legend in-game Power-Saving Mode (nearly pure black top band)."""
    if len(png_bytes) < 33 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    pos = 8
    w = h = 0
    while pos + 8 <= len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        if ctype == b"IHDR":
            w, h = struct.unpack(">II", png_bytes[pos + 8 : pos + 16])
            break
        pos += 12 + length
    if w <= 0 or h <= 0:
        return False

    y_lo = int(h * 0.06)
    y_hi = int(h * 0.20)
    _, _, bpp, rows = _iter_decoded_rows(png_bytes, int(h * 0.22))
    dark = total = 0
    x_step = max(1, w // 45)
    y_step = max(1, (y_hi - y_lo) // 12)
    for y, row in rows:
        if y < y_lo or y > y_hi or ((y - y_lo) % y_step != 0):
            continue
        for x in range(int(w * 0.05), int(w * 0.95), x_step):
            r = row[x * bpp]
            g = row[x * bpp + 1]
            b = row[x * bpp + 2]
            total += 1
            if r < 15 and g < 15 and b < 15:
                dark += 1
    if total == 0:
        return False
    return (dark / total) >= threshold


def decode_orange_bar_pct(png_bytes: bytes, y_ratio: float = 0.155) -> OrangeBarReading:
    """Decode a single PNG scanline in pure Python (no PIL) and measure #FF8E00 bar fill."""
    if len(png_bytes) < 33 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG stream")

    pos = 8
    idat = bytearray()
    w = h = ct = 0
    while pos + 8 <= len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        ctype = png_bytes[pos + 4 : pos + 8]
        cdata = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, _bd, ct = struct.unpack(">IIBB", cdata[:10])
        elif ctype == b"IDAT":
            idat.extend(cdata)
        elif ctype == b"IEND":
            break

    if w <= 0 or h <= 0 or not idat:
        raise ValueError("PNG missing IHDR or IDAT chunks")

    raw = zlib.decompress(bytes(idat))
    bpp = 4 if ct == 6 else 3
    stride = w * bpp
    target_y = max(0, min(h - 1, int(h * y_ratio)))
    prev = bytearray(stride)

    for y in range(target_y + 1):
        start = y * (stride + 1)
        f = raw[start]
        row = bytearray(raw[start + 1 : start + 1 + stride])
        if f == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif f == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        prev = row

    x_start = int(w * 0.252)
    x_end = int(w * 0.697)
    track_px = max(1, x_end - x_start)
    orange_px = 0
    for x in range(x_start, min(w, x_end)):
        r = prev[x * bpp]
        g = prev[x * bpp + 1]
        b = prev[x * bpp + 2]
        if r > 200 and 90 < g < 185 and b < 60:
            orange_px += 1

    pct = round(min(100.0, (orange_px / track_px) * 100.0), 2)
    return OrangeBarReading(
        width=w,
        height=h,
        orange_px=orange_px,
        track_px=track_px,
        progress_pct=pct,
        timestamp=time.time(),
    )


class ClearTimeTracker:
    """Background polling tracker that records full wrap durations into HistoryStore."""

    def __init__(
        self,
        history: HistoryStore,
        serial: str = "127.0.0.1:5555",
        poll_interval_s: float = 1.5,
        stage_provider: Callable[[], tuple[int, int, str]] | None = None,
    ) -> None:
        self.history = history
        self.serial = serial
        self.poll_interval_s = poll_interval_s
        self.stage_provider = stage_provider or (lambda: (795, 4, "Normal"))
        self.adb_bin = discover_adb_binary()

        self._lock = threading.RLock()
        self._running = False
        self._thread: threading.Thread | None = None
        self._connected = False
        self._in_power_save = False
        self._last_error: str = ""
        self._last_reading: OrangeBarReading | None = None
        self._prev_pct: float | None = None
        self._prev_ts: float | None = None
        self._cycle_start_ts: float | None = None
        self._pace_estimate_s: float | None = None
        self._completed_runs: int = 0
        self._last_recorded_clear_s: float | None = None
        self._tmp_png = Path(tempfile.gettempdir()) / "sl_tracker_cap.png"

    def _ensure_connected(self) -> bool:
        if not self.adb_bin:
            self._connected = False
            self._last_error = "ADB binary not found"
            return False
        try:
            subprocess.run(
                [self.adb_bin, "connect", self.serial],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            devs = subprocess.run(
                [self.adb_bin, "devices"],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            ).stdout
            ok = f"{self.serial}\tdevice" in devs
            self._connected = ok
            if not ok:
                self._last_error = f"Device {self.serial} not online"
            else:
                self._last_error = ""
            return ok
        except Exception as exc:
            self._connected = False
            self._last_error = str(exc)
            return False

    def capture_once(self) -> OrangeBarReading | None:
        if not self._ensure_connected() or not self.adb_bin:
            return None
        try:
            subprocess.run(
                [self.adb_bin, "-s", self.serial, "shell", "screencap", "-p", "/sdcard/sl_cap.png"],
                check=True,
                capture_output=True,
                timeout=10,
            )
            subprocess.run(
                [self.adb_bin, "-s", self.serial, "pull", "/sdcard/sl_cap.png", str(self._tmp_png)],
                check=True,
                capture_output=True,
                timeout=10,
            )
            png_bytes = self._tmp_png.read_bytes()
            if is_power_save_screen(png_bytes):
                with self._lock:
                    self._in_power_save = True
                    self._last_error = "Game is in Power-Saving Mode (auto-sleep)"
                return None
            with self._lock:
                self._in_power_save = False
            reading = decode_orange_bar_pct(png_bytes)
            self.process_reading(reading)
            return reading
        except Exception as exc:
            with self._lock:
                self._last_error = str(exc)
            return None

    def process_reading(self, reading: OrangeBarReading) -> float | None:
        """Feed a reading into the wrap-detection state machine. Returns recorded clear_s if wrapped."""
        recorded: float | None = None
        with self._lock:
            self._last_reading = reading
            if self._prev_pct is not None and self._prev_ts is not None:
                dt_step = reading.timestamp - self._prev_ts
                dp = reading.progress_pct - self._prev_pct

                # Instantaneous pace estimate during steady forward fill
                if dp >= 5.0 and dt_step > 0.5:
                    est = dt_step / (dp / 100.0)
                    if 8.0 <= est <= 300.0:
                        self._pace_estimate_s = round(est, 2)

                # Wrap detection: bar completes (>=70%) and resets (<=25%)
                if self._prev_pct >= 70.0 and reading.progress_pct <= 25.0:
                    if self._cycle_start_ts is not None:
                        cycle_dt = reading.timestamp - self._cycle_start_ts
                        if 10.0 <= cycle_dt <= 300.0:
                            stage, mpw, event_tag = self.stage_provider()
                            self.history.add_record(
                                stage=stage,
                                mpw=mpw,
                                clear_time_s=round(cycle_dt, 3),
                                source="adb_wrap",
                                event_tag=event_tag,
                                notes="Auto-detected wave-bar wrap (read-only ADB)",
                                timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            )
                            self._completed_runs += 1
                            self._last_recorded_clear_s = round(cycle_dt, 3)
                            recorded = round(cycle_dt, 3)
                    self._cycle_start_ts = reading.timestamp
                elif self._cycle_start_ts is None and reading.progress_pct <= 25.0:
                    self._cycle_start_ts = reading.timestamp
            else:
                if reading.progress_pct <= 25.0:
                    self._cycle_start_ts = reading.timestamp

            self._prev_pct = reading.progress_pct
            self._prev_ts = reading.timestamp
        return recorded

    def _run_loop(self) -> None:
        while True:
            with self._lock:
                if not self._running:
                    break
            self.capture_once()
            time.sleep(self.poll_interval_s)

    def start(self) -> dict[str, object]:
        with self._lock:
            if not self._running:
                self._running = True
                self._thread = threading.Thread(target=self._run_loop, daemon=True)
                self._thread.start()
        return self.status()

    def stop(self) -> dict[str, object]:
        with self._lock:
            self._running = False
        return self.status()

    def status(self) -> dict[str, object]:
        with self._lock:
            return {
                "adb_available": self.adb_bin is not None,
                "adb_bin": self.adb_bin,
                "serial": self.serial,
                "running": self._running,
                "connected": self._connected,
                "in_power_save": self._in_power_save,
                "last_error": self._last_error,
                "progress_pct": self._last_reading.progress_pct if self._last_reading else None,
                "last_capture_ts": self._last_reading.timestamp if self._last_reading else None,
                "pace_estimate_s": self._pace_estimate_s,
                "completed_runs": self._completed_runs,
                "last_recorded_clear_s": self._last_recorded_clear_s,
            }
