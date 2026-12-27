"""Zero-build Python stdlib HTTP server for the Slayer Companion live dashboard."""

from __future__ import annotations

import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from ..adapters import ClearTimeTracker, load_sheet_config, sync_to_spreadsheet_v2
from ..core import (
    EventBuffs,
    HistoryStore,
    LiveCalibration,
    PlayerProfile,
    StageCandidate,
    build_advisor_report,
    compute_offline_hunt,
    evaluate_stages,
    load_default_dataset,
    resolve_effective_multipliers,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"


class CompanionApp:
    def __init__(
        self,
        history_path: Path | None = None,
        config_path: Path | None = None,
        seed_history: bool = True,
    ) -> None:
        self.lock = threading.RLock()
        self.dataset = load_default_dataset()
        self.history = HistoryStore(path=history_path, seed_if_missing=seed_history)
        self.config_path = config_path

        self.profile = PlayerProfile()
        self.events = EventBuffs()
        self.calibration = LiveCalibration()
        self.goal = "auto_event"
        self.candidates = [
            StageCandidate(795, 43.2, 60.0),
            StageCandidate(790, 59.6, 60.0),
            StageCandidate(768, 51.0, 60.0),
            StageCandidate(659, 67.773, 60.0),
            StageCandidate(662, 57.744, 60.0),
        ]
        self.tracker = ClearTimeTracker(
            history=self.history,
            stage_provider=self._tracker_stage_context,
        )

    def _tracker_stage_context(self) -> tuple[int, int, str]:
        with self.lock:
            st = self.dataset.get_stage(self.profile.max_stage)
            tag = ", ".join(self.events.active_tags)
            return st.stage, st.mpw, tag

    def get_state(self) -> dict[str, Any]:
        with self.lock:
            mults = resolve_effective_multipliers(self.dataset, self.profile, self.calibration)
            yields = evaluate_stages(
                self.dataset,
                self.profile,
                self.candidates,
                events=self.events,
                calibration=self.calibration,
            )
            offline = compute_offline_hunt(
                self.dataset,
                self.profile,
                events=self.events,
                calibration=self.calibration,
            )
            advisor = build_advisor_report(
                self.dataset,
                self.profile,
                self.events,
                self.history,
                calibration=self.calibration,
                goal=self.goal,
            )
            sheet_cfg = load_sheet_config(self.config_path)
            return {
                "profile": self.profile.to_dict(),
                "events": self.events.to_dict(),
                "calibration": self.calibration.to_dict(),
                "multipliers": mults,
                "goal": self.goal,
                "candidates": [c.to_dict() for c in self.candidates],
                "stage_yields": [y.to_dict() for y in yields],
                "offline_hunt": offline.to_dict(),
                "advisor": advisor.to_dict(),
                "history": [r.to_dict() for r in self.history.list_records(limit=100)],
                "stage_summary": self.history.stage_summary(),
                "mpw_benchmarks": [b.to_dict() for b in self.history.mpw_benchmarks()],
                "adb": self.tracker.status(),
                "sheet": sheet_cfg,
                "dataset_meta": {
                    "min_stage": self.dataset.min_stage,
                    "max_stage": self.dataset.max_stage,
                    "max_soul_main": self.dataset.max_soul_main,
                },
            }


def _make_handler(app: CompanionApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, code: int, payload: Any) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0:
                return {}
            body = self.rfile.read(length).decode("utf-8")
            return json.loads(body) if body else {}

        def _serve_static(self, rel_path: str) -> None:
            clean = rel_path.lstrip("/") or "index.html"
            target = (STATIC_DIR / clean).resolve()
            if STATIC_DIR.resolve() not in target.parents and target != STATIC_DIR.resolve():
                self._send_json(403, {"error": "Forbidden"})
                return
            if not target.exists() or not target.is_file():
                self._send_json(404, {"error": "Not found"})
                return
            ctype, _ = mimetypes.guess_type(str(target))
            raw = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path == "/api/state":
                self._send_json(200, app.get_state())
                return
            if path == "/api/advisor":
                goal = qs.get("goal", [app.goal])[0]
                with app.lock:
                    ev = EventBuffs(
                        cube_mult=float(qs.get("cube_mult", [app.events.cube_mult])[0]),
                        gold_mult=float(qs.get("gold_mult", [app.events.gold_mult])[0]),
                        exp_mult=float(qs.get("exp_mult", [app.events.exp_mult])[0]),
                        equip_mult=float(qs.get("equip_mult", [app.events.equip_mult])[0]),
                        soul_mult=float(qs.get("soul_mult", [app.events.soul_mult])[0]),
                        hot_time=app.events.hot_time,
                        label=app.events.label,
                    )
                    report = build_advisor_report(
                        app.dataset,
                        app.profile,
                        ev,
                        app.history,
                        calibration=app.calibration,
                        goal=goal,
                    )
                self._send_json(200, report.to_dict())
                return
            if path == "/api/history":
                mpw_raw = qs.get("mpw", [None])[0]
                mpw = int(mpw_raw) if mpw_raw and mpw_raw.isdigit() else None
                self._send_json(200, {
                    "records": [r.to_dict() for r in app.history.list_records(mpw=mpw, limit=200)],
                    "stage_summary": app.history.stage_summary(),
                    "mpw_benchmarks": [b.to_dict() for b in app.history.mpw_benchmarks()],
                })
                return
            if path == "/api/adb/status":
                self._send_json(200, app.tracker.status())
                return
            self._serve_static(path)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json(400, {"error": f"Invalid JSON: {exc}"})
                return

            if path == "/api/profile":
                with app.lock:
                    merged = {**app.profile.to_dict(), **body}
                    app.profile = PlayerProfile.from_dict(merged)
                self._send_json(200, app.get_state())
                return
            if path == "/api/events":
                with app.lock:
                    allowed = {"cube_mult", "gold_mult", "exp_mult", "equip_mult", "soul_mult", "hot_time", "label"}
                    merged = {k: v for k, v in app.events.to_dict().items() if k in allowed}
                    for k, v in body.items():
                        if k in allowed:
                            merged[k] = v
                    app.events = EventBuffs.from_dict(merged)
                    if "goal" in body:
                        app.goal = str(body["goal"])
                self._send_json(200, app.get_state())
                return
            if path == "/api/calibration":
                with app.lock:
                    merged = {**app.calibration.to_dict(), **body}
                    app.calibration = LiveCalibration.from_dict(merged)
                self._send_json(200, app.get_state())
                return
            if path == "/api/candidates":
                raw_list = body.get("candidates", [])
                if not isinstance(raw_list, list) or not raw_list:
                    self._send_json(400, {"error": "candidates must be a non-empty list"})
                    return
                with app.lock:
                    app.candidates = [StageCandidate.from_dict(c) for c in raw_list[:5]]
                self._send_json(200, app.get_state())
                return
            if path == "/api/history":
                try:
                    stage = int(body["stage"])
                    clear_s = float(body["clear_time_s"])
                    st = app.dataset.get_stage(stage)
                    rec = app.history.add_record(
                        stage=stage,
                        mpw=int(body.get("mpw", st.mpw)),
                        clear_time_s=clear_s,
                        source=str(body.get("source", "manual")),
                        event_tag=str(body.get("event_tag", ", ".join(app.events.active_tags))),
                        notes=str(body.get("notes", "")),
                    )
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(201, {"record": rec.to_dict(), "state": app.get_state()})
                return
            if path == "/api/adb/start":
                self._send_json(200, app.tracker.start())
                return
            if path == "/api/adb/stop":
                self._send_json(200, app.tracker.stop())
                return
            if path == "/api/adb/snapshot":
                reading = app.tracker.capture_once()
                self._send_json(200, {
                    "reading": reading.to_dict() if reading else None,
                    "status": app.tracker.status(),
                })
                return
            if path == "/api/sync-sheets":
                try:
                    with app.lock:
                        result = sync_to_spreadsheet_v2(
                            history=app.history,
                            profile=app.profile,
                            events=app.events,
                            calibration=app.calibration,
                            candidates=app.candidates,
                            config_path=app.config_path,
                        )
                except Exception as exc:
                    self._send_json(500, {"error": str(exc)})
                    return
                self._send_json(200, result)
                return

            self._send_json(404, {"error": "Unknown endpoint"})

    return Handler


def create_server(host: str = "127.0.0.1", port: int = 8765, app: CompanionApp | None = None) -> ThreadingHTTPServer:
    instance = app or CompanionApp()
    return ThreadingHTTPServer((host, port), _make_handler(instance))


def main() -> None:
    server = create_server("127.0.0.1", 8765)
    print("Slayer Companion dashboard running at http://127.0.0.1:8765")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
