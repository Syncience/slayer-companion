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
                familiar_element="Wind",
                familiar_name="Je-Pe-Rion",
                stones=wind_a3,
            ),
            "optimal": RiftLoadout(
                name="Optimal Stage Farm (Agile for Rage)",
                skills=["Agile", "Burning Sword", "Blizzard", "Red Lightning", "Earth's Will",
                        "Supersonic", "Meditation", "Fulgurous", "Speed Sword", "Thunderbolt Slash"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Mum", "Todd"],
                familiar_element="Wind",
                familiar_name="Je-Pe-Rion",
                stones=wind_a3,
            ),
            "swaps": "Swap Rage -> Agile (move speed) & Flame Wave -> Thunderbolt Slash on 18 MPW",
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
                familiar_element="Earth",
                familiar_name="Ti-Ku-Na",
                stones=rift_stones,
            ),
            "optimal": RiftLoadout(
                name="Fill 2 Empty Slots (WoG + Hellfire/Waves + Sala)",
                skills=["Wrath of Gods", "Earth's Will", "Demon Hunt", "Speed Sword", "Burning Sword",
                        "Curved Blade", "Strong Current", "Meditation", "Blizzard", "Dancing Waves"],
                skill_levels=LEVELS,
                spirits=["Sala", "Loar", "Noah"],
                familiar_element="Earth",
                familiar_name="Ti-Ku-Na",
                stones=rift_stones,
            ),
            "swaps": "Fill Slot 1 -> Wrath of Gods & Slot 10 -> Dancing Waves/Hellfire Slash; spirits -> Sala (Lv100) + Loar + Noah",
        },
        {
            "mode": "dimensional_rift",
            "slot_label": "Dimensional Rift (รอยแยกมิติ)",
            "current": RiftLoadout(
                name="Current Rift (Skills Optimal, Spirits Check)",
                skills=["Demon Hunt", "Strong Current", "Wrath of Gods", "Curved Blade", "Blizzard",
                        "Burning Sword", "Dancing Waves", "Speed Sword", "Earth's Will", "Meditation"],
                skill_levels=LEVELS,
                spirits=["Herh", "Noah", "Ark"],
                familiar_element="Earth",
                familiar_name="Ti-Ku-Na",
                stones=rift_stones,
            ),
            "optimal": RiftLoadout(
                name="Same 10 Skills + Sala Lv.100 / Loar",
                skills=["Demon Hunt", "Strong Current", "Wrath of Gods", "Curved Blade", "Blizzard",
                        "Burning Sword", "Dancing Waves", "Speed Sword", "Earth's Will", "Meditation"],
                skill_levels=LEVELS,
                spirits=["Sala", "Loar", "Noah"],
                familiar_element="Earth",
                familiar_name="Ti-Ku-Na",
                stones=rift_stones,
            ),
            "swaps": "Keep all 10 Skills + Ti-Ku-Na + Stones! Test swapping Ark/Herh -> Sala (Lv100) + Loar (Lv98)",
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
                familiar_element="Wind",
                familiar_name="Je-Pe-Rion",
                stones=wind_a3,
            ),
            "optimal": RiftLoadout(
                name="Add Fulgurous + Equip Wind Drago Beast",
                skills=["Supersonic", "Fulgurous", "Red Lightning", "Blizzard", "Agile",
                        "Thunderbolt Slash", "Earth's Will", "Speed Sword", "Meditation", "Burning Sword"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Herh", "Mum"],
                familiar_element="Wind",
                familiar_name="Je-Pe-Rion",
                stones=wind_a3,
            ),
            "swaps": "Equip EMPTY Beast Skill slot -> Wind Drago! Swap Warrior Burn -> Fulgurous & Lightning Stroke -> Thunderbolt Slash",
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
                familiar_element="Wind",
                familiar_name="Je-Ku-Rion",
                stones=wind_a3,
            ),
            "optimal": RiftLoadout(
                name="Add Meditation + Blizzard + Fulgurous + Herh",
                skills=["Supersonic", "Fulgurous", "Red Lightning", "Speed Sword", "Curved Blade",
                        "Blizzard", "Meditation", "Burning Sword", "Earth's Will", "Flame Wave"],
                skill_levels=LEVELS,
                spirits=["Zappy", "Herh", "Mum"],
                familiar_element="Wind",
                familiar_name="Je-Ku-Rion",
                stones=wind_a3,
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
                familiar_element="Earth",
                familiar_name="Ti-Ku-Rion",
                stones=cave_stones,
            ),
            "optimal": RiftLoadout(
                name="Add Wide AoE for Multi-Mob Waves",
                skills=["Earth's Will", "Speed Sword", "Supersonic", "Warrior Burn", "Red Lightning",
                        "Curved Blade", "Blizzard", "Meditation", "Fulgurous", "Burning Sword"],
                skill_levels=LEVELS,
                spirits=["Mum", "Zappy", "Luga"],
                familiar_element="Earth",
                familiar_name="Ti-Ku-Rion",
                stones=cave_stones,
            ),
            "swaps": "Keep Luga + 2x EXP Promo options! Swap Demon Hunt/Giga -> Supersonic/Red Lightning/Fulgurous for faster XP waves",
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
            "current_key_setup": f"Familiar={c['current'].familiar_name}; Spirits={','.join(c['current'].spirits)}; Skills={len(c['current'].skills)}",
            "recommended_swaps": c["swaps"],
            "synergy_notes": " | ".join(curr_s.notes) if curr_s.notes else "Strong synergy alignment",
            "current_skills": c["current"].skills,
            "optimal_skills": c["optimal"].skills,
        })

    store = SetupBenchmarkStore(path=out_path)
    store.save_batch(entries, append=False)
    return entries


if __name__ == "__main__":
    results = run_research()
    for r in results:
        print(f"[{r['verdict']:<19}] {r['slot_label']:<42} curr={r['current_score']:>10,.1f}  opt={r['optimal_score']:>10,.1f}  delta={r['delta_pct']:+6.1f}%")
        print(f"    -> {r['recommended_swaps']}")
        if r["synergy_notes"]:
            print(f"    note: {r['synergy_notes']}")
