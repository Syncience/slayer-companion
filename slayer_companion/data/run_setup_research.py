"""Compute and persist multi-mode setup benchmark statistics from live BlueStacks audit."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from slayer_companion.src.core import (
    RiftLoadout,
    SetupBenchmarkStore,
    SkillStoneSpec,
    SynergyDatabase,
    evaluate_mode_loadout,
)

LEVELS = {
    "Demon Hunt": 14,
    "Blizzard": 14,
    "Wrath of Gods": 10,
    "Curved Blade": 17,
    "Burning Sword": 17,
    "Dancing Waves": 15,
    "Speed Sword": 18,
    "Earth's Will": 18,
    "Meditation": 10,
    "Strong Current": 8,
    "Hellfire Slash": 16,
    "Flame Slash": 20,
    "Giga Impact": 16,
    "Pillar of Fire": 12,
    "Fire Blast": 12,
    "Fulgurous": 18,
    "Red Lightning": 16,
    "Supersonic": 14,
    "Lightning Body": 12,
    "Warrior Burn": 12,
    "Rage": 14,
    "Agile": 16,
    "Flame Wave": 16,
    "Thunderbolt Slash": 16,
    "Lightning Stroke": 18,
    "Rave": 1,
    "Mantra": 1,
}

SPIRIT_LEVELS = {
    "Sala": 100,
    "Loar": 99,
    "Noah": 98,
    "Herh": 98,
    "Ark": 98,
}


def run_research(out_path: Path | None = None) -> list[dict]:
    db = SynergyDatabase()
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")

    wind_a3 = [
        SkillStoneSpec("Wind", "Cooldown", "A"),
        SkillStoneSpec("Wind", "Time", "A"),
        SkillStoneSpec("Wind", "Heat", "A"),
    ]
    rift_stones = [
        SkillStoneSpec("Water", "Cooldown", "B"),
        SkillStoneSpec("Earth", "Time", "A"),
        SkillStoneSpec("Earth", "Heat", "A"),
    ]
    cave_stones = [
        SkillStoneSpec("Fire", "Cooldown", "B"),
        SkillStoneSpec("Fire", "Time", "B"),
        SkillStoneSpec("Earth", "Heat", "A"),
    ]
    sf_stones = [
        SkillStoneSpec("Water", "Cooldown", "A"),
        SkillStoneSpec("Water", "Time", "A"),
        SkillStoneSpec("Fire", "Heat", "A"),
    ]

    cases = [
        {
            "mode": "stage_farm",
            "slot_label": "Slot 1 (Stage 790 Farm)",
            "current": RiftLoadout(
                name="Current Slot 1",
                skills=["Rage", "Burning Sword", "Blizzard", "Red Lightning", "Earth's Will",
                        "Supersonic", "Meditation", "Fulgurous", "Speed Sword", "Flame Wave"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Mum", "Todd"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Wind",
                familiar_name="Je-Pe-Rion",
                stones=wind_a3,
                mantra_level=1,
            ),
            "optimal": RiftLoadout(
                name="Optimal Stage Farm (Agile for Rage)",
                skills=["Agile", "Burning Sword", "Blizzard", "Red Lightning", "Earth's Will",
                        "Supersonic", "Meditation", "Fulgurous", "Speed Sword", "Thunderbolt Slash"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Mum", "Todd"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Wind",
                familiar_name="Je-Pe-Rion",
                stones=wind_a3,
                mantra_level=1,
            ),
            "swaps": "Swap Rage -> Agile (move speed) & Flame Wave -> Thunderbolt Slash on 18 MPW; do NOT equip Rave here",
        },
        {
            "mode": "boss",
            "slot_label": "Slot 2 (Boss - 8/10 slots!)",
            "current": RiftLoadout(
                name="Current Slot 2 (2 EMPTY)",
                skills=["Earth's Will", "Demon Hunt", "Speed Sword", "Burning Sword",
                        "Curved Blade", "Strong Current", "Meditation", "Blizzard"],
                skill_levels=LEVELS,
                spirits=["Herh", "Noah", "Ark"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Earth",
                familiar_name="Ti-Ku-Na",
                stones=rift_stones,
                mantra_level=1,
            ),
            "optimal": RiftLoadout(
                name="Fill 2 Empty Slots (WoG + Rave + Sala/Loar/Noah)",
                skills=["Wrath of Gods", "Earth's Will", "Demon Hunt", "Speed Sword", "Burning Sword",
                        "Curved Blade", "Strong Current", "Meditation", "Blizzard", "Rave"],
                skill_levels=LEVELS,
                spirits=["Sala", "Loar", "Noah"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Earth",
                familiar_name="Ti-Ku-Na",
                stones=rift_stones,
                mantra_level=1,
            ),
            "swaps": "Fill Slot 1 -> Wrath of Gods & Slot 10 -> Rave (Lv.1); spirits -> Sala (Lv.100) + Loar (Lv.99) + Noah (Lv.98)",
        },
        {
            "mode": "dimensional_rift",
            "slot_label": "Dimensional Rift (รอยแยกมิติ)",
            "current": RiftLoadout(
                name="Current Rift (10/10, Herh/Noah/Ark)",
                skills=["Demon Hunt", "Strong Current", "Wrath of Gods", "Curved Blade", "Blizzard",
                        "Burning Sword", "Dancing Waves", "Speed Sword", "Earth's Will", "Meditation"],
                skill_levels=LEVELS,
                spirits=["Herh", "Noah", "Ark"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Earth",
                familiar_name="Ti-Ku-Na",
                stones=rift_stones,
                mantra_level=1,
            ),
            "optimal": RiftLoadout(
                name="Keep All 10 Skills + Sala100/Loar99/Noah98",
                skills=["Demon Hunt", "Strong Current", "Wrath of Gods", "Curved Blade", "Blizzard",
                        "Burning Sword", "Dancing Waves", "Speed Sword", "Earth's Will", "Meditation"],
                skill_levels=LEVELS,
                spirits=["Sala", "Loar", "Noah"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Earth",
                familiar_name="Ti-Ku-Na",
                stones=rift_stones,
                mantra_level=1,
            ),
            "swaps": "Keep all 10 Skills (Strong Current & Dancing Waves intact)! Swap Spirits -> Sala (Lv.100) + Loar (Lv.99) + Noah (Lv.98). Note: Strong Current -> Rave Lv.1 hurts (-8.95%); Dancing Waves -> Rave Lv.1 (+106.3%) only if dodge not needed",
        },
        {
            "mode": "closed_mine",
            "slot_label": "Closed Mine (เหมืองปิด)",
            "current": RiftLoadout(
                name="Current Closed Mine (No Beast Skill!)",
                skills=["Supersonic", "Warrior Burn", "Red Lightning", "Blizzard", "Agile",
                        "Lightning Stroke", "Earth's Will", "Speed Sword", "Meditation", "Burning Sword"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Herh", "Mum"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Wind",
                familiar_name="Je-Pe-Rion",
                stones=wind_a3,
                mantra_level=1,
            ),
            "optimal": RiftLoadout(
                name="Add Fulgurous + Equip Wind Drago Beast",
                skills=["Supersonic", "Fulgurous", "Red Lightning", "Blizzard", "Agile",
                        "Thunderbolt Slash", "Earth's Will", "Speed Sword", "Meditation", "Burning Sword"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Herh", "Mum"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Wind",
                familiar_name="Je-Pe-Rion",
                stones=wind_a3,
                mantra_level=1,
            ),
            "swaps": "Equip EMPTY Beast Skill slot -> Wind Drago (ดราโกแห่งลม)! Current 10 skills already beat swap slightly",
        },
        {
            "mode": "forest_circulation",
            "slot_label": "Forest of Circulation (ป่าแห่งการหมุนเวียน)",
            "current": RiftLoadout(
                name="Current Forest (No Meditation/Blizzard)",
                skills=["Warrior Burn", "Supersonic", "Red Lightning", "Speed Sword", "Curved Blade",
                        "Pillar of Fire", "Lightning Body", "Rage", "Burning Sword", "Earth's Will"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Ark", "Mum"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Wind",
                familiar_name="Je-Ku-Rion",
                stones=wind_a3,
                mantra_level=1,
            ),
            "optimal": RiftLoadout(
                name="Add Meditation + Blizzard + Fulgurous + Herh",
                skills=["Supersonic", "Fulgurous", "Red Lightning", "Speed Sword", "Curved Blade",
                        "Blizzard", "Meditation", "Burning Sword", "Earth's Will", "Flame Wave"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Herh", "Mum"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Wind",
                familiar_name="Je-Ku-Rion",
                stones=wind_a3,
                mantra_level=1,
            ),
            "swaps": "Swap double-HP-drain (Warrior Burn + Lightning Body + Rage) -> Meditation + Blizzard + Fulgurous; Ark -> Herh",
        },
        {
            "mode": "training_cave",
            "slot_label": "Training Cave (ถ้ำฝึกฝน)",
            "current": RiftLoadout(
                name="Current Training Cave (EXP Optimized)",
                skills=["Earth's Will", "Speed Sword", "Demon Hunt", "Warrior Burn", "Giga Impact",
                        "Curved Blade", "Lightning Body", "Meditation", "Rage", "Burning Sword"],
                skill_levels=LEVELS,
                spirits=["Sala", "Ark", "Luga"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Earth",
                familiar_name="Ti-Ku-Rion",
                stones=cave_stones,
                mantra_level=1,
            ),
            "optimal": RiftLoadout(
                name="Add Wide AoE for Multi-Mob Waves",
                skills=["Earth's Will", "Speed Sword", "Supersonic", "Warrior Burn", "Red Lightning",
                        "Curved Blade", "Blizzard", "Meditation", "Fulgurous", "Burning Sword"],
                skill_levels=LEVELS,
                spirits=["Mum", "Zappy", "Luga"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Earth",
                familiar_name="Ti-Ku-Rion",
                stones=cave_stones,
                mantra_level=1,
            ),
            "swaps": "Keep Luga + 2x EXP Promo options! Swap Demon Hunt/Giga -> Supersonic/Red Lightning/Fulgurous for faster XP waves",
        },
        {
            "mode": "dragon_valley",
            "slot_label": "Dragon Valley (หุบเขามังกร - Ended/Closed)",
            "current": RiftLoadout(
                name="Event Closed (Reference Boss Template)",
                skills=["Burning Sword", "Demon Hunt", "Blizzard", "Wrath of Gods", "Curved Blade",
                        "Hellfire Slash", "Warrior Burn", "Meditation", "Speed Sword", "Earth's Will"],
                skill_levels=LEVELS,
                spirits=["Sala", "Noah", "Loar"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Fire",
                familiar_name="Hi-Ku-Reo",
                stones=sf_stones,
                mantra_level=1,
            ),
            "optimal": RiftLoadout(
                name="Recommended Reopen Build (Rave + WoG)",
                skills=["Burning Sword", "Demon Hunt", "Blizzard", "Wrath of Gods", "Curved Blade",
                        "Hellfire Slash", "Rave", "Meditation", "Speed Sword", "Earth's Will"],
                skill_levels=LEVELS,
                spirits=["Sala", "Noah", "Loar"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Fire",
                familiar_name="Hi-Ku-Reo",
                stones=sf_stones,
                mantra_level=1,
            ),
            "swaps": "Live status: หุบเขามังกรสิ้นสุดแล้ว (ended/closed). When open, use Warrior Burn -> Rave with Sala/Loar/Noah",
        },
        {
            "mode": "sleeping_flame",
            "slot_label": "Shelter of Sleeping Flame (ที่พักพิงของเพลิงที่หลับใหล)",
            "current": RiftLoadout(
                name="Live Audited (Sala100/Noah98/Loar99, Hi-Ku-Reo)",
                skills=["Burning Sword", "Demon Hunt", "Blizzard", "Wrath of Gods", "Curved Blade",
                        "Hellfire Slash", "Warrior Burn", "Meditation", "Speed Sword", "Earth's Will"],
                skill_levels=LEVELS,
                spirits=["Sala", "Noah", "Loar"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Fire",
                familiar_name="Hi-Ku-Reo",
                stones=sf_stones,
                mantra_level=1,
            ),
            "optimal": RiftLoadout(
                name="Upgrade: Warrior Burn -> Rave (or Dancing Waves)",
                skills=["Burning Sword", "Demon Hunt", "Blizzard", "Wrath of Gods", "Curved Blade",
                        "Hellfire Slash", "Rave", "Meditation", "Speed Sword", "Earth's Will"],
                skill_levels=LEVELS,
                spirits=["Sala", "Noah", "Loar"],
                spirit_levels=SPIRIT_LEVELS,
                familiar_element="Fire",
                familiar_name="Hi-Ku-Reo",
                stones=sf_stones,
                mantra_level=1,
            ),
            "swaps": "Spirits (Sala100+Noah98+Loar99), Hi-Ku-Reo, Shadow Wolf & 2x33% Extra ATK already optimal! Swap Warrior Burn -> Rave",
        },
    ]

    entries: list[dict] = []
    for c in cases:
        curr_s = evaluate_mode_loadout(db, c["current"], c["mode"])
        opt_s = evaluate_mode_loadout(db, c["optimal"], c["mode"])
        delta = round((opt_s.score / max(curr_s.score, 1e-9) - 1.0) * 100.0, 2)
        verdict = "KEEP_CURRENT" if delta <= 2.0 else "UPGRADE_RECOMMENDED"
        entries.append({
            "timestamp": ts,
            "mode": c["mode"],
            "slot_label": c["slot_label"],
            "current_filled": f"{curr_s.filled_slots}/{curr_s.max_slots}",
            "current_score": curr_s.score,
            "optimal_score": opt_s.score,
            "delta_pct": delta,
            "verdict": verdict,
            "current_key_setup": f"Familiar={c['current'].familiar_name}; Spirits={','.join(c['current'].spirits)}; Skills={len(c['current'].skills)}; Mantra=Lv.{c['current'].mantra_level}",
            "recommended_swaps": c["swaps"],
            "synergy_notes": " | ".join(curr_s.notes) if curr_s.notes else "Strong synergy alignment",
            "current_skills": c["current"].skills,
            "optimal_skills": c["optimal"].skills,
        })

    store = SetupBenchmarkStore(path=out_path)
    store.save_batch(entries, append=False)
    return entries


def print_immortal_and_rift_matrix() -> None:
    from slayer_companion.src.core import evaluate_rift_loadout

    db = SynergyDatabase()
    rift_stones = [
        SkillStoneSpec("Water", "Cooldown", "B"),
        SkillStoneSpec("Earth", "Time", "A"),
        SkillStoneSpec("Earth", "Heat", "A"),
    ]
    base_rift = ["Demon Hunt", "Strong Current", "Wrath of Gods", "Curved Blade", "Blizzard",
                 "Burning Sword", "Dancing Waves", "Speed Sword", "Earth's Will", "Meditation"]
    rave_rift = ["Demon Hunt", "Rave", "Wrath of Gods", "Curved Blade", "Blizzard",
                 "Burning Sword", "Dancing Waves", "Speed Sword", "Earth's Will", "Meditation"]

    print("\n=== Dimensional Rift Candidate Comparison (Mantra Lv.1 active) ===")
    rift_cands = [
        ("Current (10sk + Herh/Noah/Ark)", base_rift, ["Herh", "Noah", "Ark"]),
        ("10sk + Sala100/Loar99/Noah98", base_rift, ["Sala", "Loar", "Noah"]),
        ("Rave Lv.1 (rep StrongCur) + Herh/Noah/Ark", rave_rift, ["Herh", "Noah", "Ark"]),
        ("Rave Lv.1 (rep StrongCur) + Sala100/Loar99/Noah98", rave_rift, ["Sala", "Loar", "Noah"]),
        ("Rave Lv.1 (rep DancingWaves) + Sala100/Loar99/Noah98", [s if s != "Dancing Waves" else "Rave" for s in base_rift], ["Sala", "Loar", "Noah"]),
    ]
    base_score = None
    for name, sks, sps in rift_cands:
        ev = evaluate_rift_loadout(db, RiftLoadout(
            name=name, skills=sks, skill_levels=LEVELS, spirits=sps,
            spirit_levels=SPIRIT_LEVELS, familiar_element="Earth", familiar_name="Ti-Ku-Na",
            stones=rift_stones, mantra_level=1,
        ))
        if base_score is None:
            base_score = ev.dmg_per_min_index
        delta = (ev.dmg_per_min_index / base_score - 1.0) * 100.0
        print(f"  {name:<55} DMG/min={ev.dmg_per_min_index:>10,.1f} ({delta:+6.2f}%) dodge={ev.has_survival_dodge}")

    print("\n=== Slot 2 Boss (8/10 -> 10/10) With Rave vs Dancing Waves (Mantra Lv.1) ===")
    s2_base = ["Earth's Will", "Demon Hunt", "Speed Sword", "Burning Sword",
               "Curved Blade", "Strong Current", "Meditation", "Blizzard"]
    s2_cands = [
        ("Current 8/10 (2 EMPTY)", s2_base, ["Herh", "Noah", "Ark"]),
        ("10/10 (+WoG +Dancing Waves, Herh/Noah/Ark)", s2_base + ["Wrath of Gods", "Dancing Waves"], ["Herh", "Noah", "Ark"]),
        ("10/10 (+WoG +Rave Lv.1, Herh/Noah/Ark)", s2_base + ["Wrath of Gods", "Rave"], ["Herh", "Noah", "Ark"]),
        ("10/10 (+WoG +Rave Lv.1, Sala/Loar/Noah)", s2_base + ["Wrath of Gods", "Rave"], ["Sala", "Loar", "Noah"]),
    ]
    s2_ref = None
    for name, sks, sps in s2_cands:
        sc = evaluate_mode_loadout(db, RiftLoadout(
            name=name, skills=sks, skill_levels=LEVELS, spirits=sps,
            spirit_levels=SPIRIT_LEVELS, familiar_element="Earth", familiar_name="Ti-Ku-Na",
            stones=rift_stones, mantra_level=1,
        ), "boss")
        if s2_ref is None:
            s2_ref = sc.score
        print(f"  {name:<48} score={sc.score:>10,.1f} ({(sc.score/s2_ref - 1)*100:+6.2f}%)")

    print("\n=== Rave Lv.1-5 Scaling (Rift, Sala100/Loar99/Noah98, Mantra Lv.1) ===")
    ref_no_rave = evaluate_rift_loadout(db, RiftLoadout(
        name="NoRave", skills=base_rift, skill_levels=LEVELS, spirits=["Sala", "Loar", "Noah"],
        spirit_levels=SPIRIT_LEVELS, familiar_element="Earth", stones=rift_stones, mantra_level=1,
    )).dmg_per_min_index
    for lv in range(1, 6):
        lv_map = dict(LEVELS, Rave=lv)
        ev = evaluate_rift_loadout(db, RiftLoadout(
            name=f"Rave Lv.{lv}", skills=rave_rift, skill_levels=lv_map, spirits=["Sala", "Loar", "Noah"],
            spirit_levels=SPIRIT_LEVELS, familiar_element="Earth", stones=rift_stones, mantra_level=1,
        ))
        print(f"  Rave Lv.{lv} (echo {60+10*lv:>3}%): DMG/min={ev.dmg_per_min_index:>10,.1f} ({(ev.dmg_per_min_index/ref_no_rave - 1)*100:+6.2f}% vs Strong Current)")

    print("\n=== Mantra Lv.1-5 Scaling (Global Passive, 0 Slots Used) ===")
    ref_m0 = evaluate_rift_loadout(db, RiftLoadout(
        name="M0", skills=rave_rift, skill_levels=LEVELS, spirits=["Sala", "Loar", "Noah"],
        spirit_levels=SPIRIT_LEVELS, familiar_element="Earth", stones=rift_stones, mantra_level=0,
    )).dmg_per_min_index
    for lv in range(1, 6):
        ev = evaluate_rift_loadout(db, RiftLoadout(
            name=f"M{lv}", skills=rave_rift, skill_levels=LEVELS, spirits=["Sala", "Loar", "Noah"],
            spirit_levels=SPIRIT_LEVELS, familiar_element="Earth", stones=rift_stones, mantra_level=lv,
        ))
        print(f"  Mantra Lv.{lv} (+{20+10*lv:>2}% ATK & HP): DMG/min={ev.dmg_per_min_index:>10,.1f} ({(ev.dmg_per_min_index/ref_m0 - 1)*100:+6.2f}% vs No Mantra)")


if __name__ == "__main__":
    results = run_research()
    for r in results:
        print(f"[{r['verdict']:<19}] {r['slot_label']:<48} curr={r['current_score']:>10,.1f}  opt={r['optimal_score']:>10,.1f}  delta={r['delta_pct']:+6.1f}%")
        print(f"    -> {r['recommended_swaps']}")
    print_immortal_and_rift_matrix()
