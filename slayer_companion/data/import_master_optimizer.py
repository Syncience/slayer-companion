"""Import verified Stages 1-2000 and Souls Data from Slayer Legend Master Optimizer JSON exports."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

STAGE_COLUMNS = [
    "stage", "region", "area", "zone", "mpw", "enemy_hp", "boss_hp", "boss_atk",
    "attack_speed", "miss", "accuracy", "gold_per_kill", "cube_per_kill",
    "exp_per_kill", "stone_prob", "equip_prob", "dice_earned", "gold_factor",
    "ad_gold", "idle_gold", "idle_exp", "idle_cubes", "idle_stones",
    "idle_dice", "idle_soul", "idle_diamond", "source",
]

SOUL_COLUMNS = [
    "id", "stage_main", "soul_type", "soul_prob", "soul_amount", "stage_start", "source",
]


def _num(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    s = str(val).strip().replace(",", "").replace("%", "")
    if not s or s == "-":
        return default
    try:
        return float(s)
    except ValueError:
        return default


def _cell(row: list[Any], idx: int) -> str:
    if idx < 0 or idx >= len(row) or row[idx] is None:
        return ""
    return str(row[idx]).strip()


def _load_json(path: Path) -> list[list[Any]]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def import_master_optimizer(src_dir: Path, out_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows1 = _load_json(src_dir / "stages_part1.json")
    rows2 = _load_json(src_dir / "stages_part2.json")
    all_rows = rows1 + rows2

    stages: list[dict[str, Any]] = []
    seen: set[int] = set()
    for r in all_rows:
        num_str = _cell(r, 0).replace(",", "")
        if not num_str.isdigit():
            continue
        stage_num = int(num_str)
        if stage_num <= 0 or stage_num in seen:
            continue
        seen.add(stage_num)

        area = _cell(r, 1)
        stage_name = _cell(r, 2)
        zone = _cell(r, 3)
        full_name = _cell(r, 4)
        region = area or full_name or f"STAGE NAME {stage_num}"
        mpw = int(round(_num(_cell(r, 5), 4.0)))
        equip_prob = _num(_cell(r, 8))
        gold_per_kill = _num(_cell(r, 9))
        exp_per_kill = _num(_cell(r, 10))
        cube_per_kill = _num(_cell(r, 11))
        gold_factor = _num(_cell(r, 12), 1.0)
        boss_atk = _num(_cell(r, 15))
        boss_hp = _num(_cell(r, 17))
        attack_speed = _num(_cell(r, 18), 0.6)
        enemy_hp = _num(_cell(r, 19))
        stone_prob = _num(_cell(r, 20))
        dice_earned = _num(_cell(r, 21), 20.0)
        idle_gold = _num(_cell(r, 22))
        idle_exp = _num(_cell(r, 23))
        idle_cubes = _num(_cell(r, 24))
        idle_stones = _num(_cell(r, 25))
        idle_dice = _num(_cell(r, 26))
        idle_soul = _num(_cell(r, 27))
        idle_diamond = _num(_cell(r, 28))
        miss = _num(_cell(r, 29))
        accuracy = _num(_cell(r, 30))

        # Preserve clean display label (avoid leading " - " on unnamed late stages)
        clean_area = stage_name if stage_name and stage_name != area else ""
        if not area and zone:
            region = f"Stage {stage_num}"

        stages.append({
            "stage": stage_num,
            "region": region,
            "area": clean_area,
            "zone": zone,
            "mpw": mpw,
            "enemy_hp": enemy_hp,
            "boss_hp": boss_hp,
            "boss_atk": boss_atk,
            "attack_speed": attack_speed,
            "miss": miss,
            "accuracy": accuracy,
            "gold_per_kill": gold_per_kill,
            "cube_per_kill": cube_per_kill,
            "exp_per_kill": exp_per_kill,
            "stone_prob": stone_prob,
            "equip_prob": equip_prob,
            "dice_earned": dice_earned,
            "gold_factor": gold_factor,
            "ad_gold": 0.0,
            "idle_gold": idle_gold,
            "idle_exp": idle_exp,
            "idle_cubes": idle_cubes,
            "idle_stones": idle_stones,
            "idle_dice": idle_dice,
            "idle_soul": idle_soul,
            "idle_diamond": idle_diamond,
            "source": "master_optimizer_verified",
        })

    stages.sort(key=lambda x: x["stage"])

    soul_rows = _load_json(src_dir / "souls.json")
    souls: list[dict[str, Any]] = []
    seen_main: set[int] = set()
    for r in soul_rows[1:]:
        id_s = _cell(r, 0).replace(",", "")
        main_s = _cell(r, 1).replace(",", "")
        if not id_s.isdigit() or not main_s.isdigit():
            continue
        stage_main = int(main_s)
        if stage_main <= 0 or stage_main in seen_main:
            continue
        seen_main.add(stage_main)
        souls.append({
            "id": int(id_s),
            "stage_main": stage_main,
            "soul_type": int(round(_num(_cell(r, 2)))),
            "soul_prob": _num(_cell(r, 3), 1.0),
            "soul_amount": _num(_cell(r, 4)),
            "stage_start": int(round(_num(_cell(r, 5), (stage_main - 1) * 20 + 1))),
            "source": "master_optimizer_verified",
        })
    souls.sort(key=lambda x: x["stage_main"])

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "stagedata.json").write_text(json.dumps(stages, indent=2), encoding="utf-8")
    (out_dir / "souldata.json").write_text(json.dumps(souls, indent=2), encoding="utf-8")

    with (out_dir / "stagedata.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=STAGE_COLUMNS)
        w.writeheader()
        w.writerows(stages)

    with (out_dir / "souldata.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SOUL_COLUMNS)
        w.writeheader()
        w.writerows(souls)

    return stages, souls


def main() -> None:
    parser = argparse.ArgumentParser(description="Import Master Optimizer Stage & Souls JSON into slayer_companion/data.")
    parser.add_argument("--src", type=Path, required=True, help="Directory with stages_part1.json, stages_part2.json, souls.json")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent, help="Output data directory")
    args = parser.parse_args()

    stages, souls = import_master_optimizer(args.src, args.out)
    print(f"Imported STAGEDATA: {len(stages)} stages (max={stages[-1]['stage']})")
    print(f"  Stage 790: {stages[789]['region']} {stages[789]['zone']}, mpw={stages[789]['mpw']}, cube={stages[789]['cube_per_kill']}, idle_cubes={stages[789]['idle_cubes']}")
    print(f"  Stage 795: {stages[794]['region']} {stages[794]['zone']}, mpw={stages[794]['mpw']}, cube={stages[794]['cube_per_kill']}, idle_cubes={stages[794]['idle_cubes']}, idle_soul={stages[794]['idle_soul']}")
    print(f"  Stage 2000: mpw={stages[-1]['mpw']}, cube={stages[-1]['cube_per_kill']}, gf={stages[-1]['gold_factor']}")
    print(f"Imported SOULDATA: {len(souls)} rows (max stage_main={souls[-1]['stage_main']})")


if __name__ == "__main__":
    main()
