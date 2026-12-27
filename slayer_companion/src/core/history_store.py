"""Thread-safe Clear Time history store with 4/10/18 MPW benchmark aggregation."""

from __future__ import annotations

import json
import statistics
import threading
from datetime import datetime, timezone
from pathlib import Path

from .models import ClearRecord, MpwBenchmark

DEFAULT_HISTORY_PATH = Path(__file__).resolve().parents[2] / "data" / "clear_history.json"

SEED_RECORDS = [
    ClearRecord(
        timestamp="2026-12-27T09:46:49+00:00",
        stage=795,
        mpw=4,
        clear_time_s=43.2,
        source="adb_live_sample",
        event_tag="Hot Time",
        notes="Live wave-bar pace sample on BlueStacks (121px -> 203px in 8.85s over 400px bar)",
    ),
]


class HistoryStore:
    def __init__(self, path: Path | None = None, seed_if_missing: bool = True) -> None:
        self.path = path or DEFAULT_HISTORY_PATH
        self._lock = threading.RLock()
        self._records: list[ClearRecord] = []
        self._load(seed_if_missing=seed_if_missing)

    def _load(self, seed_if_missing: bool) -> None:
        with self._lock:
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self._records = [ClearRecord.from_dict(item) for item in raw]
            elif seed_if_missing:
                self._records = list(SEED_RECORDS)
                self._save()
            else:
                self._records = []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = [r.to_dict() for r in self._records]
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def add_record(
        self,
        stage: int,
        mpw: int,
        clear_time_s: float,
        source: str = "manual",
        event_tag: str = "Normal",
        notes: str = "",
        timestamp: str | None = None,
    ) -> ClearRecord:
        if clear_time_s <= 0 or clear_time_s > 3600:
            raise ValueError(f"clear_time_s out of valid range: {clear_time_s}")
        rec = ClearRecord(
            timestamp=timestamp or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            stage=int(stage),
            mpw=int(mpw),
            clear_time_s=round(float(clear_time_s), 3),
            source=source,
            event_tag=event_tag,
            notes=notes,
        )
        with self._lock:
            self._records.append(rec)
            self._save()
        return rec

    def list_records(self, mpw: int | None = None, stage: int | None = None, limit: int = 200) -> list[ClearRecord]:
        with self._lock:
            items = list(self._records)
        if mpw is not None:
            items = [r for r in items if r.mpw == int(mpw)]
        if stage is not None:
            items = [r for r in items if r.stage == int(stage)]
        items.sort(key=lambda r: r.timestamp, reverse=True)
        return items[:limit]

    def avg_clear_time_for_stage(self, stage: int) -> tuple[float | None, int]:
        with self._lock:
            vals = [r.clear_time_s for r in self._records if r.stage == int(stage)]
        if not vals:
            return None, 0
        return round(statistics.mean(vals), 3), len(vals)

    def stage_summary(self) -> list[dict[str, object]]:
        with self._lock:
            by_stage: dict[int, list[ClearRecord]] = {}
            for r in self._records:
                by_stage.setdefault(r.stage, []).append(r)

        out: list[dict[str, object]] = []
        for st, recs in sorted(by_stage.items(), reverse=True):
            times = [r.clear_time_s for r in recs]
            out.append({
                "stage": st,
                "mpw": recs[-1].mpw,
                "run_count": len(times),
                "avg_clear_s": round(statistics.mean(times), 3),
                "median_clear_s": round(statistics.median(times), 3),
                "min_clear_s": round(min(times), 3),
                "max_clear_s": round(max(times), 3),
                "last_seen": max(r.timestamp for r in recs),
            })
        return out

    def mpw_benchmarks(self, brackets: tuple[int, ...] = (4, 10, 18)) -> list[MpwBenchmark]:
        with self._lock:
            records = list(self._records)
        out: list[MpwBenchmark] = []
        for mpw in brackets:
            subset = [r for r in records if r.mpw == mpw]
            if not subset:
                out.append(
                    MpwBenchmark(
                        mpw=mpw,
                        run_count=0,
                        stage_count=0,
                        avg_clear_s=None,
                        median_clear_s=None,
                        min_clear_s=None,
                        max_clear_s=None,
                    )
                )
                continue
            times = [r.clear_time_s for r in subset]
            stages = {r.stage for r in subset}
            out.append(
                MpwBenchmark(
                    mpw=mpw,
                    run_count=len(subset),
                    stage_count=len(stages),
                    avg_clear_s=round(statistics.mean(times), 3),
                    median_clear_s=round(statistics.median(times), 3),
                    min_clear_s=round(min(times), 3),
                    max_clear_s=round(max(times), 3),
                )
            )
        return out
