"""Extract STAGEDATA/SOULDATA from the original Slayer Legend sheet and expand to Stage 1500 / Soul Main 75."""

from __future__ import annotations

import csv
import io
import json
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

LEGACY_SHEET_URL = (
    "https://docs.google.com/spreadsheets/d/"
    "1Zc_Jr8buAZP7cNuunmDj3iBu3erSTa3fTPY9x26i8LQ/export?format=xlsx"
)
MPW_PATTERN_981_1000 = [
    4, 4, 16, 16, 10, 10, 10, 10, 18, 18,
    4, 4, 6, 6, 6, 6, 4, 4, 18, 18,
]
WAVE_GOLD_GROWTH = 1.00201
WAVE_EXP_GROWTH = 1.00105
TARGET_MAX_STAGE = 1500
TARGET_MAX_SOUL_MAIN = 75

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


def _to_float(val: str, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    try:
        return float(val)
    except ValueError:
        return default


def _parse_sheet_rows(z: zipfile.ZipFile, sheet_path: str, ss: list[str], ns: dict[str, str]) -> list[dict[str, str]]:
    root = ET.fromstring(z.read(sheet_path))
    rows_out: list[dict[str, str]] = []
    for row in root.findall(".//m:row", ns):
        d: dict[str, str] = {}
        for c in row.findall("m:c", ns):
            ref = c.attrib.get("r", "")
            col = "".join(ch for ch in ref if ch.isalpha())
            t = c.attrib.get("t")
            v = c.find("m:v", ns)
            val = v.text if v is not None and v.text is not None else ""
            if t == "s" and val.isdigit():
                val = ss[int(val)]
            d[col] = val
        if d:
            rows_out.append(d)
    return rows_out


def _resolve_sheet_paths(z: zipfile.ZipFile, ns: dict[str, str]) -> dict[str, str]:
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid_to_target: dict[str, str] = {}
    for rel in rels:
        rid = rel.attrib.get("Id", "")
        target = rel.attrib.get("Target", "").lstrip("/")
        if not target.startswith("xl/"):
            target = f"xl/{target}"
        rid_to_target[rid] = target

    name_to_path: dict[str, str] = {}
    r_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    for sheet in wb.findall(".//m:sheet", ns):
        name = sheet.attrib.get("name", "")
        rid = sheet.attrib.get(r_ns, "")
        if name and rid in rid_to_target:
            name_to_path[name] = rid_to_target[rid]
    return name_to_path


def extract_and_expand(out_dir: Path, xlsx_bytes: bytes | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if xlsx_bytes is None:
        with urllib.request.urlopen(LEGACY_SHEET_URL, timeout=30) as resp:
            xlsx_bytes = resp.read()

    z = zipfile.ZipFile(io.BytesIO(xlsx_bytes))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    ss: list[str] = []
    if "xl/sharedStrings.xml" in z.namelist():
        sroot = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in sroot.findall("m:si", ns):
            ss.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))

    paths = _resolve_sheet_paths(z, ns)
    raw_stage_rows = _parse_sheet_rows(z, paths["STAGEDATA"], ss, ns)
    raw_soul_rows = _parse_sheet_rows(z, paths["SOULDATA"], ss, ns)

    stages: list[dict[str, Any]] = []
    for r in raw_stage_rows[1:]:
        stage_num = int(round(_to_float(r.get("A", ""))))
        if stage_num <= 0:
            continue
        stages.append({
            "stage": stage_num,
            "region": r.get("B", "") or f"STAGE NAME {stage_num}",
            "area": r.get("C", ""),
            "zone": r.get("D", ""),
            "mpw": int(round(_to_float(r.get("E", "4"), 4.0))),
            "enemy_hp": _to_float(r.get("F", "0")),
            "boss_hp": _to_float(r.get("G", "0")),
            "boss_atk": _to_float(r.get("H", "0")),
            "attack_speed": _to_float(r.get("I", "0.6"), 0.6),
            "miss": _to_float(r.get("J", "0")),
            "accuracy": _to_float(r.get("K", "0")),
            "gold_per_kill": _to_float(r.get("L", "0")),
            "cube_per_kill": _to_float(r.get("M", "0")),
            "exp_per_kill": _to_float(r.get("N", "0")),
            "stone_prob": _to_float(r.get("O", "0")),
            "equip_prob": _to_float(r.get("P", "0")),
            "dice_earned": _to_float(r.get("Q", "20")),
            "gold_factor": _to_float(r.get("R", "1")),
            "ad_gold": _to_float(r.get("S", "0")),
            "idle_gold": _to_float(r.get("T", "0")),
            "idle_exp": _to_float(r.get("U", "0")),
            "idle_cubes": _to_float(r.get("V", "0")),
            "idle_stones": _to_float(r.get("W", "0")),
            "idle_dice": _to_float(r.get("X", "0")),
            "idle_soul": _to_float(r.get("Y", "0")),
            "idle_diamond": _to_float(r.get("Z", "5")),
            "source": "verified",
        })

    stages.sort(key=lambda x: x["stage"])
    s1000 = stages[-1]
    assert s1000["stage"] == 1000, f"Expected Stage 1000 last, got {s1000['stage']}"

    # Anchor ratios from Stage 1000 for smooth proportional extrapolation
    wave_gold_1000 = s1000["gold_per_kill"] * s1000["mpw"]
    wave_exp_1000 = s1000["exp_per_kill"] * s1000["mpw"]
    idle_gold_ratio = s1000["idle_gold"] / max(wave_gold_1000, 1.0)
    idle_exp_ratio = s1000["idle_exp"] / max(wave_exp_1000, 1.0)
    ad_gold_ratio = s1000["ad_gold"] / max(wave_gold_1000, 1.0)
    enemy_hp_growth = (stages[-1]["enemy_hp"] / stages[-11]["enemy_hp"]) ** (1.0 / 10.0)
    boss_atk_growth = (stages[-1]["boss_atk"] / stages[-11]["boss_atk"]) ** (1.0 / 10.0)
    boss_hp_ratio = s1000["boss_hp"] / max(s1000["enemy_hp"], 1.0)

    # Check Stage 981..1000 soul/stone/dice/diamond idle scaling
    idle_soul_growth = (
        stages[-1]["idle_soul"] / max(stages[-21]["idle_soul"], 1.0)
    ) ** (1.0 / 20.0) if stages[-21]["idle_soul"] > 0 else 1.04

    for stage in range(1001, TARGET_MAX_STAGE + 1):
        delta = stage - 1000
        mpw = MPW_PATTERN_981_1000[(stage - 981) % 20]
        wave_gold = wave_gold_1000 * (WAVE_GOLD_GROWTH ** delta)
        wave_exp = wave_exp_1000 * (WAVE_EXP_GROWTH ** delta)
        gold_per_kill = round(wave_gold / mpw, 2)
        exp_per_kill = round(wave_exp / mpw, 2)
        cube_per_kill = float(1310 + 10 * ((stage - 991) // 10))
        idle_cubes = float(14 * cube_per_kill)
        stone_prob = round(1.745 + 0.005 * ((stage - 991) // 20), 4)
        equip_prob = round(0.12 + 0.005 * ((stage - 981) // 200), 4)
        gold_factor = round(0.2 * (stage // 10) - 0.9, 2)
        enemy_hp = s1000["enemy_hp"] * (enemy_hp_growth ** delta)
        boss_hp = enemy_hp * boss_hp_ratio
        boss_atk = s1000["boss_atk"] * (boss_atk_growth ** delta)
        idle_gold = round(wave_gold * idle_gold_ratio, 2)
        idle_exp = round(wave_exp * idle_exp_ratio, 2)
        idle_stones = round(s1000["idle_stones"] * (stone_prob / max(s1000["stone_prob"], 0.001)), 4)
        idle_soul = round(s1000["idle_soul"] * (idle_soul_growth ** delta), 2)

        stages.append({
            "stage": stage,
            "region": f"STAGE NAME {stage}",
            "area": "Extrapolated",
            "zone": "",
            "mpw": mpw,
            "enemy_hp": enemy_hp,
            "boss_hp": boss_hp,
            "boss_atk": boss_atk,
            "attack_speed": s1000["attack_speed"],
            "miss": s1000["miss"],
            "accuracy": s1000["accuracy"],
            "gold_per_kill": gold_per_kill,
            "cube_per_kill": cube_per_kill,
            "exp_per_kill": exp_per_kill,
            "stone_prob": stone_prob,
            "equip_prob": equip_prob,
            "dice_earned": s1000["dice_earned"],
            "gold_factor": gold_factor,
            "ad_gold": round(wave_gold * ad_gold_ratio, 2),
            "idle_gold": idle_gold,
            "idle_exp": idle_exp,
            "idle_cubes": idle_cubes,
            "idle_stones": idle_stones,
            "idle_dice": s1000["idle_dice"],
            "idle_soul": idle_soul,
            "idle_diamond": s1000["idle_diamond"],
            "source": "extrapolated",
        })

    souls: list[dict[str, Any]] = []
    for r in raw_soul_rows[1:]:
        if not r.get("B"):
            continue
        stage_main = int(round(_to_float(r.get("B", "0"))))
        if stage_main <= 0:
            continue
        souls.append({
            "id": int(round(_to_float(r.get("A", "0")))),
            "stage_main": stage_main,
            "soul_type": int(round(_to_float(r.get("C", "13")))),
            "soul_prob": _to_float(r.get("D", "1.0"), 1.0),
            "soul_amount": round(_to_float(r.get("E", "0"))),
            "stage_start": int(round(_to_float(r.get("F", "1")))),
            "source": "verified",
        })

    souls.sort(key=lambda x: x["stage_main"])
    last_green = next(s["soul_amount"] for s in reversed(souls) if s["soul_type"] == 13)
    last_red = next(s["soul_amount"] for s in reversed(souls) if s["soul_type"] == 15)
    last_id = souls[-1]["id"]
    last_main = souls[-1]["stage_main"]
    assert last_main == 50, f"Expected Soul Main 50 last, got {last_main}"

    # Verified cycle from rows 45..50:
    # mod 0 -> Red (15) = Green * 1.2
    # mod 1 -> Green (13) = prev_Red * 2.5
    # mod 2 -> Blue (14) = Green * 1.1
    for main in range(last_main + 1, TARGET_MAX_SOUL_MAIN + 1):
        last_id += 1
        mod = main % 3
        if mod == 1:
            soul_type = 13
            amount = round(last_red * 2.5)
            last_green = amount
        elif mod == 2:
            soul_type = 14
            amount = round(last_green * 1.1)
        else:
            soul_type = 15
            amount = round(last_green * 1.2)
            last_red = amount

        souls.append({
            "id": last_id,
            "stage_main": main,
            "soul_type": soul_type,
            "soul_prob": 1.0,
            "soul_amount": amount,
            "stage_start": (main - 1) * 20 + 1,
            "source": "extrapolated",
        })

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


if __name__ == "__main__":
    data_dir = Path(__file__).resolve().parent
    stages, souls = extract_and_expand(data_dir)
    verified_s = sum(1 for s in stages if s["source"] == "verified")
    extrap_s = sum(1 for s in stages if s["source"] == "extrapolated")
    print(f"STAGEDATA: {len(stages)} total ({verified_s} verified, {extrap_s} extrapolated)")
    print(f"  Stage 795: mpw={stages[794]['mpw']}, gold={stages[794]['gold_per_kill']}, exp={stages[794]['exp_per_kill']}, cube={stages[794]['cube_per_kill']}")
    print(f"  Stage 1000: mpw={stages[999]['mpw']}, gold={stages[999]['gold_per_kill']}, cube={stages[999]['cube_per_kill']}, gf={stages[999]['gold_factor']}")
    print(f"  Stage 1001: mpw={stages[1000]['mpw']}, gold={stages[1000]['gold_per_kill']}, cube={stages[1000]['cube_per_kill']}, gf={stages[1000]['gold_factor']}")
    print(f"  Stage 1500: mpw={stages[1499]['mpw']}, gold={stages[1499]['gold_per_kill']}, cube={stages[1499]['cube_per_kill']}, gf={stages[1499]['gold_factor']}")
    print(f"SOULDATA: {len(souls)} total (last main={souls[-1]['stage_main']}, type={souls[-1]['soul_type']}, amt={souls[-1]['soul_amount']})")
