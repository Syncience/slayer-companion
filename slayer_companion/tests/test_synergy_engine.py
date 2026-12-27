"""Unit tests for the Slayer Legend wiki-backed skill/spirit/familiar/stone synergy engine."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from slayer_companion.src.core import (
    RiftLoadout,
    SetupBenchmarkStore,
    SkillStoneSpec,
    SynergyDatabase,
    compare_rift_loadouts,
    evaluate_mode_loadout,
    evaluate_rift_loadout,
)


class TestSynergyEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.db = SynergyDatabase()

    def test_wiki_database_loaded(self) -> None:
        self.assertGreaterEqual(len(self.db.skills), 40)
        self.assertEqual(len(self.db.spirits), 12)
        self.assertEqual(len(self.db.familiars), 12)
        self.assertEqual(len(self.db.prime_familiars), 16)
        self.assertEqual(len(self.db.companions), 4)

    def test_mob_only_spirit_flagged_in_rift(self) -> None:
        loadout = RiftLoadout(
            name="WithZappy",
            skills=["Demon Hunt", "Meditation", "Wrath of Gods", "Earth's Will", "Speed Sword", "Curved Blade", "Burning Sword", "Blizzard", "Strong Current", "Dancing Waves"],
            spirits=["Loar", "Sala", "Zappy"],
            familiar_element="Earth",
            familiar_name="Ti-Ku-Na",
            stones=[
                SkillStoneSpec("Water", "Cooldown", "B"),
                SkillStoneSpec("Earth", "Time", "A"),
                SkillStoneSpec("Earth", "Heat", "A"),
            ],
        )
        res = evaluate_rift_loadout(self.db, loadout)
        self.assertEqual(res.boss_spirit_count, 2)
        self.assertTrue(any("Zappy" in w for w in res.spirit_warnings))
        self.assertTrue(res.has_survival_dodge)
        self.assertGreater(res.meditation_casts_per_min, 4.0)

    def test_boss_spirit_beats_mob_spirit(self) -> None:
        base_skills = ["Demon Hunt", "Meditation", "Wrath of Gods", "Earth's Will", "Speed Sword", "Curved Blade", "Burning Sword", "Blizzard", "Strong Current", "Dancing Waves"]
        stones = [
            SkillStoneSpec("Water", "Cooldown", "B"),
            SkillStoneSpec("Earth", "Time", "A"),
            SkillStoneSpec("Earth", "Heat", "A"),
        ]
        curr = RiftLoadout(name="MobSpirit", skills=base_skills, spirits=["Loar", "Sala", "Zappy"], familiar_element="Earth", stones=stones)
        boss = RiftLoadout(name="BossSpirits", skills=base_skills, spirits=["Loar", "Sala", "Noah"], familiar_element="Earth", stones=stones)
        cmp_res = compare_rift_loadouts(self.db, curr, [boss])
        self.assertEqual(cmp_res["decision"], "UPGRADE")
        self.assertEqual(cmp_res["best_name"], "BossSpirits")
        self.assertGreater(cmp_res["delta_pct_vs_current"], 5.0)

    def test_element_and_stone_synergy_match_recorded(self) -> None:
        loadout = RiftLoadout(
            name="EarthSynergy",
            skills=["Demon Hunt", "Giga Impact", "Meditation", "Wrath of Gods", "Earth's Will", "Speed Sword", "Curved Blade", "Burning Sword", "Strong Current", "Dancing Waves"],
            spirits=["Loar", "Sala", "Noah"],
            familiar_element="Earth",
            familiar_name="Ti-Ku-Na",
            stones=[
                SkillStoneSpec("Water", "Cooldown", "B"),
                SkillStoneSpec("Earth", "Time", "A"),
                SkillStoneSpec("Earth", "Heat", "A"),
            ],
        )
        res = evaluate_rift_loadout(self.db, loadout)
        self.assertTrue(any("Meditation" in n for n in res.stone_synergy_notes))
        self.assertTrue(any("Wrath of Gods" in n for n in res.stone_synergy_notes))
        self.assertTrue(any("Earth's Will" in n for n in res.stone_synergy_notes))
        self.assertGreater(len(res.synergy_graph), 4)

    def test_mode_discrimination_and_empty_slot_penalty(self) -> None:
        farm_set = RiftLoadout(
            name="Farm",
            skills=["Fulgurous", "Red Lightning", "Blizzard", "Supersonic", "Meditation", "Speed Sword", "Earth's Will", "Burning Sword", "Curved Blade", "Agile"],
            spirits=["Mum", "Zappy", "Kart"],
        )
        incomplete_boss = RiftLoadout(
            name="IncompleteBoss",
            skills=["Demon Hunt", "Earth's Will", "Speed Sword", "Burning Sword", "Curved Blade", "Strong Current", "Meditation", "Blizzard"],
            spirits=["Sala", "Loar", "Noah"],
        )
        full_boss = RiftLoadout(
            name="FullBoss",
            skills=["Demon Hunt", "Wrath of Gods", "Earth's Will", "Speed Sword", "Burning Sword", "Curved Blade", "Strong Current", "Meditation", "Blizzard", "Dancing Waves"],
            spirits=["Sala", "Loar", "Noah"],
        )
        s_farm = evaluate_mode_loadout(self.db, farm_set, "stage_farm")
        s_boss_on_farm = evaluate_mode_loadout(self.db, full_boss, "stage_farm")
        self.assertGreater(s_farm.score, s_boss_on_farm.score)

        s_inc = evaluate_mode_loadout(self.db, incomplete_boss, "boss")
        s_full = evaluate_mode_loadout(self.db, full_boss, "boss")
        self.assertEqual(s_inc.filled_slots, 8)
        self.assertGreater(s_full.score, s_inc.score)

    def test_setup_benchmark_store_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            store = SetupBenchmarkStore(path=Path(td) / "bench.json")
            store.save_batch([{"mode": "boss", "current_score": 100.0, "optimal_score": 140.0}])
            latest = store.latest_by_mode()
            self.assertIn("boss", latest)
            self.assertEqual(latest["boss"]["optimal_score"], 140.0)

    def test_rave_and_mantra_none_element_safe_and_impact(self) -> None:
        base_skills = [
            "Demon Hunt",
            "Meditation",
            "Wrath of Gods",
            "Earth's Will",
            "Speed Sword",
            "Curved Blade",
            "Burning Sword",
            "Blizzard",
            "Dancing Waves",
        ]
        stones = [
            SkillStoneSpec("Water", "Cooldown", "B"),
            SkillStoneSpec("Earth", "Time", "A"),
            SkillStoneSpec("Earth", "Heat", "A"),
        ]
        no_rave = RiftLoadout(
            name="NoRave",
            skills=base_skills,
            skill_levels={"Rave": 1},
            spirits=["Sala", "Loar", "Noah"],
            familiar_element="Earth",
            stones=stones,
        )
        with_rave = RiftLoadout(
            name="WithRave",
            skills=base_skills + ["Rave"],
            skill_levels={"Rave": 1},
            spirits=["Sala", "Loar", "Noah"],
            familiar_element="Earth",
            stones=stones,
        )
        e_no = evaluate_rift_loadout(self.db, no_rave)
        e_rave = evaluate_rift_loadout(self.db, with_rave)
        self.assertIn("Rave", e_rave.skill_breakdown)
        self.assertGreater(e_rave.dmg_per_min_index, e_no.dmg_per_min_index)
        self.assertTrue(any("Rave" in edge["from"] for edge in e_rave.synergy_graph))

        farm_with_rave = evaluate_mode_loadout(self.db, with_rave, "stage_farm")
        self.assertIn("Rave", farm_with_rave.misaligned_skills)

        m0 = evaluate_rift_loadout(self.db, with_rave)
        m1 = evaluate_rift_loadout(
            self.db,
            RiftLoadout(
                name="Mantra1",
                skills=base_skills + ["Rave"],
                skill_levels={"Rave": 1},
                spirits=["Sala", "Loar", "Noah"],
                familiar_element="Earth",
                stones=stones,
                mantra_level=1,
            ),
        )
        m5 = evaluate_rift_loadout(
            self.db,
            RiftLoadout(
                name="Mantra5",
                skills=base_skills + ["Rave"],
                skill_levels={"Rave": 1},
                spirits=["Sala", "Loar", "Noah"],
                familiar_element="Earth",
                stones=stones,
                mantra_level=5,
            ),
        )
        self.assertGreater(m1.dmg_per_min_index, m0.dmg_per_min_index)
        self.assertGreater(m5.dmg_per_min_index, m1.dmg_per_min_index)
        self.assertTrue(any("Mantra" in edge["from"] for edge in m1.synergy_graph))
        self.assertAlmostEqual(m1.dmg_per_min_index / m0.dmg_per_min_index, 1.30, delta=0.05)
        self.assertAlmostEqual(m5.dmg_per_min_index / m0.dmg_per_min_index, 1.70, delta=0.08)


if __name__ == "__main__":
    unittest.main()
