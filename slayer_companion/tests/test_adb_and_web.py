"""Unit and integration tests for passive ADB decoder/wrap tracker and web API."""

from __future__ import annotations

import json
import struct
import tempfile
import threading
import unittest
import urllib.request
import zlib
from pathlib import Path

from slayer_companion.src.adapters import (
    ClearTimeTracker,
    OrangeBarReading,
    build_rift_x10_plan,
    decode_orange_bar_pct,
    execute_rift_plan,
)
from slayer_companion.src.core import HistoryStore
from slayer_companion.src.web import CompanionApp, create_server


def _make_synthetic_png(width: int, height: int, fill_ratio: float) -> bytes:
    """Build a minimal 8-bit RGB PNG with an orange (#FF8E00) bar at y=int(h*0.155)."""
    target_y = int(height * 0.155)
    x_start = int(width * 0.252)
    x_end = int(width * 0.697)
    fill_end = x_start + int((x_end - x_start) * fill_ratio)

    rows = bytearray()
    for y in range(height):
        rows.append(0)  # filter type 0
        if y == target_y:
            for x in range(width):
                if x_start <= x < fill_end:
                    rows.extend((255, 142, 0))
                else:
                    rows.extend((20, 28, 36))
        else:
            rows.extend((15, 20, 30) * width)

    def chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(rows))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class TestAdbDecoderAndWrapTracker(unittest.TestCase):
    def test_decode_orange_bar_pct(self) -> None:
        png = _make_synthetic_png(400, 200, 0.5)
        reading = decode_orange_bar_pct(png)
        self.assertEqual(reading.width, 400)
        self.assertEqual(reading.height, 200)
        self.assertAlmostEqual(reading.progress_pct, 50.0, delta=1.5)

    def test_wrap_detection_records_clear_time(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            hs = HistoryStore(path=Path(td) / "hist.json", seed_if_missing=False)
            tracker = ClearTimeTracker(
                history=hs,
                stage_provider=lambda: (790, 18, "2x Cube"),
            )
            t0 = 1000.0
            self.assertIsNone(tracker.process_reading(OrangeBarReading(900, 1600, 20, 400, 5.0, t0)))
            self.assertIsNone(tracker.process_reading(OrangeBarReading(900, 1600, 200, 400, 50.0, t0 + 25.0)))
            self.assertIsNone(tracker.process_reading(OrangeBarReading(900, 1600, 340, 400, 85.0, t0 + 44.0)))
            recorded = tracker.process_reading(OrangeBarReading(900, 1600, 20, 400, 5.0, t0 + 52.5))
            self.assertAlmostEqual(recorded or 0.0, 52.5, delta=0.1)
            self.assertEqual(tracker.status()["completed_runs"], 1)
            recs = hs.list_records()
            self.assertEqual(len(recs), 1)
            self.assertEqual(recs[0].stage, 790)
            self.assertEqual(recs[0].mpw, 18)
            self.assertEqual(recs[0].source, "adb_wrap")


class TestWebServerApi(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.app = CompanionApp(
            history_path=Path(self._td.name) / "hist.json",
            config_path=Path(self._td.name) / "sheet.json",
            seed_history=True,
        )
        self.server = create_server("127.0.0.1", 0, app=self.app)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._td.cleanup()

    def _get(self, path: str) -> dict:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))

    def _post(self, path: str, body: dict) -> dict:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))

    def test_state_advisor_and_history_endpoints(self) -> None:
        state = self._get("/api/state")
        self.assertEqual(state["dataset_meta"]["max_stage"], 2000)
        self.assertEqual(len(state["stage_yields"]), 5)
        self.assertEqual(state["multipliers"]["mode"], "live_calibrated")

        adv = self._get("/api/advisor?cube_mult=2&goal=auto_event")
        self.assertEqual(adv["objective"], "cubes")
        self.assertEqual(adv["recommended_mpw"], 18)

        res = self._post("/api/history", {"stage": 790, "clear_time_s": 58.5, "notes": "test run"})
        self.assertEqual(res["record"]["mpw"], 18)

        hist = self._get("/api/history?mpw=18")
        self.assertEqual(len(hist["records"]), 1)

        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as r:
            html = r.read().decode("utf-8")
            self.assertIn("Slayer Legend Farming Console", html)


class TestDungeonControl(unittest.TestCase):
    def test_rift_x10_plan_and_dry_run(self) -> None:
        plan = build_rift_x10_plan(runs=10, estimated_clear_s=65.0, start_feathers=88)
        self.assertEqual(plan["runs"], 10)
        self.assertEqual(plan["feathers_required"], 10)
        self.assertEqual(len(plan["steps"]), 30)
        res = execute_rift_plan(plan, dry_run=True)
        self.assertEqual(res["status"], "dry_run")
        self.assertEqual(res["executed_steps"], 0)

    def test_rift_plan_rejects_insufficient_feathers(self) -> None:
        with self.assertRaises(ValueError):
            build_rift_x10_plan(runs=10, start_feathers=5)


if __name__ == "__main__":
    unittest.main()
