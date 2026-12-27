"""Create and synchronize the clean 5-tab Google Sheet v2 via the `gsheets` CLI."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from ..core import (
    EventBuffs,
    HistoryStore,
    LiveCalibration,
    PlayerProfile,
    SlayerDataset,
    StageCandidate,
    load_default_dataset,
)

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "sheet_config.json"
DEFAULT_TITLE = "Slayer Legend Stage Calculator v2"


def _run_gsheets(args: list[str], timeout: int = 90) -> str:
    cmd = ["gsheets", *args]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"gsheets {' '.join(args)} failed ({res.returncode}): {res.stderr.strip()} {res.stdout.strip()}")
    return res.stdout.strip()


def load_sheet_config(config_path: Path | None = None) -> dict[str, Any]:
    path = config_path or DEFAULT_CONFIG_PATH
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_sheet_config(cfg: dict[str, Any], config_path: Path | None = None) -> None:
    path = config_path or DEFAULT_CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def _stage_matrix(dataset: SlayerDataset) -> list[list[Any]]:
    header = [
        "STAGE NO.", "REGION", "AREA", "ZONE", "MPW", "ENEMY HP", "BOSS HP", "BOSS ATK",
        "ATK SPD", "MISS", "ACCURACY", "GOLD PER KILL", "CUBE PER KILL", "EXP PER KILL",
        "STONE PROB", "EQUIP PROB", "DICE", "GOLD FACTOR", "AD GOLD", "IDLE GOLD",
        "IDLE EXP", "IDLE CUBES", "IDLE STONES", "IDLE DICE", "IDLE SOUL", "IDLE DIAMOND",
        "SOURCE",
    ]
    rows: list[list[Any]] = [header]
    for s_num in range(1, dataset.max_stage + 1):
        s = dataset.get_stage(s_num)
        rows.append([
            s.stage, s.region, s.area, s.zone, s.mpw, s.enemy_hp, s.boss_hp, s.boss_atk,
            s.attack_speed, s.miss, s.accuracy, s.gold_per_kill, s.cube_per_kill, s.exp_per_kill,
            s.stone_prob, s.equip_prob, s.dice_earned, s.gold_factor, s.ad_gold, s.idle_gold,
            s.idle_exp, s.idle_cubes, s.idle_stones, s.idle_dice, s.idle_soul, s.idle_diamond,
            s.source,
        ])
    return rows


def _soul_matrix(dataset: SlayerDataset) -> list[list[Any]]:
    header = ["ID", "STAGE MAIN", "SOUL TYPE", "SOUL PROB", "SOUL AMOUNT", "STAGE START", "SOURCE"]
    rows: list[list[Any]] = [header]
    for main in range(1, dataset.max_soul_main + 1):
        s = dataset.souls[main]
        rows.append([s.id, s.stage_main, s.soul_type, s.soul_prob, s.soul_amount, s.stage_start, s.source])
    return rows


def _history_matrix(history: HistoryStore) -> list[list[Any]]:
    rows: list[list[Any]] = [
        ["TIMESTAMP", "STAGE", "MPW", "CLEAR TIME (s)", "SOURCE", "EVENT TAG", "NOTES", "", "MPW BENCHMARK", "AVG CLEAR (s)", "RUNS"],
    ]
    recs = history.list_records(limit=500)
    summary_rows = [
        ["4 MPW", '=IFERROR(AVERAGEIF($C$2:$C$500,4,$D$2:$D$500),"N/A")', '=COUNTIF($C$2:$C$500,4)'],
        ["10 MPW", '=IFERROR(AVERAGEIF($C$2:$C$500,10,$D$2:$D$500),"N/A")', '=COUNTIF($C$2:$C$500,10)'],
        ["18 MPW", '=IFERROR(AVERAGEIF($C$2:$C$500,18,$D$2:$D$500),"N/A")', '=COUNTIF($C$2:$C$500,18)'],
    ]
    for i in range(max(len(recs), 3)):
        left = (
            [recs[i].timestamp, recs[i].stage, recs[i].mpw, recs[i].clear_time_s, recs[i].source, recs[i].event_tag, recs[i].notes]
            if i < len(recs)
            else ["", "", "", "", "", "", ""]
        )
        right = summary_rows[i] if i < 3 else ["", "", ""]
        rows.append([*left, "", *right])
    return rows


def _calculator_matrix(
    profile: PlayerProfile,
    events: EventBuffs,
    calibration: LiveCalibration,
    candidates: list[StageCandidate],
) -> list[list[Any]]:
    c_padded = list(candidates[:5])
    while len(c_padded) < 5:
        c_padded.append(StageCandidate(stage=0, clear_time_s=60.0, farm_time_min=60.0))

    # Build 36 rows x 10 cols (A..J)
    grid: list[list[Any]] = [["" for _ in range(10)] for _ in range(36)]

    # Title banner
    grid[0][0] = "SLAYER LEGEND STAGE & EVENT CALCULATOR v2"
    grid[1][0] = "Blue cells = editable inputs | Live Calibration enabled | Master Optimizer Stages 1-2000 & Souls 1-150"

    # Block A: Player Profile (A4:C16) -> 0-based rows 3..15
    grid[3][0] = "PLAYER PROFILE"
    grid[3][1] = "VALUE"
    grid[3][2] = "UNIT / PARTNER"
    prof_rows = [
        ("Max Stage Reached", profile.max_stage, "stage"),
        ("Extra Gold %", profile.extra_gold_pct, "%"),
        ("Extra EXP %", profile.extra_exp_pct, "%"),
        ("Zeke's Wisdom %", profile.zeke_wisdom_pct, "%"),
        ("Companion Soul %", profile.companion_soul_pct, "%"),
        ("TODD Level / Partner", profile.todd_level, bool(profile.todd_partner)),
        ("LUGA Level / Partner", profile.luga_level, bool(profile.luga_partner)),
        ("Gold Blessing (3x)", bool(profile.gold_blessing), "scroll"),
        ("EXP Blessing (3x)", bool(profile.exp_blessing), "scroll"),
        ("Cube Blessing (3x)", bool(profile.cube_blessing), "scroll"),
        ("Equip Blessing (2x)", bool(profile.equip_blessing), "scroll"),
        ("Offline Time (min)", profile.idle_time_min, "min"),
    ]
    for idx, (label, val, unit) in enumerate(prof_rows, start=4):
        grid[idx][0] = label
        grid[idx][1] = val
        grid[idx][2] = unit

    # Block B: Event Buffs (A18:C23) -> 0-based rows 17..22
    grid[17][0] = "EVENT BUFFS (1=Normal, 2=2x)"
    grid[17][1] = "MULT"
    grid[17][2] = "UNIT"
    ev_rows = [
        ("Cube Event Mult", events.cube_mult, "x"),
        ("Gold Event Mult", events.gold_mult, "x"),
        ("EXP Event Mult", events.exp_mult, "x"),
        ("Equip Event Mult", events.equip_mult, "x"),
        ("Soul Event Mult", events.soul_mult, "x"),
    ]
    for idx, (label, val, unit) in enumerate(ev_rows, start=18):
        grid[idx][0] = label
        grid[idx][1] = val
        grid[idx][2] = unit

    # Block C: Live Calibration (A25:C32) -> 0-based rows 24..31
    grid[24][0] = "LIVE CALIBRATION (ADB)"
    grid[24][1] = "VALUE"
    grid[24][2] = "TYPE"
    cal_rows = [
        ("Use Live Calibration", bool(calibration.enabled), "toggle"),
        ("Ref Stage", calibration.ref_stage, "stage"),
        ("Observed Gold / Kill", calibration.observed_gold_per_kill, "live"),
        ("Observed EXP / Kill", calibration.observed_exp_per_kill, "live"),
        ("Effective Gold Mult", "=MATHS!B11", "auto"),
        ("Effective EXP Mult", "=MATHS!B12", "auto"),
        ("Active Calc Mode", '=IF(AND(B26=TRUE,B28>0,B29>0),"LIVE CALIBRATED","THEORETICAL")', "status"),
    ]
    for idx, (label, val, typ) in enumerate(cal_rows, start=25):
        grid[idx][0] = label
        grid[idx][1] = val
        grid[idx][2] = typ

    # Block D: Best Stage Summary (E4:G16) -> cols 4..6, 0-based rows 3..15
    grid[3][4] = "BEST STAGE SUMMARY (AUTO)"
    grid[3][5] = "WINNER"
    grid[3][6] = "BEST RATE / NOTE"
    summary_labels = [
        ("BEST GOLD", "=MATHS!B40", "=MATHS!C40"),
        ("BEST EXP", "=MATHS!B41", "=MATHS!C41"),
        ("BEST CUBES", "=MATHS!B42", "=MATHS!C42"),
        ("BEST STONES", "=MATHS!B43", "=MATHS!C43"),
        ("BEST DIAMONDS", "=MATHS!B44", "=MATHS!C44"),
        ("BEST SOULS", "=MATHS!B45", "=MATHS!C45"),
        ("BEST EQUIPMENT", "=MATHS!B46", "=MATHS!C46"),
        ("BEST GOLD & EXP", "=MATHS!B47", "=MATHS!C47"),
        ("BEST MISC", "=MATHS!B48", "=MATHS!C48"),
        ("BEST OVERALL", "=MATHS!B49", "=MATHS!C49"),
        ("EVENT ADVISOR", "=MATHS!B51", "=MATHS!C51"),
        (
            "4/10/18 AVG CLEAR (s)",
            '=IFERROR(TEXT(AVERAGEIF(ClearHistory!C2:C500,4,ClearHistory!D2:D500),"0.0"),"N/A")&" / "&IFERROR(TEXT(AVERAGEIF(ClearHistory!C2:C500,10,ClearHistory!D2:D500),"0.0"),"N/A")&" / "&IFERROR(TEXT(AVERAGEIF(ClearHistory!C2:C500,18,ClearHistory!D2:D500),"0.0"),"N/A")',
            "from ClearHistory",
        ),
    ]
    for idx, (lbl, f1, f2) in enumerate(summary_labels, start=4):
        grid[idx][4] = lbl
        grid[idx][5] = f1
        grid[idx][6] = f2

    # Block F: Offline Hunt Rewards (I4:J14) -> cols 8..9, 0-based rows 3..13
    grid[3][8] = "OFFLINE HUNT REWARDS"
    grid[3][9] = "VALUE"
    offline_rows = [
        ("Stage Name", '=IFERROR(INDEX(STAGEDATA!B2:B2001,MATCH(B5,STAGEDATA!A2:A2001,0)),"N/A")'),
        ("Idle Time (min)", "=B16"),
        ("Gold Gain", "=MATHS!B55"),
        ("EXP Gain", "=MATHS!B56"),
        ("Cube Gain", "=MATHS!B57"),
        ("Stone Gain", "=MATHS!B58"),
        ("Soul Gain", "=MATHS!B59"),
        ("Dice Gain", "=MATHS!B60"),
        ("Diamond Gain", "=MATHS!B61"),
        ("Active/Offline Cube x", "=IFERROR(MAX(F27:J27)/(J9/MAX(1,B16)*60),0)"),
    ]
    for idx, (lbl, form) in enumerate(offline_rows, start=4):
        grid[idx][8] = lbl
        grid[idx][9] = form

    # Block E: 5-Stage Side-by-Side Comparison (E18:J35) -> cols 4..9, 0-based rows 17..34
    grid[17][4] = "SIDE-BY-SIDE STAGE COMPARISON (5 SLOTS: 4 / 10 / 18 MPW)"
    headers = ["METRIC", "SLOT 1", "SLOT 2", "SLOT 3", "SLOT 4", "SLOT 5"]
    for j, h in enumerate(headers):
        grid[18][4 + j] = h

    grid[19][4] = "STAGE NUMBER"
    grid[20][4] = "CLEAR TIME (s)"
    grid[21][4] = "FARM TIME (min)"
    for j, cand in enumerate(c_padded):
        grid[19][5 + j] = cand.stage
        grid[20][5 + j] = cand.clear_time_s
        grid[21][5 + j] = cand.farm_time_min

    # Live linked rows pulling from MATHS columns B..F
    maths_cols = ["B", "C", "D", "E", "F"]
    comp_rows = [
        ("MPW (Mobs/Wave)", 16),
        ("SOUL TYPE", 19),
        ("GOLD (Total)", 30),
        ("EXP (Total)", 31),
        ("CUBES (Total)", 32),
        ("STONES (Total)", 33),
        ("DIAMONDS (Total)", 34),
        ("SOULS (Total)", 35),
        ("EQUIPMENT (Total)", 36),
        ("SCORE: GOLD + EXP", 37),
        ("SCORE: MISC", 38),
        ("SCORE: OVERALL", 39),
        ("DATA SOURCE", 20),
    ]
    for offset, (lbl, m_row) in enumerate(comp_rows, start=22):
        grid[offset][4] = lbl
        for j, mc in enumerate(maths_cols):
            grid[offset][5 + j] = f"=MATHS!{mc}{m_row}"

    return grid


def _maths_matrix() -> list[list[Any]]:
    # 62 rows x 10 cols (A..J)
    grid: list[list[Any]] = [["" for _ in range(10)] for _ in range(62)]

    grid[0][0] = "PARAMETER"
    grid[0][1] = "VALUE"
    grid[0][3] = "SPIRIT LEVEL"
    grid[0][4] = "BONUS"
    grid[0][6] = "SCROLL BLESSING"
    grid[0][7] = "MULT"

    # Spirit skill lookup table (D2:E7)
    spirit_tbl = [("NA", 0.0), ("I", 0.10), ("II", 0.22), ("III", 0.35), ("IV", 0.50), ("V", 0.80)]
    for idx, (lvl, bonus) in enumerate(spirit_tbl, start=1):
        grid[idx][3] = lvl
        grid[idx][4] = bonus

    # Scroll blessing multipliers (G2:H5)
    scroll_tbl = [
        ("GOLD", "=IF(Calculator!B12,3,1)"),
        ("EXP", "=IF(Calculator!B13,3,1)"),
        ("CUBES", "=IF(Calculator!B14,3,1)"),
        ("EQUIP", "=IF(Calculator!B15,2,1)"),
    ]
    for idx, (lbl, form) in enumerate(scroll_tbl, start=1):
        grid[idx][6] = lbl
        grid[idx][7] = form

    # Parameters & Effective Multipliers (A2:B12)
    params = [
        ("Max Stage", "=Calculator!B5"),
        ("Stage Gold Factor (Prev)", "=IFERROR(INDEX(STAGEDATA!$R$2:$R$2001,MATCH(MAX(1,B2-1),STAGEDATA!$A$2:$A$2001,0)),1)"),
        ("Extra Gold", "=Calculator!B6/100"),
        ("Extra EXP", "=Calculator!B7/100"),
        ("Zeke Wisdom", "=Calculator!B8/100"),
        ("Companion Soul", "=Calculator!B9/100"),
        ("TODD Buff", "=IFERROR(IF(Calculator!C10=TRUE,INDEX($E$2:$E$7,MATCH(Calculator!B10,$D$2:$D$7,0))*1.1,INDEX($E$2:$E$7,MATCH(Calculator!B10,$D$2:$D$7,0))),0)"),
        ("LUGA Buff", "=IFERROR(IF(Calculator!C11=TRUE,INDEX($E$2:$E$7,MATCH(Calculator!B11,$D$2:$D$7,0))*1.1,INDEX($E$2:$E$7,MATCH(Calculator!B11,$D$2:$D$7,0))),0)"),
        ("Theo Gold Mult", "=H2*B3*(1+B4)*(1+B8)"),
        ("Effective Gold Mult", "=IF(AND(Calculator!B26=TRUE,Calculator!B28>0),IFERROR(Calculator!B28/INDEX(STAGEDATA!$L$2:$L$2001,MATCH(Calculator!B27,STAGEDATA!$A$2:$A$2001,0)),B10),B10)"),
        ("Effective EXP Mult", "=IF(AND(Calculator!B26=TRUE,Calculator!B29>0),IFERROR(Calculator!B29/INDEX(STAGEDATA!$N$2:$N$2001,MATCH(Calculator!B27,STAGEDATA!$A$2:$A$2001,0)),H3*(1+B5)*(1+B9)),H3*(1+B5)*(1+B9))"),
    ]
    for idx, (lbl, form) in enumerate(params, start=1):
        grid[idx][0] = lbl
        grid[idx][1] = form

    # Slot table header (row 14 -> index 13)
    grid[13][0] = "METRIC"
    calc_cols = ["F", "G", "H", "I", "J"]
    m_cols = ["B", "C", "D", "E", "F"]
    for j in range(5):
        grid[13][1 + j] = f"SLOT {j + 1}"

    # Row labels (rows 15..39 -> indices 14..38)
    row_labels = {
        15: "STAGE",
        16: "MPW",
        17: "CLEAR TIME (s)",
        18: "FARM TIME (min)",
        19: "SOUL NAME",
        20: "SOURCE",
        21: "BASE GOLD",
        22: "BASE CUBE",
        23: "BASE EXP",
        24: "BASE STONE PROB",
        25: "BASE EQUIP PROB",
        26: "BASE SOUL PROB",
        27: "BASE SOUL AMT",
        28: "GOLD / MIN",
        29: "EXP / MIN",
        30: "GOLD TOTAL",
        31: "EXP TOTAL",
        32: "CUBES TOTAL",
        33: "STONES TOTAL",
        34: "DIAMONDS TOTAL",
        35: "SOULS TOTAL",
        36: "EQUIP TOTAL",
        37: "SCORE GOLD+EXP",
        38: "SCORE MISC",
        39: "SCORE OVERALL",
    }
    for r, lbl in row_labels.items():
        grid[r - 1][0] = lbl

    for j, (cc, mc) in enumerate(zip(calc_cols, m_cols)):
        col = 1 + j
        grid[14][col] = f"=Calculator!{cc}20"
        grid[15][col] = f"=IF({mc}15=0,0,IFERROR(INDEX(STAGEDATA!$E$2:$E$2001,MATCH({mc}15,STAGEDATA!$A$2:$A$2001,0)),0))"
        grid[16][col] = f"=MAX(1,Calculator!{cc}21)"
        grid[17][col] = f"=MAX(0,Calculator!{cc}22)"
        grid[18][col] = (
            f'=IF({mc}15=0,"",IFERROR(IF(INDEX(STAGEDATA!$A$2:$A$2001,MATCH({mc}15,STAGEDATA!$A$2:$A$2001,0))>0,'
            f'IF(INDEX(SOULDATA!$C$2:$C$151,MATCH(ROUNDUP({mc}15/20,0),SOULDATA!$B$2:$B$151,0))=13,"SOUL GREEN",'
            f'IF(INDEX(SOULDATA!$C$2:$C$151,MATCH(ROUNDUP({mc}15/20,0),SOULDATA!$B$2:$B$151,0))=14,"SOUL BLUE",'
            f'IF(INDEX(SOULDATA!$C$2:$C$151,MATCH(ROUNDUP({mc}15/20,0),SOULDATA!$B$2:$B$151,0))=15,"SOUL RED",""))),""),""))'
        )
        grid[19][col] = f'=IF({mc}15=0,"",IFERROR(INDEX(STAGEDATA!$AA$2:$AA$2001,MATCH({mc}15,STAGEDATA!$A$2:$A$2001,0)),""))'
        grid[20][col] = f"=IF({mc}15=0,0,IFERROR(INDEX(STAGEDATA!$L$2:$L$2001,MATCH({mc}15,STAGEDATA!$A$2:$A$2001,0)),0))"
        grid[21][col] = f"=IF({mc}15=0,0,IFERROR(INDEX(STAGEDATA!$M$2:$M$2001,MATCH({mc}15,STAGEDATA!$A$2:$A$2001,0)),0))"
        grid[22][col] = f"=IF({mc}15=0,0,IFERROR(INDEX(STAGEDATA!$N$2:$N$2001,MATCH({mc}15,STAGEDATA!$A$2:$A$2001,0)),0))"
        grid[23][col] = f"=IF({mc}15=0,0,IFERROR(INDEX(STAGEDATA!$O$2:$O$2001,MATCH({mc}15,STAGEDATA!$A$2:$A$2001,0))*0.01,0))"
        grid[24][col] = f"=IF({mc}15=0,0,IFERROR(INDEX(STAGEDATA!$P$2:$P$2001,MATCH({mc}15,STAGEDATA!$A$2:$A$2001,0))*0.01,0))"
        grid[25][col] = f"=IF({mc}15=0,0,IFERROR(INDEX(SOULDATA!$D$2:$D$151,MATCH(ROUNDUP({mc}15/20,0),SOULDATA!$B$2:$B$151,0))*0.01,0))"
        grid[26][col] = f"=IF({mc}15=0,0,IFERROR(INDEX(SOULDATA!$E$2:$E$151,MATCH(ROUNDUP({mc}15/20,0),SOULDATA!$B$2:$B$151,0)),0))"
        # Gold/min & EXP/min
        grid[27][col] = f"=IF({mc}15=0,0,{mc}21*$B$11*Calculator!$B$20*({mc}16*10+10)*60/{mc}17)"
        grid[28][col] = f"=IF({mc}15=0,0,{mc}23*$B$12*Calculator!$B$21*({mc}16*10+10)*60/{mc}17)"
        # Totals for farm_time_min
        grid[29][col] = f"=IF({mc}15=0,0,{mc}28*{mc}18)"
        grid[30][col] = f"=IF({mc}15=0,0,{mc}29*{mc}18)"
        grid[31][col] = f"=IF({mc}15=0,0,$H$4*{mc}22*({mc}16*10+1)*(60/{mc}17)*(1+$B$6)*0.1*Calculator!$B$19*{mc}18)"
        grid[32][col] = f"=IF({mc}15=0,0,{mc}24*({mc}16*10+1)*(60/{mc}17)*5.5*{mc}18)"
        grid[33][col] = f"=IF({mc}15=0,0,((({mc}16*10+1)*(60/{mc}17)*10/500)+100/3600)*{mc}18)"
        grid[34][col] = f"=IF({mc}15=0,0,{mc}26*({mc}16*10)*(60/{mc}17)*{mc}27*(1+$B$7)*Calculator!$B$23*{mc}18)"
        grid[35][col] = f"=IF({mc}15=0,0,$H$5*({mc}16*10+1)*{mc}25*(60/{mc}17)*Calculator!$B$22*{mc}18)"
        # Dynamic normalized scores (100% formulas, zero hardcoded numbers)
        grid[36][col] = f"=IF({mc}15=0,0,IFERROR({mc}30/MAX($B$30:$F$30),0)+IFERROR({mc}31/MAX($B$31:$F$31),0))"
        grid[37][col] = (
            f"=IF({mc}15=0,0,IFERROR({mc}32/MAX($B$32:$F$32),0)+IFERROR({mc}33/MAX($B$33:$F$33),0)+"
            f"IFERROR({mc}34/MAX($B$34:$F$34),0)+IFERROR({mc}35/MAX($B$35:$F$35),0))"
        )
        grid[38][col] = f"=IF({mc}15=0,0,{mc}37+{mc}38)"

    # Summary winners via INDEX/MATCH (rows 40..51 -> indices 39..50)
    winners = [
        (40, "BEST GOLD", 30),
        (41, "BEST EXP", 31),
        (42, "BEST CUBES", 32),
        (43, "BEST STONES", 33),
        (44, "BEST DIAMONDS", 34),
        (45, "BEST SOULS", 35),
        (46, "BEST EQUIP", 36),
        (47, "BEST GOLD+EXP", 37),
        (48, "BEST MISC", 38),
        (49, "BEST OVERALL", 39),
    ]
    for r, lbl, src_row in winners:
        grid[r - 1][0] = lbl
        grid[r - 1][1] = f'=IF(MAX($B${src_row}:$F${src_row})<=0,"N/A","STAGE "&INDEX($B$15:$F$15,1,MATCH(MAX($B${src_row}:$F${src_row}),$B${src_row}:$F${src_row},0)))'
        grid[r - 1][2] = f"=IFERROR(MAX($B${src_row}:$F${src_row}),0)"

    # Event-aware advisor formula (row 51 -> index 50)
    grid[50][0] = "EVENT ADVISOR"
    grid[50][1] = (
        '=IF(Calculator!B19>=2,B42&" (2x Cube: prefer 18 MPW)",'
        'IF(AND(Calculator!B20>=2,Calculator!B20>=Calculator!B21),B40&" (2x Gold)",'
        'IF(Calculator!B21>=2,B41&" (2x EXP)",'
        'IF(Calculator!B22>=2,B46&" (2x Equip)",'
        'IF(Calculator!B23>=2,B45&" (2x Soul)",B49&" (Balanced)")))))'
    )
    grid[50][2] = (
        '=IF(Calculator!B19>=2,"18 MPW maximizes cube drops",'
        'IF(Calculator!B20>=2,"Fast clears maximize gold/min",'
        'IF(Calculator!B21>=2,"Fast clears maximize EXP/min","Normal balanced mode")))'
    )

    # Offline Hunt formulas (rows 55..61 -> indices 54..60)
    offline = [
        (55, "OFFLINE GOLD", "=IFERROR(INDEX(STAGEDATA!$T$2:$T$2001,MATCH($B$2,STAGEDATA!$A$2:$A$2001,0))*(1+$B$4)*Calculator!$B$20*Calculator!$B$16,0)"),
        (56, "OFFLINE EXP", "=IFERROR(INDEX(STAGEDATA!$U$2:$U$2001,MATCH($B$2,STAGEDATA!$A$2:$A$2001,0))*(1+$B$5)*Calculator!$B$21*Calculator!$B$16,0)"),
        (57, "OFFLINE CUBES", "=IFERROR(INDEX(STAGEDATA!$V$2:$V$2001,MATCH($B$2,STAGEDATA!$A$2:$A$2001,0))*(1+$B$6)*Calculator!$B$19*Calculator!$B$16,0)"),
        (58, "OFFLINE STONES", "=IFERROR(ROUNDDOWN(INDEX(STAGEDATA!$W$2:$W$2001,MATCH($B$2,STAGEDATA!$A$2:$A$2001,0))*Calculator!$B$16/4,0)*4,0)"),
        (59, "OFFLINE SOULS", "=IFERROR(INDEX(STAGEDATA!$Y$2:$Y$2001,MATCH($B$2,STAGEDATA!$A$2:$A$2001,0))*(1+$B$7)*Calculator!$B$23*Calculator!$B$16,0)"),
        (60, "OFFLINE DICE", "=IFERROR(INDEX(STAGEDATA!$X$2:$X$2001,MATCH($B$2,STAGEDATA!$A$2:$A$2001,0))*Calculator!$B$16,0)"),
        (61, "OFFLINE DIAMONDS", "=IFERROR(INDEX(STAGEDATA!$Z$2:$Z$2001,MATCH($B$2,STAGEDATA!$A$2:$A$2001,0))*Calculator!$B$16,0)"),
    ]
    for r, lbl, form in offline:
        grid[r - 1][0] = lbl
        grid[r - 1][1] = form

    return grid


def _batch_write(spreadsheet_id: str, ops: list[dict[str, Any]]) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(ops, tf)
        tmp_path = Path(tf.name)
    try:
        _run_gsheets(["mutate", "batch", spreadsheet_id, "-f", str(tmp_path)], timeout=120)
    finally:
        tmp_path.unlink(missing_ok=True)


def _format_sheet_v2(spreadsheet_id: str, sheet_ids: dict[str, int]) -> None:
    calc_id = sheet_ids["Calculator"]
    maths_id = sheet_ids["MATHS"]
    hist_id = sheet_ids["ClearHistory"]

    cmds: list[list[str]] = [
        # Merge Calculator banners
        ["mutate", "merge", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "0", "--end-row", "1", "--start-col", "0", "--end-col", "10"],
        ["mutate", "merge", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "1", "--end-row", "2", "--start-col", "0", "--end-col", "10"],
        ["mutate", "merge", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "17", "--end-row", "18", "--start-col", "4", "--end-col", "10"],
        # Title & Subtitle styling
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "0", "--end-row", "1", "--start-col", "0", "--end-col", "10", "--bold", "--align", "CENTER", "--bg-color", "#0F172A", "--fg-color", "#F8FAFC"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "1", "--end-row", "2", "--start-col", "0", "--end-col", "10", "--align", "CENTER", "--bg-color", "#1E293B", "--fg-color", "#CBD5E1"],
        # Section headers
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "3", "--end-row", "4", "--start-col", "0", "--end-col", "3", "--bold", "--bg-color", "#1E3A5F", "--fg-color", "#FFFFFF"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "17", "--end-row", "18", "--start-col", "0", "--end-col", "3", "--bold", "--bg-color", "#7C2D12", "--fg-color", "#FFFFFF"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "24", "--end-row", "25", "--start-col", "0", "--end-col", "3", "--bold", "--bg-color", "#14532D", "--fg-color", "#FFFFFF"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "3", "--end-row", "4", "--start-col", "4", "--end-col", "7", "--bold", "--bg-color", "#1E3A5F", "--fg-color", "#FFFFFF"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "3", "--end-row", "4", "--start-col", "8", "--end-col", "10", "--bold", "--bg-color", "#334155", "--fg-color", "#FFFFFF"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "17", "--end-row", "18", "--start-col", "4", "--end-col", "10", "--bold", "--align", "CENTER", "--bg-color", "#0F172A", "--fg-color", "#F8FAFC"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "18", "--end-row", "19", "--start-col", "4", "--end-col", "10", "--bold", "--align", "CENTER", "--bg-color", "#334155", "--fg-color", "#F8FAFC"],
        # Editable blue input highlights
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "4", "--end-row", "16", "--start-col", "1", "--end-col", "2", "--bg-color", "#DBEAFE", "--fg-color", "#1E3A8A"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "9", "--end-row", "11", "--start-col", "2", "--end-col", "3", "--bg-color", "#DBEAFE", "--fg-color", "#1E3A8A"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "18", "--end-row", "23", "--start-col", "1", "--end-col", "2", "--bg-color", "#FFEDD5", "--fg-color", "#9A3412", "--bold"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "25", "--end-row", "29", "--start-col", "1", "--end-col", "2", "--bg-color", "#DCFCE7", "--fg-color", "#14532D"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "19", "--end-row", "22", "--start-col", "5", "--end-col", "10", "--bg-color", "#DBEAFE", "--fg-color", "#1E3A8A", "--bold"],
        # Advisor highlight row
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "14", "--end-row", "15", "--start-col", "4", "--end-col", "7", "--bg-color", "#FEF3C7", "--fg-color", "#92400E", "--bold"],
        # Score highlight row
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(calc_id), "--start-row", "33", "--end-row", "34", "--start-col", "4", "--end-col", "10", "--bg-color", "#E2E8F0", "--bold"],
        # Column widths
        ["mutate", "set-col-width", spreadsheet_id, "--sheet-id", str(calc_id), "--start-col", "0", "--end-col", "1", "--pixels", "185"],
        ["mutate", "set-col-width", spreadsheet_id, "--sheet-id", str(calc_id), "--start-col", "1", "--end-col", "2", "--pixels", "145"],
        ["mutate", "set-col-width", spreadsheet_id, "--sheet-id", str(calc_id), "--start-col", "2", "--end-col", "3", "--pixels", "105"],
        ["mutate", "set-col-width", spreadsheet_id, "--sheet-id", str(calc_id), "--start-col", "3", "--end-col", "4", "--pixels", "24"],
        ["mutate", "set-col-width", spreadsheet_id, "--sheet-id", str(calc_id), "--start-col", "4", "--end-col", "5", "--pixels", "175"],
        ["mutate", "set-col-width", spreadsheet_id, "--sheet-id", str(calc_id), "--start-col", "5", "--end-col", "10", "--pixels", "130"],
        # Data validations for Spirit Levels
        ["mutate", "data-validation", spreadsheet_id, "Calculator!B10:B11", "--values", "NA,I,II,III,IV,V"],
        # Headers on MATHS & ClearHistory
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(maths_id), "--start-row", "0", "--end-row", "1", "--start-col", "0", "--end-col", "8", "--bold", "--bg-color", "#0F172A", "--fg-color", "#FFFFFF"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(maths_id), "--start-row", "13", "--end-row", "14", "--start-col", "0", "--end-col", "6", "--bold", "--bg-color", "#1E3A5F", "--fg-color", "#FFFFFF"],
        ["mutate", "format", spreadsheet_id, "--sheet-id", str(hist_id), "--start-row", "0", "--end-row", "1", "--start-col", "0", "--end-col", "11", "--bold", "--bg-color", "#0F172A", "--fg-color", "#FFFFFF"],
        ["mutate", "freeze", spreadsheet_id, "--sheet-id", str(hist_id), "--rows", "1", "--cols", "0"],
    ]
    for args in cmds:
        _run_gsheets(args, timeout=60)


def create_spreadsheet_v2(
    title: str = DEFAULT_TITLE,
    dataset: SlayerDataset | None = None,
    history: HistoryStore | None = None,
    profile: PlayerProfile | None = None,
    events: EventBuffs | None = None,
    calibration: LiveCalibration | None = None,
    candidates: list[StageCandidate] | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    ds = dataset or load_default_dataset()
    hs = history or HistoryStore()
    prof = profile or PlayerProfile()
    ev = events or EventBuffs()
    cal = calibration or LiveCalibration()
    cands = candidates or [
        StageCandidate(795, 43.2, 60.0),   # 4 MPW (measured live pace)
        StageCandidate(790, 59.6, 60.0),   # 18 MPW
        StageCandidate(768, 51.0, 60.0),   # 10 MPW
        StageCandidate(659, 67.773, 60.0), # 18 MPW legacy baseline
        StageCandidate(662, 57.744, 60.0), # 10 MPW legacy baseline
    ]

    raw = _run_gsheets(["mutate", "create", "--title", title, "--json"])
    created = json.loads(raw)
    spreadsheet_id = created.get("spreadsheetId") or created.get("id")
    if not spreadsheet_id:
        raise RuntimeError(f"Could not parse spreadsheetId from: {raw}")

    # Rename initial Sheet1 -> Calculator, add MATHS, ClearHistory, STAGEDATA, SOULDATA
    info = json.loads(_run_gsheets(["readonly", "list-sheets", spreadsheet_id, "--json"]))
    first_sheet_id = info[0]["sheetId"] if isinstance(info, list) else info["sheets"][0]["sheetId"]
    _run_gsheets(["mutate", "rename-sheet", spreadsheet_id, "--sheet-id", str(first_sheet_id), "--title", "Calculator"])
    for tab in ["MATHS", "ClearHistory", "STAGEDATA", "SOULDATA"]:
        _run_gsheets(["mutate", "add-sheet", spreadsheet_id, "--title", tab])

    sheets_meta = json.loads(_run_gsheets(["readonly", "list-sheets", spreadsheet_id, "--json"]))
    sheet_list = sheets_meta if isinstance(sheets_meta, list) else sheets_meta.get("sheets", [])
    sheet_ids = {s["title"]: int(s["sheetId"]) for s in sheet_list}

    # Upload STAGEDATA in chunks of 300 rows (RAW to preserve exact numeric precision)
    stage_rows = _stage_matrix(ds)
    chunk_size = 300
    for i in range(0, len(stage_rows), chunk_size):
        chunk = stage_rows[i : i + chunk_size]
        start_r = i + 1
        end_r = i + len(chunk)
        _batch_write(spreadsheet_id, [{
            "op": "write",
            "range": f"STAGEDATA!A{start_r}:AA{end_r}",
            "data": chunk,
            "value_input": "RAW",
        }])

    # Upload SOULDATA (76 rows including header)
    soul_rows = _soul_matrix(ds)
    _batch_write(spreadsheet_id, [{
        "op": "write",
        "range": f"SOULDATA!A1:G{len(soul_rows)}",
        "data": soul_rows,
        "value_input": "RAW",
    }])

    # Upload ClearHistory, MATHS, Calculator
    hist_rows = _history_matrix(hs)
    calc_rows = _calculator_matrix(prof, ev, cal, cands)
    maths_rows = _maths_matrix()

    _batch_write(spreadsheet_id, [
        {"op": "write", "range": f"ClearHistory!A1:K{len(hist_rows)}", "data": hist_rows, "value_input": "USER_ENTERED"},
        {"op": "write", "range": f"MATHS!A1:J{len(maths_rows)}", "data": maths_rows, "value_input": "USER_ENTERED"},
        {"op": "write", "range": f"Calculator!A1:J{len(calc_rows)}", "data": calc_rows, "value_input": "USER_ENTERED"},
    ])

    _format_sheet_v2(spreadsheet_id, sheet_ids)

    cfg = {
        "spreadsheet_id": spreadsheet_id,
        "spreadsheet_url": f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit",
        "title": title,
        "sheet_ids": sheet_ids,
    }
    save_sheet_config(cfg, config_path=config_path)
    return cfg


def sync_to_spreadsheet_v2(
    spreadsheet_id: str | None = None,
    history: HistoryStore | None = None,
    profile: PlayerProfile | None = None,
    events: EventBuffs | None = None,
    calibration: LiveCalibration | None = None,
    candidates: list[StageCandidate] | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    cfg = load_sheet_config(config_path)
    sid = spreadsheet_id or cfg.get("spreadsheet_id")
    if not sid:
        return create_spreadsheet_v2(
            history=history,
            profile=profile,
            events=events,
            calibration=calibration,
            candidates=candidates,
            config_path=config_path,
        )

    hs = history or HistoryStore()
    prof = profile or PlayerProfile()
    ev = events or EventBuffs()
    cal = calibration or LiveCalibration()
    cands = candidates or [
        StageCandidate(795, 43.2, 60.0),
        StageCandidate(790, 59.6, 60.0),
        StageCandidate(768, 51.0, 60.0),
        StageCandidate(659, 67.773, 60.0),
        StageCandidate(662, 57.744, 60.0),
    ]

    hist_rows = _history_matrix(hs)
    calc_rows = _calculator_matrix(prof, ev, cal, cands)
    _batch_write(sid, [
        {"op": "clear", "range": "ClearHistory!A2:G500"},
        {"op": "write", "range": f"ClearHistory!A1:K{len(hist_rows)}", "data": hist_rows, "value_input": "USER_ENTERED"},
        {"op": "write", "range": "Calculator!A5:C16", "data": [r[:3] for r in calc_rows[4:16]], "value_input": "USER_ENTERED"},
        {"op": "write", "range": "Calculator!A19:C23", "data": [r[:3] for r in calc_rows[18:23]], "value_input": "USER_ENTERED"},
        {"op": "write", "range": "Calculator!A26:C29", "data": [r[:3] for r in calc_rows[25:29]], "value_input": "USER_ENTERED"},
        {"op": "write", "range": "Calculator!F20:J22", "data": [r[5:10] for r in calc_rows[19:22]], "value_input": "USER_ENTERED"},
    ])
    return {
        "spreadsheet_id": sid,
        "spreadsheet_url": f"https://docs.google.com/spreadsheets/d/{sid}/edit",
        "synced_history_rows": len(hs.list_records(limit=500)),
    }


def export_payloads(out_dir: Path, spreadsheet_id: str | None = None) -> dict[str, Any]:
    """Export deterministic batch JSON payloads for bare `gsheets mutate batch` execution."""
    ds = load_default_dataset()
    hs = HistoryStore()
    prof = PlayerProfile()
    ev = EventBuffs()
    cal = LiveCalibration()
    cands = [
        StageCandidate(795, 43.2, 60.0),
        StageCandidate(790, 59.6, 60.0),
        StageCandidate(768, 51.0, 60.0),
        StageCandidate(659, 67.773, 60.0),
        StageCandidate(662, 57.744, 60.0),
    ]
    out_dir.mkdir(parents=True, exist_ok=True)
    files: list[str] = []

    stage_rows = _stage_matrix(ds)
    chunk_size = 300
    for idx, i in enumerate(range(0, len(stage_rows), chunk_size)):
        chunk = stage_rows[i : i + chunk_size]
        p = out_dir / f"stage_chunk_{idx}.json"
        p.write_text(json.dumps([{
            "op": "write",
            "range": f"STAGEDATA!A{i + 1}:AA{i + len(chunk)}",
            "data": chunk,
            "value_input": "RAW",
        }]), encoding="utf-8")
        files.append(str(p))

    soul_rows = _soul_matrix(ds)
    p_soul = out_dir / "souldata.json"
    p_soul.write_text(json.dumps([{
        "op": "write",
        "range": f"SOULDATA!A1:G{len(soul_rows)}",
        "data": soul_rows,
        "value_input": "RAW",
    }]), encoding="utf-8")
    files.append(str(p_soul))

    hist_rows = _history_matrix(hs)
    maths_rows = _maths_matrix()
    calc_rows = _calculator_matrix(prof, ev, cal, cands)
    p_core = out_dir / "core_tabs.json"
    p_core.write_text(json.dumps([
        {"op": "write", "range": f"ClearHistory!A1:K{len(hist_rows)}", "data": hist_rows, "value_input": "USER_ENTERED"},
        {"op": "write", "range": f"MATHS!A1:J{len(maths_rows)}", "data": maths_rows, "value_input": "USER_ENTERED"},
        {"op": "write", "range": f"Calculator!A1:J{len(calc_rows)}", "data": calc_rows, "value_input": "USER_ENTERED"},
    ]), encoding="utf-8")
    files.append(str(p_core))

    if spreadsheet_id:
        save_sheet_config({
            "spreadsheet_id": spreadsheet_id,
            "spreadsheet_url": f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit",
            "title": DEFAULT_TITLE,
        })
    return {"out_dir": str(out_dir), "files": files}


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or sync Slayer Legend Google Sheet v2.")
    parser.add_argument("--create", action="store_true", help="Create a brand-new Google Sheet v2")
    parser.add_argument("--sync", action="store_true", help="Sync local state & ClearHistory into Sheet v2")
    parser.add_argument("--export-payloads", type=Path, help="Export batch JSON payloads to a directory")
    parser.add_argument("--spreadsheet-id", type=str, default=None, help="Existing spreadsheet ID to record")
    parser.add_argument("--title", default=DEFAULT_TITLE, help="Title when creating a new spreadsheet")
    args = parser.parse_args()

    if args.export_payloads:
        out = export_payloads(args.export_payloads, spreadsheet_id=args.spreadsheet_id)
    elif args.create:
        out = create_spreadsheet_v2(title=args.title)
    else:
        out = sync_to_spreadsheet_v2()
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
