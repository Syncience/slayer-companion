"""Event-aware Smart Farming Advisor comparing 4 MPW vs 10 MPW vs 18 MPW."""

from __future__ import annotations

from .calculator import compute_offline_hunt, evaluate_stage, evaluate_stages, format_compact
from .dataset import SlayerDataset
from .history_store import HistoryStore
from .models import (
    AdvisorResult,
    EventBuffs,
    LiveCalibration,
    MpwBenchmark,
    PlayerProfile,
    StageCandidate,
    StageYield,
)

# Relative clear-time estimate multipliers when a player has measured one MPW bracket
# but not yet timed another nearby bracket. Users can override these by logging real runs.
DEFAULT_MPW_TIME_FACTOR: dict[int, float] = {
    4: 1.00,
    10: 1.18,
    18: 1.38,
}

METRIC_ATTR_MAP: dict[str, tuple[str, str]] = {
    "cubes": ("cubes_per_min", "Cubes/min"),
    "gold": ("gold_per_min", "Gold/min"),
    "exp": ("exp_per_min", "EXP/min"),
    "souls": ("souls_per_min", "Souls/min"),
    "equip": ("equip_per_min", "Equip/min"),
    "diamonds": ("diamonds_per_min", "Diamonds/min"),
    "stones": ("stones_per_min", "Stones/min"),
    "overall": ("score_overall", "Overall Score"),
}


def resolve_objective(goal: str, events: EventBuffs) -> tuple[str, str]:
    normalized = (goal or "auto_event").lower().strip()
    if normalized != "auto_event" and normalized in METRIC_ATTR_MAP:
        return normalized, f"Manual Target: {METRIC_ATTR_MAP[normalized][1]}"

    # Event-priority detection
    if events.cube_mult >= 2.0:
        return "cubes", f"{events.cube_mult:g}x Cube Event Mode"
    if events.gold_mult >= 2.0 and events.gold_mult >= events.exp_mult:
        return "gold", f"{events.gold_mult:g}x Gold Event Mode"
    if events.exp_mult >= 2.0:
        return "exp", f"{events.exp_mult:g}x EXP Event Mode"
    if events.equip_mult >= 2.0:
        return "equip", f"{events.equip_mult:g}x Equipment Event Mode"
    if events.soul_mult >= 2.0:
        return "souls", f"{events.soul_mult:g}x Soul Event Mode"
    return "overall", "Balanced Farming Mode"


def _estimate_clear_time(
    target_mpw: int,
    anchor_clear_s: float,
    anchor_mpw: int,
) -> float:
    base_4 = anchor_clear_s / DEFAULT_MPW_TIME_FACTOR.get(anchor_mpw, 1.0)
    return round(base_4 * DEFAULT_MPW_TIME_FACTOR.get(target_mpw, 1.2), 2)


def _metric_value(y: StageYield, objective: str) -> float:
    attr = METRIC_ATTR_MAP.get(objective, METRIC_ATTR_MAP["overall"])[0]
    return float(getattr(y, attr))


def build_advisor_report(
    dataset: SlayerDataset,
    profile: PlayerProfile,
    events: EventBuffs,
    history: HistoryStore,
    calibration: LiveCalibration | None = None,
    goal: str = "auto_event",
    brackets: tuple[int, ...] = (4, 10, 18),
) -> AdvisorResult:
    objective, event_mode_label = resolve_objective(goal, events)
    metric_label = METRIC_ATTR_MAP[objective][1]

    benchmarks = history.mpw_benchmarks(brackets)
    bench_by_mpw: dict[int, MpwBenchmark] = {b.mpw: b for b in benchmarks}

    # Determine anchor clear time from history (prefer the bracket with most recent runs, fallback 4 MPW = 43.2s)
    anchor_mpw = 4
    anchor_clear_s = 43.2
    for b in benchmarks:
        if b.avg_clear_s is not None and b.run_count > 0:
            anchor_mpw = b.mpw
            anchor_clear_s = b.avg_clear_s
            break

    # Build candidate list: top 2 stages per MPW bracket <= max_stage
    raw_stages = dataset.find_top_stages_per_mpw(
        max_stage=profile.max_stage,
        mpw_targets=brackets,
        per_bracket=2,
        lookback=200,
    )
    candidates: list[StageCandidate] = []
    time_sources: dict[int, str] = {}
    for st in raw_stages:
        avg_s, cnt = history.avg_clear_time_for_stage(st.stage)
        if avg_s is not None and cnt > 0:
            candidates.append(StageCandidate(stage=st.stage, clear_time_s=avg_s, farm_time_min=60.0))
            time_sources[st.stage] = f"measured ({cnt} runs)"
        elif bench_by_mpw[st.mpw].avg_clear_s is not None:
            est = bench_by_mpw[st.mpw].avg_clear_s or 45.0
            candidates.append(StageCandidate(stage=st.stage, clear_time_s=est, farm_time_min=60.0))
            time_sources[st.stage] = f"avg {st.mpw} MPW history"
        else:
            est = _estimate_clear_time(st.mpw, anchor_clear_s, anchor_mpw)
            candidates.append(StageCandidate(stage=st.stage, clear_time_s=est, farm_time_min=60.0))
            time_sources[st.stage] = "estimated (needs timing)"

    # Ensure the player's exact max_stage is always represented if missing
    if all(c.stage != profile.max_stage for c in candidates):
        ms = dataset.get_stage(profile.max_stage)
        avg_s, cnt = history.avg_clear_time_for_stage(ms.stage)
        t_val = avg_s if avg_s is not None else _estimate_clear_time(ms.mpw, anchor_clear_s, anchor_mpw)
        candidates.append(StageCandidate(stage=ms.stage, clear_time_s=t_val, farm_time_min=60.0))
        time_sources[ms.stage] = f"measured ({cnt} runs)" if avg_s is not None else "estimated (needs timing)"

    evaluated = evaluate_stages(
        dataset,
        profile,
        candidates,
        events=events,
        calibration=calibration,
        time_sources=time_sources,
    )
    evaluated.sort(key=lambda y: _metric_value(y, objective), reverse=True)
    winner = evaluated[0]
    winner_val = _metric_value(winner, objective)

    # Best candidate per requested MPW bracket
    best_by_mpw: dict[int, StageYield] = {}
    for y in evaluated:
        if y.mpw in bench_by_mpw:
            if y.mpw not in best_by_mpw or _metric_value(y, objective) > _metric_value(best_by_mpw[y.mpw], objective):
                best_by_mpw[y.mpw] = y

    # Compute break-even clear time for each MPW bracket vs the winner
    for mpw, b in bench_by_mpw.items():
        if mpw not in best_by_mpw:
            continue
        by = best_by_mpw[mpw]
        b.best_stage_for_metric = by.stage
        b.best_metric_per_min = round(_metric_value(by, objective), 4)
        if mpw == winner.mpw:
            b.breakeven_vs_winner_s = by.clear_time_s
        elif objective != "overall" and winner_val > 0:
            # Yield per min is K / clear_time_s, so K_by = by_val * by.clear_time_s
            k_by = _metric_value(by, objective) * by.clear_time_s
            b.breakeven_vs_winner_s = round(k_by / winner_val, 2)
        else:
            b.breakeven_vs_winner_s = None

    runner_up = next((y for y in evaluated[1:] if y.mpw != winner.mpw), evaluated[1] if len(evaluated) > 1 else None)
    adv_pct = 0.0
    if runner_up is not None and _metric_value(runner_up, objective) > 0:
        adv_pct = round((winner_val / _metric_value(runner_up, objective) - 1.0) * 100.0, 1)

    # Build actionable break-even note (Thai)
    if objective != "overall" and 18 in best_by_mpw and 4 in best_by_mpw:
        y18 = best_by_mpw[18]
        y4 = best_by_mpw[4]
        k18 = _metric_value(y18, objective) * y18.clear_time_s
        k4 = _metric_value(y4, objective) * y4.clear_time_s
        if k4 > 0:
            be_18_vs_4 = round(y4.clear_time_s * (k18 / k4), 1)
            breakeven_note = (
                f"ด่าน {y18.stage} (18 MPW) จะชนะด่าน {y4.stage} (4 MPW) ในด้าน {metric_label} "
                f"ตราบใดที่เวลา Clear Time ไม่เกิน {be_18_vs_4:.1f} วินาที/รอบ "
                f"(ตอนนี้เทียบที่ {y4.clear_time_s:.1f} วินาที/รอบ สำหรับ 4 MPW)"
            )
        else:
            breakeven_note = "ไม่มีข้อมูลเพียงพอสำหรับคำนวณจุดคุ้มทุน"
    else:
        breakeven_note = (
            f"แนะนำเปรียบเทียบเวลาจริงของทั้ง 4 / 10 / 18 MPW เพื่อหาจุดคุ้มทุนที่แม่นยำที่สุดสำหรับโหมด {event_mode_label}"
        )

    # Compare Active vs Offline Hunt (per minute)
    offline_60 = compute_offline_hunt(
        dataset,
        PlayerProfile(**{**profile.to_dict(), "idle_time_min": 60.0}),
        events=events,
        calibration=calibration,
    )
    if objective == "cubes":
        off_pm = offline_60.cube_gain / 60.0
    elif objective == "gold":
        off_pm = offline_60.gold_gain / 60.0
    elif objective == "exp":
        off_pm = offline_60.exp_gain / 60.0
    elif objective == "souls":
        off_pm = offline_60.soul_gain / 60.0
    elif objective == "diamonds":
        off_pm = offline_60.diamond_gain / 60.0
    elif objective == "stones":
        off_pm = offline_60.stone_gain / 60.0
    else:
        off_pm = 0.0

    if off_pm > 0 and objective != "overall":
        ratio = winner_val / off_pm
        if ratio >= 1.0:
            offline_verdict = (
                f"ฟาร์มเปิดจอชนะ Offline Hunt {ratio:.2f}x "
                f"({format_compact(winner_val)}/นาที vs {format_compact(off_pm)}/นาที)"
            )
        else:
            offline_verdict = (
                f"Offline Hunt คุ้มกว่า {1.0 / ratio:.2f}x หาก Clear Time เกินค่าที่ประเมิน"
            )
    else:
        offline_verdict = "ฟาร์มเปิดจอให้ประสิทธิภาพรวมสูงกว่า Offline Hunt เมื่อจับเวลา Clear Time เสถียร"

    if objective == "cubes":
        headline = f"Recommended: Stage {winner.stage} ({winner.mpw} MPW) for {event_mode_label}"
        summary_th = (
            f"ช่วงกิจกรรม {event_mode_label} ควรฟาร์มด่าน {winner.stage} ({winner.mpw} MPW) "
            f"จะได้ประมาณ {format_compact(winner.cubes_per_min)} Cubes/นาที "
            f"({format_compact(winner.cubes_per_min * 60)}/ชั่วโมง)"
        )
        checklist = [
            "เปิด Ductility (Cube) Scroll Blessing และใส่ Spirit/สกิลเคลียร์หมู่ (AoE) เพื่อลดเวลา Clear Time ของด่าน 18 MPW",
            f"จับเวลาจริงด่าน {winner.stage} อย่างน้อย 3 รอบผ่าน ADB Tracker เพื่อยืนยันว่าไม่เกินจุดคุ้มทุน",
            "หากต้อง AFK หรือปิดจอเกิน 1 ชั่วโมง ให้เทียบค่า Cubes/ชม. กับ Offline Hunt ก่อนออกเกม",
        ]
    else:
        headline = f"Recommended: Stage {winner.stage} ({winner.mpw} MPW) for {metric_label}"
        val_fmt = f"{winner_val:.2f}" if objective == "overall" else f"{format_compact(winner_val)}/min"
        summary_th = (
            f"โหมด {event_mode_label} แนะนำด่าน {winner.stage} ({winner.mpw} MPW) "
            f"ผลลัพธ์ {metric_label}: {val_fmt}"
        )
        checklist = [
            f"เปิด Scroll Blessing ให้ตรงกับเป้าหมาย {metric_label} และเช็กเวลาบัฟคงเหลือก่อนปล่อยฟาร์มยาว",
            f"บันทึก Clear Time จริงของด่าน 4 / 10 / 18 MPW ใน ClearHistory เพื่อปรับค่าแนะนำให้ตรงกับตัวละครจริง",
            "Sync ข้อมูลล่าสุดขึ้น Google Sheet v2 เพื่อเก็บประวัติเทียบความก้าวหน้า",
        ]

    if runner_up is not None and adv_pct > 0:
        summary_th += f" (เหนือกว่า {runner_up.mpw} MPW ด่าน {runner_up.stage} ประมาณ +{adv_pct:.1f}%)"

    candidate_rows = []
    for y in evaluated:
        row = y.to_dict()
        row["metric_value"] = round(_metric_value(y, objective), 4)
        row["is_winner"] = y.stage == winner.stage
        candidate_rows.append(row)

    return AdvisorResult(
        objective=objective,
        event_mode_label=event_mode_label,
        headline=headline,
        summary_th=summary_th,
        recommended_stage=winner.stage,
        recommended_mpw=winner.mpw,
        recommended_clear_s=winner.clear_time_s,
        recommended_time_source=winner.time_source,
        recommended_metric_per_min=round(winner_val, 4),
        advantage_pct_vs_runner_up=adv_pct,
        breakeven_note_th=breakeven_note,
        offline_verdict_th=offline_verdict,
        mpw_benchmarks=benchmarks,
        candidate_table=candidate_rows,
        action_checklist_th=checklist,
    )


def verify_stage_pair_breakeven(
    dataset: SlayerDataset,
    profile: PlayerProfile,
    stage_a: int,
    clear_a_s: float,
    stage_b: int,
    events: EventBuffs | None = None,
    calibration: LiveCalibration | None = None,
    metric: str = "cubes",
) -> float:
    """Compute exact max clear_time_s for stage_b to tie stage_a on `metric`."""
    ya = evaluate_stage(dataset, profile, StageCandidate(stage_a, clear_a_s), events, calibration)
    yb_1s = evaluate_stage(dataset, profile, StageCandidate(stage_b, 1.0), events, calibration)
    va = _metric_value(ya, metric)
    vb_1s = _metric_value(yb_1s, metric)
    if va <= 0:
        return 0.0
    return round(vb_1s / va, 3)
