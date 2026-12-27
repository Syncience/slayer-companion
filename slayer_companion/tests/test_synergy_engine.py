"""Unit tests for the Slayer Legend wiki-backed skill/spirit/familiar/stone synergy engine."""

from __future__ import annotations

import unittest

from slayer_companion.src.core import (
    RiftLoadout,
    SkillStoneSpec,
    SynergyDatabase,
    compare_rift_loadouts,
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


if __name__ == "__main__":
    unittest.main()
