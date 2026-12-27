"""Synergy & 60s Rift Rotation DMG/min Engine backed by slayerlegend.wiki datasets.

Models cross-system interactions between:
- Active/Buff/Passive Skills (element, MP cost, cooldown, base + per-level scaling)
- Prime Familiar Element Boost (Hi=Fire, A=Water, Je=Wind, Ti=Earth)
- Skill Stones (Cooldown Triangle, Time Square, Heat Diamond; A=4%, B=7%)
- Spirits (Boss DPS vs Mob-only utility vs Cooldown recovery Herh)
- Companions (Rift boss bonuses such as Ellie/Miho/Luna/Zeke)
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_WIKI_DIR = Path(__file__).resolve().parents[2] / "data" / "wiki"

STONE_TIER_PCT: dict[str, float] = {
    "A": 0.04,
    "B": 0.07,
}

# Element-familiar prefix mapping from slayerlegend.wiki/data/familiars.json
FAMILIAR_ELEMENT_MAP: dict[str, str] = {
    "Hi": "Fire",
    "A": "Water",
    "Je": "Wind",
    "Ti": "Earth",
}

# Spirit classification for Dimensional Rift (single-target Boss encounter)
SPIRIT_RIFT_ROLE: dict[str, dict[str, Any]] = {
    "Sala": {"boss_relevant": True, "role": "boss_hp_burn", "note": "Burns 6-10% remaining HP every 12s"},
    "Loar": {"boss_relevant": True, "role": "boss_skill_dmg", "note": "+10-80% skill DMG vs Boss"},
    "Noah": {"boss_relevant": True, "role": "boss_execute", "note": "1.2-2.0x DMG in last 5s"},
    "Radon": {"boss_relevant": True, "role": "boss_opener", "note": "+10-80% DMG while target HP > 70%"},
    "Herh": {"boss_relevant": True, "role": "cd_recovery", "note": "+4-6% skill CD recovery every 10s"},
    "Ark": {"boss_relevant": True, "role": "cc_time_stop", "note": "Time freeze 4-10s once per battle"},
    "Bo": {"boss_relevant": False, "role": "survival_hp", "note": "+100-500% HP (0 direct DPS)"},
    "Mum": {"boss_relevant": False, "role": "mob_only", "note": "Normal monster DMG only (0% vs Boss)"},
    "Zappy": {"boss_relevant": False, "role": "mob_only", "note": "Execute normal monsters only (0% vs Boss)"},
    "Kart": {"boss_relevant": False, "role": "mob_only", "note": "First hit normal monster only (0% vs Boss)"},
    "Todd": {"boss_relevant": False, "role": "economy", "note": "2x Gold chance (0% DPS)"},
    "Luga": {"boss_relevant": False, "role": "economy", "note": "2x EXP chance (0% DPS)"},
}

# Skill mechanics metadata not encoded cleanly as numeric columns in raw skills.json
SKILL_CATEGORY_OVERRIDE: dict[str, str] = {
    "Demon Hunt": "active_burst",
    "Blizzard": "active_dot",
    "Hellfire Slash": "active_nuke",
    "Flame Slash": "active_nuke",
    "Fire Blast": "active_nuke",
    "Pillar of Fire": "active_nuke",
    "Giga Strike": "active_nuke",
    "Giga Impact": "active_nuke",
    "Flame Wave": "active_nuke",
    "Red Lightning": "active_nuke",
    "Supersonic": "active_nuke",
    "Lightning Stroke": "active_nuke",
    "Ice Time": "active_nuke",
    "Thunderbolt Slash": "active_nuke",
    "Wrath of Gods": "timed_buff_atk",
    "Warrior Burn": "timed_buff_atk",
    "Fire Sword": "timed_buff_atk",
    "Rage": "timed_buff_atk",
    "Strong Current": "timed_buff_spd",
    "Flowing Blade": "timed_buff_spd",
    "Lightning Body": "timed_buff_spd",
    "Burning Sword": "ramp_timer_atk",
    "Curved Blade": "ramp_timer_spd",
    "Earth's Will": "ramp_hit_atk",
    "Speed Sword": "ramp_hit_spd",
    "Iron Will": "passive_atk",
    "Wind Sword": "passive_spd",
    "Meditation": "cd_reset",
    "Dancing Waves": "survival_dodge",
    "Life Mana": "survival_heal",
    "Ground's Blessing": "survival_heal",
    "Mana's Blessing": "mana_regen",
    "Rave": "echo_burst",
    "Mantra": "account_passive",
}

# Duration in seconds for buff skills
BUFF_DURATION_S: dict[str, float] = {
    "Wrath of Gods": 5.0,
    "Warrior Burn": 5.0,
    "Fire Sword": 10.0,
    "Rage": 10.0,
    "Strong Current": 6.0,
    "Flowing Blade": 10.0,
    "Lightning Body": 5.0,
}

# Attack-hit threshold for per-hit ramping passives
RAMP_ATTACKS_REQUIRED: dict[str, float] = {
    "Earth's Will": 7.0,
    "Speed Sword": 5.0,
}

# Effective total ATK% multiplier factor per hit/cast for complex multi-hit skills
MULTI_HIT_FACTOR: dict[str, float] = {
    "Demon Hunt": 9.5,      # 7 strikes with much stronger 7th finisher
    "Blizzard": 6.0,        # DPS over active freeze window
    "Pillar of Fire": 5.5,  # growing multi-tick pillar
    "Giga Strike": 3.0,     # 3 hits
    "Red Lightning": 30.0,  # multi-strike single-target overlap subset
    "Supersonic": 6.0,      # 6 consecutive hits
}


@dataclass(slots=True)
class SkillStoneSpec:
    element: str       # Fire | Water | Wind | Earth
    stone_type: str    # Cooldown | Time | Heat
    tier: str          # A | B

    @property
    def pct(self) -> float:
        return STONE_TIER_PCT.get(self.tier.upper(), 0.04)


@dataclass(slots=True)
class RiftLoadout:
    name: str
    skills: list[str]
    skill_levels: dict[str, int] = field(default_factory=dict)
    spirits: list[str] = field(default_factory=list)
    spirit_levels: dict[str, int] = field(default_factory=dict)
    familiar_element: str = "Earth"  # Fire (Hi), Water (A), Wind (Je), Earth (Ti)
    familiar_name: str = "Ti-Ku-Na"
    familiar_elem_boost_pct: float = 40.0
    stones: list[SkillStoneSpec] = field(default_factory=list)
    mp_regen_per_s: float = 18.0
    base_atk_per_s: float = 2.0
    mantra_level: int = 0


@dataclass(slots=True)
class LoadoutEvaluation:
    name: str
    dmg_per_min_index: float
    basic_atk_index: float
    skill_dmg_index: float
    skill_breakdown: dict[str, float]
    avg_atk_mult: float
    avg_spd_mult: float
    meditation_casts_per_min: float
    mp_demand_per_s: float
    mp_supply_per_s: float
    mp_efficiency: float
    has_survival_dodge: bool
    boss_spirit_count: int
    spirit_warnings: list[str]
    element_synergy_score: float
    stone_synergy_notes: list[str]
    synergy_graph: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class SynergyDatabase:
    def __init__(self, wiki_dir: Path | None = None) -> None:
        base = wiki_dir or DEFAULT_WIKI_DIR
        self.skills: dict[str, dict[str, Any]] = {
            s["name"]: s for s in json.loads((base / "skills.json").read_text(encoding="utf-8"))
        }
        self.familiars: list[dict[str, Any]] = json.loads(
            (base / "familiars.json").read_text(encoding="utf-8")
        )
        self.prime_familiars: list[dict[str, Any]] = json.loads(
            (base / "prime_familiars.json").read_text(encoding="utf-8")
        ).get("primeFamiliars", [])
        self.spirits: dict[str, dict[str, Any]] = {
            s["name"]: s for s in json.loads((base / "spirits.json").read_text(encoding="utf-8")).get("spirits", [])
        }
        self.companions: list[dict[str, Any]] = json.loads(
            (base / "companions.json").read_text(encoding="utf-8")
        )

    def skill_value(self, name: str, level: int = 1) -> float:
        s = self.skills[name]
        lv = max(1, min(int(s.get("maxLevel", 20)), int(level)))
        base = float(s.get("baseValue") or 0.0)
        up = float(s.get("upgradeValue") or 0.0)
        return base + up * (lv - 1)


def _stone_modifiers(stones: list[SkillStoneSpec], element: str | None) -> tuple[float, float, float]:
    """Return (cd_mult, duration_mult, heat_req_mult) for an element."""
    if not element:
        return 1.0, 1.0, 1.0
    cd_red = 0.0
    dur_add = 0.0
    heat_red = 0.0
    for st in stones:
        if st.element.lower() == element.lower():
            stype = st.stone_type.lower()
            if stype == "cooldown":
                cd_red += st.pct
            elif stype == "time":
                dur_add += st.pct
            elif stype == "heat":
                heat_red += st.pct
    return max(0.5, 1.0 - cd_red), 1.0 + dur_add, max(0.5, 1.0 - heat_red)


def evaluate_rift_loadout(
    db: SynergyDatabase,
    loadout: RiftLoadout,
    window_s: float = 60.0,
) -> LoadoutEvaluation:
    """Simulate a 60s single-target Dimensional Rift boss encounter."""
    skills = list(loadout.skills)
    has_dodge = "Dancing Waves" in skills
    has_meditation = "Meditation" in skills
    has_herh = "Herh" in loadout.spirits

    # Spirit analysis & boss multiplier
    spirit_warnings: list[str] = []
    boss_spirit_count = 0
    boss_skill_mult = 1.0
    boss_global_mult = 1.0
    synergy_graph: list[dict[str, str]] = []

    for sp in loadout.spirits:
        info = SPIRIT_RIFT_ROLE.get(sp, {"boss_relevant": False, "role": "unknown", "note": "Unknown spirit"})
        lv = loadout.spirit_levels.get(sp, 98)
        scale = min(1.0, max(0.25, lv / 100.0))
        if info["boss_relevant"]:
            boss_spirit_count += 1
        else:
            spirit_warnings.append(f"{sp}: {info['note']}")

        if sp == "Loar":
            bonus = 0.10 + 0.70 * scale
            boss_skill_mult *= 1.0 + bonus
            synergy_graph.append({"from": f"Spirit:{sp}", "to": "All Active Skills", "effect": f"+{bonus*100:.0f}% Boss Skill DMG"})
        elif sp == "Sala":
            # Breath of Fire deals % remaining HP every 12s; approximate as +18% effective Boss DMG
            boss_global_mult *= 1.18
            synergy_graph.append({"from": f"Spirit:{sp}", "to": "Rift Boss HP", "effect": "HP% burn every 12s (~+18% eff DMG)"})
        elif sp == "Noah":
            # 1.2-2.0x in final 5s of 60s fight -> amortized average boost
            bonus = (0.20 + 0.80 * scale) * (5.0 / window_s) * 1.4
            boss_global_mult *= 1.0 + bonus
            synergy_graph.append({"from": f"Spirit:{sp}", "to": "Burst Window", "effect": f"Last-5s execute (+{bonus*100:.1f}% avg)"})
        elif sp == "Radon":
            # Active while HP > 70% (~30% of fight)
            bonus = (0.10 + 0.70 * scale) * 0.30
            boss_global_mult *= 1.0 + bonus
            synergy_graph.append({"from": f"Spirit:{sp}", "to": "Boss Opener", "effect": f"HP>70% opener (+{bonus*100:.1f}% avg)"})
        elif sp == "Herh":
            synergy_graph.append({"from": f"Spirit:{sp}", "to": "Cooldown Skills", "effect": "+5% CD recovery every 10s"})

    # Stone notes
    stone_notes: list[str] = []
    for st in loadout.stones:
        matched = []
        for sk in skills:
            sk_data = db.skills.get(sk)
            if not sk_data or sk_data["attribute"] != st.element:
                continue
            cat = SKILL_CATEGORY_OVERRIDE.get(sk, "")
            if st.stone_type == "Cooldown" and (sk_data.get("cooldown") or 0) > 0:
                matched.append(sk)
            elif st.stone_type == "Time" and cat.startswith("timed_buff"):
                matched.append(sk)
            elif st.stone_type == "Heat" and cat.startswith("ramp_hit"):
                matched.append(sk)
        if matched:
            stone_notes.append(f"{st.element} {st.stone_type} {st.tier} ({st.pct*100:.0f}%) -> {', '.join(matched)}")
            for m in matched:
                synergy_graph.append({"from": f"Stone:{st.element} {st.stone_type} {st.tier}", "to": f"Skill:{m}", "effect": f"{st.stone_type} {st.tier} ({st.pct*100:.0f}%)"})
        else:
            stone_notes.append(f"{st.element} {st.stone_type} {st.tier} -> NO matching skill equipped")

    # Meditation CD recharge effect on all other CD skills
    med_casts = 0.0
    med_cd_factor = 1.0
    if has_meditation:
        med_data = db.skills["Meditation"]
        med_cd_m, _, _ = _stone_modifiers(loadout.stones, "Water")
        eff_med_cd = float(med_data["cooldown"]) * med_cd_m
        med_casts = window_s / eff_med_cd
        med_pct = db.skill_value("Meditation", loadout.skill_levels.get("Meditation", 1)) / 100.0
        # Average CD speedup from Meditation recharging all skills every eff_med_cd seconds
        med_cd_factor = 1.0 + (med_casts * med_pct) / 2.2
        synergy_graph.append({"from": "Skill:Meditation", "to": "All CD Skills", "effect": f"{med_casts:.2f} casts/min, {med_cd_factor:.2f}x cast rate"})

    herh_factor = 1.24 if has_herh else 1.0

    # Familiar element synergy
    fam_boost = loadout.familiar_elem_boost_pct / 100.0
    matching_fam_skills = [
        sk for sk in skills if db.skills.get(sk, {}).get("attribute") == loadout.familiar_element
    ]
    elem_score = len(matching_fam_skills) / max(1, len(skills))
    if matching_fam_skills:
        synergy_graph.append({
            "from": f"Familiar:{loadout.familiar_name} ({loadout.familiar_element})",
            "to": ", ".join(matching_fam_skills),
            "effect": f"+{loadout.familiar_elem_boost_pct:.0f}% {loadout.familiar_element} DMG",
        })

    # Pass 1: Attack Speed & ATK buffs over 60s window
    spd_add = 0.0
    atk_add = 0.0
    mp_demand_per_s = 0.0
    for sk in skills:
        data = db.skills.get(sk)
        if not data:
            continue
        cat = SKILL_CATEGORY_OVERRIDE.get(sk, "")
        lv = loadout.skill_levels.get(sk, 1)
        val = db.skill_value(sk, lv) / 100.0
        el = data["attribute"]
        cd_m, dur_m, heat_m = _stone_modifiers(loadout.stones, el)
        base_cd = float(data.get("cooldown") or 0.0)
        eff_cd = (base_cd * cd_m) / (med_cd_factor * herh_factor) if base_cd > 0 else 0.0
        mp = float(data.get("mpCost") or 0.0)
        if eff_cd > 0 and mp > 0:
            mp_demand_per_s += mp / eff_cd

        if cat == "timed_buff_spd":
            dur = BUFF_DURATION_S.get(sk, 6.0) * dur_m
            uptime = min(1.0, (dur * max(1.0, window_s / max(eff_cd, 1.0))) / window_s)
            spd_add += val * uptime
        elif cat == "ramp_timer_spd":
            avg_ticks = (window_s / base_cd) * 0.5 if base_cd > 0 else 0.0
            spd_add += val * avg_ticks
        elif cat == "passive_spd":
            spd_add += val

    # Compute avg attack speed first so hit-based rampers (Earth's Will / Speed Sword) scale accurately
    avg_spd_mult = 1.0 + spd_add
    if "Speed Sword" in skills:
        lv = loadout.skill_levels.get("Speed Sword", 1)
        val = db.skill_value("Speed Sword", lv) / 100.0
        _, _, heat_m = _stone_modifiers(loadout.stones, "Wind")
        req = RAMP_ATTACKS_REQUIRED["Speed Sword"] * heat_m
        total_attacks = loadout.base_atk_per_s * avg_spd_mult * window_s
        avg_spd_mult += val * (total_attacks / req) * 0.5

    for sk in skills:
        data = db.skills.get(sk)
        if not data:
            continue
        cat = SKILL_CATEGORY_OVERRIDE.get(sk, "")
        lv = loadout.skill_levels.get(sk, 1)
        val = db.skill_value(sk, lv) / 100.0
        el = data["attribute"]
        cd_m, dur_m, heat_m = _stone_modifiers(loadout.stones, el)
        base_cd = float(data.get("cooldown") or 0.0)
        eff_cd = (base_cd * cd_m) / (med_cd_factor * herh_factor) if base_cd > 0 else 0.0

        if cat == "timed_buff_atk":
            dur = BUFF_DURATION_S.get(sk, 5.0) * dur_m
            uptime = min(1.0, (dur * max(1.0, window_s / max(eff_cd, 1.0))) / window_s)
            atk_add += val * uptime
        elif cat == "ramp_timer_atk":
            avg_ticks = (window_s / base_cd) * 0.5 if base_cd > 0 else 0.0
            atk_add += val * avg_ticks
        elif cat == "ramp_hit_atk":
            req = RAMP_ATTACKS_REQUIRED.get(sk, 7.0) * heat_m
            total_attacks = loadout.base_atk_per_s * avg_spd_mult * window_s
            atk_add += val * (total_attacks / req) * 0.5
        elif cat == "passive_atk":
            atk_add += val

    avg_atk_mult = 1.0 + atk_add
    if loadout.mantra_level > 0:
        mantra_pct = db.skill_value("Mantra", loadout.mantra_level) / 100.0
        avg_atk_mult *= 1.0 + mantra_pct
        synergy_graph.append({
            "from": f"Immortal:Mantra (Lv.{loadout.mantra_level})",
            "to": "Account Global ATK & HP",
            "effect": f"+{mantra_pct * 100:.0f}% Total ATK & HP (no slot)",
        })
    mp_supply = loadout.mp_regen_per_s * (1.35 if "Mana's Blessing" in skills else 1.0)
    mp_eff = min(1.0, mp_supply / max(mp_demand_per_s, 0.1))

    # Pass 2: Active Skill Damage over 60s window
    skill_breakdown: dict[str, float] = {}
    skill_total = 0.0
    for sk in skills:
        data = db.skills.get(sk)
        if not data:
            continue
        cat = SKILL_CATEGORY_OVERRIDE.get(sk, "")
        if not cat.startswith("active_"):
            continue
        lv = loadout.skill_levels.get(sk, 1)
        val_pct = db.skill_value(sk, lv) / 100.0
        el = data["attribute"]
        cd_m, _, _ = _stone_modifiers(loadout.stones, el)
        base_cd = float(data.get("cooldown") or 10.0)
        eff_cd = (base_cd * cd_m) / (med_cd_factor * herh_factor)
        casts = (window_s / eff_cd) * mp_eff
        hit_mult = MULTI_HIT_FACTOR.get(sk, 1.0)
        elem_mult = 1.0 + (fam_boost if el == loadout.familiar_element else 0.0)
        dmg = casts * val_pct * hit_mult * elem_mult * avg_atk_mult * boss_skill_mult * boss_global_mult
        skill_breakdown[sk] = round(dmg, 2)
        skill_total += dmg

    # Basic attack contribution scales directly with ATK * Attack Speed
    basic_total = loadout.base_atk_per_s * window_s * avg_spd_mult * avg_atk_mult * boss_global_mult
    total_index = skill_total + basic_total

    # Rave echoes 70-110% of 5s damage window if equipped
    if "Rave" in skills:
        lv = loadout.skill_levels.get("Rave", 1)
        rave_pct = db.skill_value("Rave", lv) / 100.0
        eff_rave_cd = 60.0 / (med_cd_factor * herh_factor)
        rave_casts = min(2.0, max(1.0, window_s / max(eff_rave_cd, 25.0)))
        burst_mult = 2.2 if "Wrath of Gods" in skills else 1.5
        rave_bonus = total_index * (5.0 / window_s) * burst_mult * rave_pct * rave_casts
        skill_breakdown["Rave"] = round(rave_bonus, 2)
        total_index += rave_bonus
        synergy_graph.append({
            "from": f"Immortal:Rave (Lv.{lv})",
            "to": "5s Burst Window",
            "effect": f"{rave_pct * 100:.0f}% echo x{rave_casts:.2f} casts (burst {burst_mult:.1f}x)",
        })

    return LoadoutEvaluation(
        name=loadout.name,
        dmg_per_min_index=round(total_index, 1),
        basic_atk_index=round(basic_total, 1),
        skill_dmg_index=round(skill_total, 1),
        skill_breakdown=skill_breakdown,
        avg_atk_mult=round(avg_atk_mult, 2),
        avg_spd_mult=round(avg_spd_mult, 2),
        meditation_casts_per_min=round(med_casts, 2),
        mp_demand_per_s=round(mp_demand_per_s, 2),
        mp_supply_per_s=round(mp_supply, 2),
        mp_efficiency=round(mp_eff, 3),
        has_survival_dodge=has_dodge,
        boss_spirit_count=boss_spirit_count,
        spirit_warnings=spirit_warnings,
        element_synergy_score=round(elem_score, 3),
        stone_synergy_notes=stone_notes,
        synergy_graph=synergy_graph,
    )


def compare_rift_loadouts(
    db: SynergyDatabase,
    current: RiftLoadout,
    candidates: list[RiftLoadout],
    keep_threshold_pct: float = 1.0,
) -> dict[str, Any]:
    """Compare current loadout against candidates and recommend KEEP_CURRENT or UPGRADE."""
    curr_eval = evaluate_rift_loadout(db, current)
    cand_evals = [evaluate_rift_loadout(db, c) for c in candidates]
    cand_evals.sort(key=lambda e: e.dmg_per_min_index, reverse=True)
    best = cand_evals[0] if cand_evals else curr_eval

    delta_pct = (
        (best.dmg_per_min_index / max(curr_eval.dmg_per_min_index, 1e-9) - 1.0) * 100.0
        if best.name != curr_eval.name
        else 0.0
    )
    decision = "UPGRADE" if delta_pct > keep_threshold_pct else "KEEP_CURRENT"

    return {
        "decision": decision,
        "best_name": best.name if decision == "UPGRADE" else current.name,
        "delta_pct_vs_current": round(delta_pct, 2),
        "current": curr_eval.to_dict(),
        "candidates": [e.to_dict() for e in cand_evals],
    }


# ---------------------------------------------------------------------------
# Multi-Mode Setup Research & Persistent Benchmark Statistics (SL-04)
# ---------------------------------------------------------------------------

DEFAULT_BENCHMARK_PATH = Path(__file__).resolve().parents[2] / "data" / "setup_benchmarks.json"

MODE_PROFILES: dict[str, dict[str, Any]] = {
    "stage_farm": {
        "label": "Stage Farming (Slot 1)",
        "target_type": "aoe_mob",
        "preferred_skills": {"Fulgurous", "Red Lightning", "Blizzard", "Supersonic", "Thunderbolt Slash", "Flame Wave", "Meditation", "Agile", "Speed Sword", "Earth's Will"},
        "penalized_skills": {"Demon Hunt", "Wrath of Gods", "Dancing Waves", "Rage", "Rave"},
        "preferred_spirits": {"Mum", "Zappy", "Kart", "Radon", "Todd", "Luga", "Herh"},
        "penalized_spirits": {"Loar", "Noah", "Sala", "Ark", "Bo"},
        "require_dodge": False,
        "speed_weight": 1.35,
    },
    "boss": {
        "label": "Stage / Promotion Boss (Slot 2)",
        "target_type": "single_boss",
        "preferred_skills": {"Demon Hunt", "Wrath of Gods", "Rave", "Meditation", "Blizzard", "Hellfire Slash", "Flame Slash", "Fire Blast", "Pillar of Fire", "Curved Blade", "Burning Sword", "Speed Sword", "Earth's Will", "Strong Current"},
        "penalized_skills": {"Fulgurous", "Agile", "Mana's Blessing"},
        "preferred_spirits": {"Loar", "Sala", "Noah", "Radon", "Herh", "Ark"},
        "penalized_spirits": {"Mum", "Zappy", "Kart", "Todd", "Luga"},
        "require_dodge": False,
        "speed_weight": 1.0,
    },
    "dimensional_rift": {
        "label": "Dimensional Rift (รอยแยกมิติ)",
        "target_type": "single_boss",
        "preferred_skills": {"Demon Hunt", "Blizzard", "Wrath of Gods", "Rave", "Curved Blade", "Burning Sword", "Dancing Waves", "Speed Sword", "Earth's Will", "Meditation", "Strong Current"},
        "penalized_skills": {"Fulgurous", "Agile", "Todd", "Luga"},
        "preferred_spirits": {"Loar", "Sala", "Noah", "Radon", "Herh", "Ark"},
        "penalized_spirits": {"Mum", "Zappy", "Kart", "Todd", "Luga"},
        "require_dodge": True,
        "speed_weight": 1.0,
    },
    "closed_mine": {
        "label": "Closed Mine (เหมืองปิด)",
        "target_type": "aoe_rush",
        "preferred_skills": {"Supersonic", "Agile", "Fulgurous", "Red Lightning", "Blizzard", "Lightning Body", "Thunderbolt Slash", "Meditation", "Speed Sword", "Earth's Will"},
        "penalized_skills": {"Demon Hunt", "Dancing Waves", "Rage", "Wrath of Gods", "Rave"},
        "preferred_spirits": {"Mum", "Zappy", "Kart", "Radon", "Herh"},
        "penalized_spirits": {"Loar", "Noah", "Sala", "Bo"},
        "require_dodge": False,
        "speed_weight": 1.65,
    },
    "forest_circulation": {
        "label": "Forest of Circulation (ป่าแห่งการหมุนเวียน)",
        "target_type": "aoe_mob",
        "preferred_skills": {"Fulgurous", "Supersonic", "Red Lightning", "Blizzard", "Flame Wave", "Meditation", "Speed Sword", "Earth's Will", "Burning Sword", "Curved Blade"},
        "penalized_skills": {"Demon Hunt", "Dancing Waves", "Rave"},
        "preferred_spirits": {"Mum", "Zappy", "Kart", "Radon", "Herh"},
        "penalized_spirits": {"Loar", "Noah", "Bo"},
        "require_dodge": False,
        "speed_weight": 1.3,
    },
    "training_cave": {
        "label": "Training Cave (ถ้ำฝึกฝน)",
        "target_type": "aoe_rush",
        "preferred_skills": {"Supersonic", "Fulgurous", "Red Lightning", "Blizzard", "Flame Wave", "Meditation", "Wrath of Gods", "Speed Sword", "Earth's Will", "Agile"},
        "penalized_skills": {"Dancing Waves", "Rave"},
        "preferred_spirits": {"Mum", "Zappy", "Kart", "Radon", "Herh"},
        "penalized_spirits": {"Todd", "Luga", "Bo"},
        "require_dodge": False,
        "speed_weight": 1.45,
    },
    "dragon_valley": {
        "label": "Dragon Valley (หุบเขามังกร)",
        "target_type": "single_boss",
        "preferred_skills": {"Demon Hunt", "Wrath of Gods", "Rave", "Meditation", "Blizzard", "Curved Blade", "Burning Sword", "Speed Sword", "Earth's Will", "Strong Current", "Hellfire Slash"},
        "penalized_skills": {"Fulgurous", "Agile"},
        "preferred_spirits": {"Loar", "Sala", "Noah", "Radon", "Herh", "Ark"},
        "penalized_spirits": {"Mum", "Zappy", "Kart", "Todd", "Luga"},
        "require_dodge": False,
        "speed_weight": 1.0,
    },
    "sleeping_flame": {
        "label": "Shelter of Sleeping Flame (ที่พักพิงของเพลิงที่หลับใหล)",
        "target_type": "single_boss",
        "preferred_skills": {"Demon Hunt", "Wrath of Gods", "Rave", "Meditation", "Blizzard", "Curved Blade", "Burning Sword", "Speed Sword", "Earth's Will", "Strong Current", "Dancing Waves"},
        "penalized_skills": {"Fulgurous", "Agile"},
        "preferred_spirits": {"Loar", "Sala", "Noah", "Radon", "Herh", "Ark"},
        "penalized_spirits": {"Mum", "Zappy", "Kart", "Todd", "Luga"},
        "require_dodge": True,
        "speed_weight": 1.0,
    },
    "companion_boss": {
        "label": "Companion Fight (Elemental Boss)",
        "target_type": "single_boss",
        "preferred_skills": {"Rave", "Wrath of Gods", "Demon Hunt", "Blizzard", "Meditation", "Hellfire Slash", "Pillar of Fire", "Supersonic", "Red Lightning", "Curved Blade", "Burning Sword", "Speed Sword", "Earth's Will", "Strong Current", "Dancing Waves"},
        "penalized_skills": {"Agile", "Mana's Blessing"},
        "preferred_spirits": {"Loar", "Sala", "Noah", "Radon", "Herh", "Ark"},
        "penalized_spirits": {"Mum", "Zappy", "Kart", "Todd", "Luga"},
        "require_dodge": False,
        "speed_weight": 1.0,
    },
}


@dataclass(slots=True)
class ModeSetupScore:
    mode: str
    mode_label: str
    loadout_name: str
    score: float
    filled_slots: int
    max_slots: int
    empty_slot_penalty: float
    skill_fit_count: int
    misaligned_skills: list[str]
    spirit_fit_count: int
    misaligned_spirits: list[str]
    base_eval: dict[str, Any]
    notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_mode_loadout(
    db: SynergyDatabase,
    loadout: RiftLoadout,
    mode: str,
    max_slots: int = 10,
) -> ModeSetupScore:
    """Evaluate a loadout specifically for its game mode (farm vs boss vs rush vs rift)."""
    if mode not in MODE_PROFILES:
        raise ValueError(f"Unsupported mode: {mode}")
    prof = MODE_PROFILES[mode]
    base = evaluate_rift_loadout(db, loadout)

    skills = [s for s in loadout.skills if s and s != "EMPTY"]
    filled = len(skills)
    empty_slots = max(0, max_slots - filled)
    empty_penalty = empty_slots * 0.12  # -12% per missing skill slot

    if prof["target_type"] == "single_boss":
        raw_score = base.dmg_per_min_index
        if prof["require_dodge"] and not base.has_survival_dodge:
            raw_score *= 0.90  # Risk of dying before timer ends
    else:
        # AoE / wave-clear mode: weight range, multi-target coverage, and speed/cooldown loop
        aoe_index = 0.0
        for sk in skills:
            data = db.skills.get(sk)
            if not data:
                continue
            cat = SKILL_CATEGORY_OVERRIDE.get(sk, "")
            rng = float(data.get("range") or 3.0)
            cd = max(0.5, float(data.get("cooldown") or 10.0))
            if cat.startswith("active_"):
                aoe_index += (rng * 1400.0) / (cd ** 0.55)
            elif sk == "Agile":
                aoe_index += 2400.0 * prof["speed_weight"]
            elif sk == "Meditation":
                aoe_index += 3600.0
        raw_score = (base.basic_atk_index * 0.55 * prof["speed_weight"]) + (aoe_index * base.avg_spd_mult * max(0.5, base.mp_efficiency))

    skill_fit = sum(1 for s in skills if s in prof["preferred_skills"])
    misaligned_skills = [s for s in skills if s in prof["penalized_skills"]]

    spirits = [s for s in loadout.spirits if s and s != "UNKNOWN"]
    spirit_fit = sum(1 for s in spirits if s in prof["preferred_spirits"])
    misaligned_spirits = [s for s in spirits if s in prof["penalized_spirits"]]

    # Apply alignment adjustments
    fit_mult = 1.0 + 0.03 * skill_fit - 0.04 * len(misaligned_skills)
    if spirits:
        fit_mult += 0.05 * spirit_fit - 0.06 * len(misaligned_spirits)
    fit_mult = max(0.35, fit_mult * (1.0 - empty_penalty))

    final_score = round(raw_score * fit_mult, 1)
    notes: list[str] = []
    if empty_slots > 0:
        notes.append(f"{empty_slots} EMPTY skill slot(s) leaving significant power unused")
    if misaligned_skills:
        notes.append(f"Suboptimal skills for {mode}: {', '.join(misaligned_skills)}")
    if misaligned_spirits:
        notes.append(f"Suboptimal spirits for {mode}: {', '.join(misaligned_spirits)}")
    if prof["require_dodge"] and not base.has_survival_dodge:
        notes.append("Missing Dancing Waves survival dodge")

    return ModeSetupScore(
        mode=mode,
        mode_label=prof["label"],
        loadout_name=loadout.name,
        score=final_score,
        filled_slots=filled,
        max_slots=max_slots,
        empty_slot_penalty=round(empty_penalty * 100.0, 1),
        skill_fit_count=skill_fit,
        misaligned_skills=misaligned_skills,
        spirit_fit_count=spirit_fit,
        misaligned_spirits=misaligned_spirits,
        base_eval=base.to_dict(),
        notes=notes,
    )


class SetupBenchmarkStore:
    """Persistent JSON history of multi-mode setup benchmark evaluations."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or DEFAULT_BENCHMARK_PATH

    def load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save_batch(self, entries: list[dict[str, Any]], append: bool = True) -> list[dict[str, Any]]:
        existing = self.load() if append else []
        merged = existing + entries
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
        return merged

    def latest_by_mode(self) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        for item in self.load():
            mode = str(item.get("mode", ""))
            if mode:
                out[mode] = item
        return out

