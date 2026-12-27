"""Unit tests for expanded dataset, math engine, history store, and event advisor."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from slayer_companion.src.core import (
    EventBuffs,
    HistoryStore,
    LiveCalibration,
    PlayerProfile,
    StageCandidate,
    build_advisor_report,
    compute_offline_hunt,
    evaluate_stage,
    evaluate_stages,
    load_default_dataset,
    resolve_effective_multipliers,
)
from slayer_companion.src.core.advisor import verify_stage_pair_breakeven


class TestDatasetAndCalculator(unittest.TestCase):
    def setUp(self) -> None:
        self.ds = load_default_dataset()
        self.profile = PlayerProfile()
        self.cal = LiveCalibration()

    def test_dataset_expanded_bounds(self) -> None:
        self.assertEqual(self.ds.min_stage, 1)
        self.assertEqual(self.ds.max_stage, 2000)
        self.assertGreaterEqual(self.ds.max_soul_main, 100)
        self.assertEqual(self.ds.get_stage(790).mpw, 18)
        self.assertEqual(self.ds.get_stage(790).region, "Cliff Edge")
        self.assertEqual(self.ds.get_stage(790).zone, "X")
        self.assertEqual(self.ds.get_stage(795).source, "master_optimizer_verified")
        self.assertEqual(self.ds.get_stage(1000).source, "master_optimizer_verified")
        self.assertEqual(self.ds.get_stage(2000).source, "master_optimizer_verified")
        self.assertEqual(self.ds.get_stage(2000).mpw, 18)
        self.assertGreater(self.ds.get_stage(2000).cube_per_kill, self.ds.get_stage(1000).cube_per_kill)
        self.assertGreater(self.ds.get_soul_for_stage(2000).soul_amount, self.ds.get_soul_for_stage(1000).soul_amount)

    def test_soul_extrapolation_cycle(self) -> None:
        # Verified Master Optimizer cycle: mod 0 -> Red (15), mod 1 -> Green (13), mod 2 -> Blue (14)
        s50 = self.ds.souls[50]
        s51 = self.ds.souls[51]
        s52 = self.ds.souls[52]
        s53 = self.ds.souls[53]
        s54 = self.ds.souls[54]
        self.assertEqual(s50.soul_type, 14)
        self.assertEqual(s51.soul_type, 15)
        self.assertEqual(s52.soul_type, 13)
        self.assertEqual(s53.soul_type, 14)
        self.assertEqual(s54.soul_type, 15)
        self.assertAlmostEqual(s52.soul_amount / s51.soul_amount, 2.5, delta=0.1)
        self.assertAlmostEqual(s53.soul_amount / s52.soul_amount, 1.1, delta=0.05)
        self.assertAlmostEqual(s54.soul_amount / s52.soul_amount, 1.2, delta=0.05)

    def test_live_calibration_matches_observed_stage_795(self) -> None:
        mults = resolve_effective_multipliers(self.ds, self.profile, self.cal)
        self.assertEqual(mults["mode"], "live_calibrated")
        # Observed Gold/kill / Stage 795 base gold = 285,496x
        self.assertGreater(mults["gold_ratio_vs_theo"], 1500.0)
        self.assertGreater(mults["exp_ratio_vs_theo"], 140.0)

        y = evaluate_stage(self.ds, self.profile, StageCandidate(795, 43.2, 60.0), calibration=self.cal)
        # With 4 MPW * 10 waves + 10 end chest = 50 gold-equiv kills per clear
        expected_gold_per_min = 8_048_837_819_178_503.0 * 50.0 * (60.0 / 43.2)
        self.assertAlmostEqual(y.gold_per_min, expected_gold_per_min, delta=expected_gold_per_min * 0.001)

    def test_theoretical_mode_matches_legacy_baseline(self) -> None:
        cal_off = LiveCalibration(enabled=False)
        y = evaluate_stage(self.ds, self.profile, StageCandidate(659, 67.773, 60.0), calibration=cal_off)
        # Legacy sheet value for Stage 659 Gold (60 min) was ~5.2907e15
        self.assertAlmostEqual(y.gold_total, 5.290713e15, delta=5.290713e15 * 0.005)

    def test_event_2x_cube_doubles_cube_yield(self) -> None:
        y1 = evaluate_stage(self.ds, self.profile, StageCandidate(790, 60.0, 60.0), events=EventBuffs(cube_mult=1.0), calibration=self.cal)
        y2 = evaluate_stage(self.ds, self.profile, StageCandidate(790, 60.0, 60.0), events=EventBuffs(cube_mult=2.0), calibration=self.cal)
        self.assertAlmostEqual(y2.cubes_per_min, y1.cubes_per_min * 2.0, delta=1e-3)

    def test_scores_are_dynamically_normalized(self) -> None:
        cands = [
            StageCandidate(795, 43.2, 60.0),
            StageCandidate(790, 59.6, 60.0),
            StageCandidate(785, 51.0, 60.0),
        ]
        yields = evaluate_stages(self.ds, self.profile, cands, calibration=self.cal)
        self.assertTrue(any(y.score_gold_exp > 1.99 for y in yields))
        self.assertTrue(all(0.0 < y.score_overall <= 6.0 for y in yields))

    def test_offline_hunt_cube_event_scaling(self) -> None:
        o1 = compute_offline_hunt(self.ds, self.profile, events=EventBuffs(cube_mult=1.0))
        o2 = compute_offline_hunt(self.ds, self.profile, events=EventBuffs(cube_mult=2.0))
        self.assertEqual(o2.cube_gain, o1.cube_gain * 2.0)


class TestHistoryAndAdvisor(unittest.TestCase):
    def setUp(self) -> None:
        self.ds = load_default_dataset()
        self.profile = PlayerProfile(max_stage=795)
        self.cal = LiveCalibration()

    def test_history_store_mpw_aggregation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            hs = HistoryStore(path=Path(td) / "hist.json", seed_if_missing=False)
            hs.add_record(795, 4, 42.0, source="adb_wrap")
            hs.add_record(795, 4, 44.0, source="adb_wrap")
            hs.add_record(790, 18, 60.0, source="manual")
            benches = {b.mpw: b for b in hs.mpw_benchmarks()}
            self.assertEqual(benches[4].run_count, 2)
            self.assertAlmostEqual(benches[4].avg_clear_s or 0.0, 43.0)
            self.assertEqual(benches[18].run_count, 1)
            self.assertEqual(benches[10].run_count, 0)
            self.assertEqual(len(hs.list_records(mpw=4)), 2)

    def test_advisor_2x_cube_prefers_18_mpw_and_computes_breakeven(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            hs = HistoryStore(path=Path(td) / "hist.json", seed_if_missing=False)
            hs.add_record(795, 4, 43.2, source="adb_live_sample")
            report = build_advisor_report(
                self.ds,
                self.profile,
                EventBuffs(cube_mult=2.0, label="2x Cube Event"),
                hs,
                calibration=self.cal,
                goal="auto_event",
            )
            self.assertEqual(report.objective, "cubes")
            self.assertEqual(report.recommended_mpw, 18)
            self.assertGreater(report.advantage_pct_vs_runner_up, 50.0)
            self.assertIn("18 MPW", report.breakeven_note_th)

            be = verify_stage_pair_breakeven(
                self.ds, self.profile, 795, 43.2, 790,
                events=EventBuffs(cube_mult=2.0), calibration=self.cal, metric="cubes",
            )
            # 18 MPW (181 drops) vs 4 MPW (41 drops) -> ~4.4x * 43.2s (~189s)
            self.assertGreater(be, 150.0)


if __name__ == "__main__":
    unittest.main()
