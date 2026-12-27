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
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .adb_collector import discover_adb_binary, is_power_save_screen

VERIFIED_COORDS_900X1600: dict[str, tuple[int, int]] = {
    "rift_back": (102, 1510),
    "rift_enter": (450, 1285),
    "rift_mult_1": (198, 1125),
    "rift_mult_5": (450, 1125),
    "rift_mult_10": (702, 1125),
    "rift_popup_dismiss": (450, 300),
    "rift_popular_skills": (680, 1510),
    "rift_battle_setup": (810, 1510),
    "rift_diff_prev": (248, 902),
    "rift_diff_next": (652, 902),
    "stage_map_btn": (265, 145),
    "stage_790_move": (702, 890),
    "menu_adventure": (675, 1540),
    "power_save_btn": (450, 1350),
    "power_save_unlock_start": (450, 1050),
    "power_save_unlock_end": (450, 1500),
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


def _capture_png_bytes(adb: str, serial: str) -> bytes:
    tmp = Path(tempfile.gettempdir()) / "sl_wake_check.png"
    subprocess.run(
        [adb, "-s", serial, "shell", "screencap", "-p", "/sdcard/sl_cap.png"],
        check=True,
        capture_output=True,
        timeout=10,
    )
    subprocess.run(
        [adb, "-s", serial, "pull", "/sdcard/sl_cap.png", str(tmp)],
        check=True,
        capture_output=True,
        timeout=10,
    )
    return tmp.read_bytes()


def ensure_screen_awake(
    adb: str,
    serial: str,
    max_attempts: int = 2,
    width: int = 900,
    height: int = 1600,
) -> bool:
    """Keep Android awake and unlock Slayer Legend Power-Saving Mode if active."""
    subprocess.run(
        [adb, "-s", serial, "shell", "svc", "power", "stayon", "true"],
        capture_output=True,
        timeout=8,
        check=False,
    )
    png = _capture_png_bytes(adb, serial)
    if not is_power_save_screen(png):
        return True

    sx = width / 900.0
    sy = height / 1600.0
    x1, y1 = VERIFIED_COORDS_900X1600["power_save_unlock_start"]
    x2, y2 = VERIFIED_COORDS_900X1600["power_save_unlock_end"]
    for _ in range(max_attempts):
        subprocess.run(
            [
                adb, "-s", serial, "shell", "input", "swipe",
                str(int(round(x1 * sx))), str(int(round(y1 * sy))),
                str(int(round(x2 * sx))), str(int(round(y2 * sy))),
                "350",
            ],
            check=True,
            timeout=10,
        )
        time.sleep(1.0)
        png = _capture_png_bytes(adb, serial)
        if not is_power_save_screen(png):
            return True
    return False


def build_rift_x10_plan(
    runs: int = 10,
    estimated_clear_s: float = 65.0,
    start_feathers: int | None = None,
    width: int = 900,
    height: int = 1600,
    native_x10: bool = True,
) -> dict[str, Any]:
    """Generate a deterministic Dimensional Rift plan using the verified native x1/x5/x10 popup."""
    runs = max(1, min(100, int(runs)))
    sx = width / 900.0
    sy = height / 1600.0

    def sc(key: str) -> tuple[int, int]:
        x, y = VERIFIED_COORDS_900X1600[key]
        return (int(round(x * sx)), int(round(y * sy)))

    if start_feathers is not None and start_feathers < runs:
        raise ValueError(f"Insufficient feathers: have {start_feathers}, requested {runs}")

    steps: list[RunStep] = []
    if native_x10 and runs in {1, 5, 10}:
        mult_key = f"rift_mult_{runs}"
        steps.append(RunStep(1, "tap", sc("rift_enter"), 1.0, "Open Dimensional Rift feather multiplier popup (1 / 5 / 10)"))
        steps.append(RunStep(1, "tap", sc(mult_key), 2.5, f"Select native x{runs} feather multiplier and enter"))
        steps.append(RunStep(1, "wait", None, float(estimated_clear_s), "Wait for Rift battle duration / result screen"))
        steps.append(RunStep(1, "tap", sc("rift_enter"), 2.0, "Dismiss result screen and return to Rift lobby"))
        return {
            "mode": f"dimensional_rift_native_x{runs}",
            "runs": runs,
            "feathers_required": runs,
            "estimated_total_min": round((estimated_clear_s + 5.5) / 60.0, 2),
            "resolution": f"{width}x{height}",
            "dry_run_default": True,
            "wake_guard": True,
            "steps": [s.to_dict() for s in steps],
        }

    for idx in range(1, runs + 1):
        steps.append(RunStep(idx, "tap", sc("rift_enter"), 1.0, f"Open feather popup for run {idx}/{runs}"))
        steps.append(RunStep(idx, "tap", sc("rift_mult_1"), 2.5, f"Select x1 feather for run {idx}/{runs}"))
        steps.append(RunStep(idx, "wait", None, float(estimated_clear_s), "Wait for Rift battle duration / result screen"))
        steps.append(RunStep(idx, "tap", sc("rift_enter"), 2.0, "Dismiss result / confirm return to Rift lobby"))

    return {
        "mode": "dimensional_rift_loop",
        "runs": runs,
        "feathers_required": runs,
        "estimated_total_min": round(runs * (estimated_clear_s + 5.5) / 60.0, 2),
        "resolution": f"{width}x{height}",
        "dry_run_default": True,
        "wake_guard": True,
        "steps": [s.to_dict() for s in steps],
    }


def execute_rift_plan(
    plan: dict[str, Any],
    serial: str = "127.0.0.1:5555",
    dry_run: bool = True,
    wake_guard: bool = True,
) -> dict[str, Any]:
    """Execute a rift x10 plan only when dry_run=False."""
    if dry_run:
        return {"status": "dry_run", "executed_steps": 0, "wake_guard": wake_guard, "plan": plan}

    adb = discover_adb_binary()
    if not adb:
        raise RuntimeError("ADB binary not found")
    subprocess.run([adb, "connect", serial], check=True, capture_output=True, timeout=10)

    executed = 0
    for step in plan["steps"]:
        if step["action"] == "tap" and step["coord"]:
            if wake_guard and not ensure_screen_awake(adb, serial):
                return {
                    "status": "aborted_power_save",
                    "executed_steps": executed,
                    "error": "Could not unlock in-game Power-Saving Mode",
                }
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
    parser.add_argument("--check-wake", action="store_true", help="Check/unlock Power-Saving Mode only without tapping game controls")
    parser.add_argument("--execute", action="store_true", help="Actually send ADB taps (otherwise dry-run)")
    args = parser.parse_args()

    if args.check_wake:
        adb = discover_adb_binary()
        if not adb:
            raise RuntimeError("ADB binary not found")
        subprocess.run([adb, "connect", args.serial], check=True, capture_output=True, timeout=10)
        awake = ensure_screen_awake(adb, args.serial)
        print(json.dumps({"status": "awake" if awake else "power_save_locked", "awake": awake}, indent=2))
        return

    plan = build_rift_x10_plan(runs=args.runs, estimated_clear_s=args.clear_s, start_feathers=args.feathers)
    out = execute_rift_plan(plan, serial=args.serial, dry_run=not args.execute, wake_guard=True)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
