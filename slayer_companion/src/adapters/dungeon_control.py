"""Opt-in safe ADB controller for Slayer Legend x10 Cube / Dimensional Rift runs.

Safety defaults:
- Strictly `--dry-run` unless the caller explicitly passes `--execute`.
- Never taps shop, summon, purchase, or diamond-spend controls.
- Verified portrait coordinate layout: 900x1600.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from dataclasses import asdict, dataclass
from typing import Any

from .adb_collector import discover_adb_binary

VERIFIED_COORDS_900X1600: dict[str, tuple[int, int]] = {
    "rift_back": (102, 1510),
    "rift_enter": (450, 1285),
    "rift_popular_skills": (680, 1510),
    "rift_battle_setup": (810, 1510),
    "rift_diff_prev": (248, 902),
    "rift_diff_next": (652, 902),
    "stage_map_btn": (295, 145),
    "menu_adventure": (675, 1540),
    "power_save_btn": (450, 1350),
}


@dataclass(slots=True)
class RunStep:
    run_index: int
    action: str
    coord: tuple[int, int] | None
    wait_s: float
    note: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_rift_x10_plan(
    runs: int = 10,
    estimated_clear_s: float = 65.0,
    start_feathers: int | None = None,
    width: int = 900,
    height: int = 1600,
) -> dict[str, Any]:
    """Generate a deterministic x10 Dimensional Rift control plan without touching the device."""
    runs = max(1, min(100, int(runs)))
    sx = width / 900.0
    sy = height / 1600.0

    def sc(key: str) -> tuple[int, int]:
        x, y = VERIFIED_COORDS_900X1600[key]
        return (int(round(x * sx)), int(round(y * sy)))

    if start_feathers is not None and start_feathers < runs:
        raise ValueError(f"Insufficient feathers: have {start_feathers}, requested {runs}")

    steps: list[RunStep] = []
    for idx in range(1, runs + 1):
        steps.append(RunStep(idx, "tap", sc("rift_enter"), 3.0, f"Enter Dimensional Rift run {idx}/{runs} (1 feather)"))
        steps.append(RunStep(idx, "wait", None, float(estimated_clear_s), "Wait for Rift battle duration / result screen"))
        steps.append(RunStep(idx, "tap", sc("rift_enter"), 2.0, "Dismiss result / confirm return to Rift lobby"))

    return {
        "mode": "dimensional_rift_x10",
        "runs": runs,
        "feathers_required": runs,
        "estimated_total_min": round(runs * (estimated_clear_s + 5.0) / 60.0, 2),
        "resolution": f"{width}x{height}",
        "dry_run_default": True,
        "steps": [s.to_dict() for s in steps],
    }


def execute_rift_plan(
    plan: dict[str, Any],
    serial: str = "127.0.0.1:5555",
    dry_run: bool = True,
) -> dict[str, Any]:
    """Execute a rift x10 plan only when dry_run=False."""
    if dry_run:
        return {"status": "dry_run", "executed_steps": 0, "plan": plan}

    adb = discover_adb_binary()
    if not adb:
        raise RuntimeError("ADB binary not found")
    subprocess.run([adb, "connect", serial], check=True, capture_output=True, timeout=10)

    executed = 0
    for step in plan["steps"]:
        if step["action"] == "tap" and step["coord"]:
            x, y = step["coord"]
            subprocess.run(
                [adb, "-s", serial, "shell", "input", "tap", str(x), str(y)],
                check=True,
                timeout=10,
            )
        time.sleep(float(step["wait_s"]))
        executed += 1

    return {"status": "completed", "executed_steps": executed, "runs": plan["runs"]}


def main() -> None:
    parser = argparse.ArgumentParser(description="Safe opt-in x10 Dimensional Rift control helper.")
    parser.add_argument("--runs", type=int, default=10, help="Number of Rift runs (default: 10)")
    parser.add_argument("--clear-s", type=float, default=65.0, help="Estimated wait per Rift run in seconds")
    parser.add_argument("--feathers", type=int, default=None, help="Optional current feather count guard")
    parser.add_argument("--serial", default="127.0.0.1:5555", help="ADB device serial")
    parser.add_argument("--execute", action="store_true", help="Actually send ADB taps (otherwise dry-run)")
    args = parser.parse_args()

    plan = build_rift_x10_plan(runs=args.runs, estimated_clear_s=args.clear_s, start_feathers=args.feathers)
    out = execute_rift_plan(plan, serial=args.serial, dry_run=not args.execute)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
