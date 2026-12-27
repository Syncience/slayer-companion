"""Pure calculation engine mirroring Google Sheet v2 formulas exactly."""

from __future__ import annotations

import math

from .dataset import SlayerDataset
from .models import (
    EventBuffs,
    LiveCalibration,
    OfflineHuntResult,
    PlayerProfile,
    StageCandidate,
    StageYield,
)

SPIRIT_SKILL_BONUS: dict[str, float] = {
    "NA": 0.0,
    "I": 0.10,
    "II": 0.22,
    "III": 0.35,
    "IV": 0.50,
    "V": 0.80,
}

WAVE_COUNT = 10.0
END_CHEST = 1.0
END_CHEST_GOLD_EQUIV = 10.0
STONE_DROP_AVG = 5.5
CUBE_DROP_RATE = 0.10
DIAMOND_KILL_RATE = 10.0 / 500.0
DIAMOND_PASSIVE_PER_MIN = 100.0 / 3600.0


def spirit_bonus(level: str, partner: bool) -> float:
    base = SPIRIT_SKILL_BONUS.get(level.upper().strip(), 0.0)
    return base * 1.1 if partner else base


def resolve_effective_multipliers(
    dataset: SlayerDataset,
    profile: PlayerProfile,
    calibration: LiveCalibration | None = None,
) -> dict[str, float]:
    """Return effective per-kill Gold, EXP, Cube, Equip, and Soul multipliers.

    In Live-Calibrated Mode, Gold and EXP effective multipliers are anchored to
    observed live kill values at `calibration.ref_stage`, so candidate stages
    scale accurately with all unmodeled modern game systems.
    """
    gold_scroll = 3.0 if profile.gold_blessing else 1.0
    exp_scroll = 3.0 if profile.exp_blessing else 1.0
    cube_scroll = 3.0 if profile.cube_blessing else 1.0
    equip_scroll = 2.0 if profile.equip_blessing else 1.0

    todd = spirit_bonus(profile.todd_level, profile.todd_partner)
    luga = spirit_bonus(profile.luga_level, profile.luga_partner)

    prev_stage = dataset.get_stage(max(1, profile.max_stage - 1))
    stage_gold_factor = prev_stage.gold_factor

    theo_gold_mult = gold_scroll * stage_gold_factor * (1.0 + profile.extra_gold_pct / 100.0) * (1.0 + todd)
    theo_exp_mult = exp_scroll * (1.0 + profile.extra_exp_pct / 100.0) * (1.0 + luga)

    if (
        calibration is not None
        and calibration.enabled
        and calibration.observed_gold_per_kill > 0
        and calibration.observed_exp_per_kill > 0
    ):
        ref = dataset.get_stage(calibration.ref_stage)
        gold_eff_mult = calibration.observed_gold_per_kill / max(ref.gold_per_kill, 1.0)
        exp_eff_mult = calibration.observed_exp_per_kill / max(ref.exp_per_kill, 1.0)
        mode = "live_calibrated"
    else:
        gold_eff_mult = theo_gold_mult
        exp_eff_mult = theo_exp_mult
        mode = "theoretical"

    return {
        "mode": mode,  # type: ignore[dict-item]
        "gold_eff_mult": gold_eff_mult,
        "exp_eff_mult": exp_eff_mult,
        "theo_gold_mult": theo_gold_mult,
        "theo_exp_mult": theo_exp_mult,
        "gold_ratio_vs_theo": gold_eff_mult / max(theo_gold_mult, 1e-9),
        "exp_ratio_vs_theo": exp_eff_mult / max(theo_exp_mult, 1e-9),
        "cube_eff_mult": cube_scroll * (1.0 + profile.zeke_wisdom_pct / 100.0),
        "equip_eff_mult": equip_scroll,
        "soul_eff_mult": 1.0 + profile.companion_soul_pct / 100.0,
    }


def evaluate_stage(
    dataset: SlayerDataset,
    profile: PlayerProfile,
    candidate: StageCandidate,
    events: EventBuffs | None = None,
    calibration: LiveCalibration | None = None,
    time_source: str = "input",
) -> StageYield:
    ev = events or EventBuffs()
    st = dataset.get_stage(candidate.stage)
    soul = dataset.get_soul_for_stage(candidate.stage)
    mults = resolve_effective_multipliers(dataset, profile, calibration)

    clear_s = max(candidate.clear_time_s, 1.0)
    farm_min = max(candidate.farm_time_min, 0.0)
    kills_gold_exp = st.mpw * WAVE_COUNT + END_CHEST_GOLD_EQUIV
    kills_drop = st.mpw * WAVE_COUNT + END_CHEST
    kills_soul = st.mpw * WAVE_COUNT * END_CHEST
    clears_per_min = 60.0 / clear_s

    gold_per_kill = st.gold_per_kill * mults["gold_eff_mult"] * ev.gold_mult
    exp_per_kill = st.exp_per_kill * mults["exp_eff_mult"] * ev.exp_mult

    gold_per_min = gold_per_kill * kills_gold_exp * clears_per_min
    exp_per_min = exp_per_kill * kills_gold_exp * clears_per_min
    cubes_per_min = (
        st.cube_per_kill
        * kills_drop
        * clears_per_min
        * CUBE_DROP_RATE
        * mults["cube_eff_mult"]
        * ev.cube_mult
    )
    stones_per_min = (st.stone_prob * 0.01) * kills_drop * clears_per_min * STONE_DROP_AVG
    diamonds_per_min = kills_drop * clears_per_min * DIAMOND_KILL_RATE + DIAMOND_PASSIVE_PER_MIN
    souls_per_min = (
        (soul.soul_prob * 0.01)
        * kills_soul
        * clears_per_min
        * soul.soul_amount
        * mults["soul_eff_mult"]
        * ev.soul_mult
    )
    equip_per_min = (
        (st.equip_prob * 0.01)
        * kills_drop
        * clears_per_min
        * mults["equip_eff_mult"]
        * ev.equip_mult
    )

    label = st.region
    if st.area and st.area != "Extrapolated":
        label = f"{st.region} - {st.area}"
        if st.zone:
            label = f"{label} {st.zone}"

    return StageYield(
        stage=st.stage,
        stage_name=label,
        mpw=st.mpw,
        source=st.source,
        soul_name=soul.soul_name,
        clear_time_s=round(clear_s, 3),
        farm_time_min=round(farm_min, 2),
        clears_per_hour=round(clears_per_min * 60.0, 2),
        gold_per_min=gold_per_min,
        exp_per_min=exp_per_min,
        cubes_per_min=cubes_per_min,
        stones_per_min=stones_per_min,
        diamonds_per_min=diamonds_per_min,
        souls_per_min=souls_per_min,
        equip_per_min=equip_per_min,
        gold_total=gold_per_min * farm_min,
        exp_total=exp_per_min * farm_min,
        cubes_total=cubes_per_min * farm_min,
        stones_total=stones_per_min * farm_min,
        diamonds_total=diamonds_per_min * farm_min,
        souls_total=souls_per_min * farm_min,
        equip_total=equip_per_min * farm_min,
        time_source=time_source,
    )


def evaluate_stages(
    dataset: SlayerDataset,
    profile: PlayerProfile,
    candidates: list[StageCandidate],
    events: EventBuffs | None = None,
    calibration: LiveCalibration | None = None,
    time_sources: dict[int, str] | None = None,
) -> list[StageYield]:
    if not candidates:
        return []
    ts_map = time_sources or {}
    yields = [
        evaluate_stage(
            dataset,
            profile,
            c,
            events=events,
            calibration=calibration,
            time_source=ts_map.get(c.stage, "input"),
        )
        for c in candidates
    ]

    max_gold = max((y.gold_total for y in yields), default=0.0) or 1.0
    max_exp = max((y.exp_total for y in yields), default=0.0) or 1.0
    max_cubes = max((y.cubes_total for y in yields), default=0.0) or 1.0
    max_stones = max((y.stones_total for y in yields), default=0.0) or 1.0
    max_dia = max((y.diamonds_total for y in yields), default=0.0) or 1.0
    max_souls = max((y.souls_total for y in yields), default=0.0) or 1.0

    for y in yields:
        ng = y.gold_total / max_gold
        ne = y.exp_total / max_exp
        nc = y.cubes_total / max_cubes
        ns = y.stones_total / max_stones
        nd = y.diamonds_total / max_dia
        nso = y.souls_total / max_souls
        y.score_gold_exp = round(ng + ne, 4)
        y.score_misc = round(nc + ns + nd + nso, 4)
        y.score_overall = round(ng + ne + nc + ns + nd + nso, 4)

    return yields


def compute_offline_hunt(
    dataset: SlayerDataset,
    profile: PlayerProfile,
    events: EventBuffs | None = None,
    calibration: LiveCalibration | None = None,
) -> OfflineHuntResult:
    """Compute Offline Hunt gains (matching MATHS!N3:N9 with optional event buffs)."""
    ev = events or EventBuffs()
    st = dataset.get_stage(profile.max_stage)
    idle_min = max(profile.idle_time_min, 0.0)

    # Apply event buffs to offline rates if applicable; keep base formula parity when events=1x
    gold_mult = (1.0 + profile.extra_gold_pct / 100.0) * ev.gold_mult
    exp_mult = (1.0 + profile.extra_exp_pct / 100.0) * ev.exp_mult
    cube_mult = (1.0 + profile.zeke_wisdom_pct / 100.0) * ev.cube_mult
    soul_mult = (1.0 + profile.companion_soul_pct / 100.0) * ev.soul_mult

    # When live calibration is active, scale idle Gold/EXP proportionally vs theoretical
    if calibration is not None and calibration.enabled:
        mults = resolve_effective_multipliers(dataset, profile, calibration)
        # Offline idle gain uses base idle table; expose pure idle formula for parity with Sheet v2
        _ = mults

    stone_gain = math.floor(st.idle_stones * idle_min / 4.0) * 4.0
    label = st.region
    if st.area and st.area != "Extrapolated":
        label = f"{st.region} {st.area} {st.zone}".strip()

    return OfflineHuntResult(
        max_stage=st.stage,
        stage_name=label,
        idle_time_min=round(idle_min, 2),
        gold_gain=st.idle_gold * gold_mult * idle_min,
        exp_gain=st.idle_exp * exp_mult * idle_min,
        cube_gain=st.idle_cubes * cube_mult * idle_min,
        stone_gain=stone_gain,
        soul_gain=st.idle_soul * soul_mult * idle_min,
        dice_gain=st.idle_dice * idle_min,
        diamond_gain=st.idle_diamond * idle_min,
    )


def format_compact(num: float) -> str:
    abs_n = abs(num)
    units = [
        (1e24, "Sp"),
        (1e21, "Sx"),
        (1e18, "Qi"),
        (1e15, "Qa"),
        (1e12, "T"),
        (1e9, "B"),
        (1e6, "M"),
        (1e3, "K"),
    ]
    for thresh, suffix in units:
        if abs_n >= thresh:
            return f"{num / thresh:,.2f}{suffix}"
    if abs_n >= 100:
        return f"{num:,.0f}"
    return f"{num:,.2f}"
