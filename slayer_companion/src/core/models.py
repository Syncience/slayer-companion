"""Typed domain models for Slayer Legend calculations, history, and advisory."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class StageData:
    stage: int
    region: str
    area: str
    zone: str
    mpw: int
    enemy_hp: float
    boss_hp: float
    boss_atk: float
    attack_speed: float
    miss: float
    accuracy: float
    gold_per_kill: float
    cube_per_kill: float
    exp_per_kill: float
    stone_prob: float
    equip_prob: float
    dice_earned: float
    gold_factor: float
    ad_gold: float
    idle_gold: float
    idle_exp: float
    idle_cubes: float
    idle_stones: float
    idle_dice: float
    idle_soul: float
    idle_diamond: float
    source: str = "verified"

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "StageData":
        return cls(**{k: raw[k] for k in cls.__dataclass_fields__})

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SoulData:
    id: int
    stage_main: int
    soul_type: int
    soul_prob: float
    soul_amount: float
    stage_start: int
    source: str = "verified"

    @property
    def soul_name(self) -> str:
        return {13: "SOUL GREEN", 14: "SOUL BLUE", 15: "SOUL RED"}.get(
            self.soul_type, "SOUL UNKNOWN"
        )

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "SoulData":
        return cls(**{k: raw[k] for k in cls.__dataclass_fields__})


@dataclass(slots=True)
class PlayerProfile:
    max_stage: int = 795
    extra_gold_pct: float = 273.0
    extra_exp_pct: float = 0.0
    zeke_wisdom_pct: float = 0.0
    companion_soul_pct: float = 0.0
    todd_level: str = "I"
    todd_partner: bool = True
    luga_level: str = "NA"
    luga_partner: bool = False
    gold_blessing: bool = True
    exp_blessing: bool = True
    cube_blessing: bool = True
    equip_blessing: bool = True
    idle_time_min: float = 300.0
    character_name: str = "Sychronobi"
    character_level: int = 1703

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "PlayerProfile":
        valid = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
        return cls(**valid)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class EventBuffs:
    cube_mult: float = 1.0
    gold_mult: float = 1.0
    exp_mult: float = 1.0
    equip_mult: float = 1.0
    soul_mult: float = 1.0
    hot_time: bool = True
    label: str = "Normal (Hot Time)"

    @property
    def active_tags(self) -> list[str]:
        tags: list[str] = []
        if self.cube_mult > 1.0:
            tags.append(f"{self.cube_mult:g}x Cube")
        if self.gold_mult > 1.0:
            tags.append(f"{self.gold_mult:g}x Gold")
        if self.exp_mult > 1.0:
            tags.append(f"{self.exp_mult:g}x EXP")
        if self.equip_mult > 1.0:
            tags.append(f"{self.equip_mult:g}x Equip")
        if self.soul_mult > 1.0:
            tags.append(f"{self.soul_mult:g}x Soul")
        if self.hot_time:
            tags.append("Hot Time")
        return tags or ["Normal"]

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "EventBuffs":
        valid = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
        return cls(**valid)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["active_tags"] = self.active_tags
        return data


@dataclass(slots=True)
class LiveCalibration:
    enabled: bool = True
    ref_stage: int = 795
    observed_gold_per_kill: float = 8_048_837_819_178_503.0
    observed_exp_per_kill: float = 1_383_598_746.0

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "LiveCalibration":
        valid = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
        return cls(**valid)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class StageCandidate:
    stage: int
    clear_time_s: float
    farm_time_min: float = 60.0

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "StageCandidate":
        return cls(
            stage=int(raw["stage"]),
            clear_time_s=float(raw["clear_time_s"]),
            farm_time_min=float(raw.get("farm_time_min", 60.0)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ClearRecord:
    timestamp: str
    stage: int
    mpw: int
    clear_time_s: float
    source: str = "manual"
    event_tag: str = "Normal"
    notes: str = ""

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ClearRecord":
        return cls(
            timestamp=str(raw["timestamp"]),
            stage=int(raw["stage"]),
            mpw=int(raw["mpw"]),
            clear_time_s=round(float(raw["clear_time_s"]), 3),
            source=str(raw.get("source", "manual")),
            event_tag=str(raw.get("event_tag", "Normal")),
            notes=str(raw.get("notes", "")),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class StageYield:
    stage: int
    stage_name: str
    mpw: int
    source: str
    soul_name: str
    clear_time_s: float
    farm_time_min: float
    clears_per_hour: float
    gold_per_min: float
    exp_per_min: float
    cubes_per_min: float
    stones_per_min: float
    diamonds_per_min: float
    souls_per_min: float
    equip_per_min: float
    gold_total: float
    exp_total: float
    cubes_total: float
    stones_total: float
    diamonds_total: float
    souls_total: float
    equip_total: float
    score_gold_exp: float = 0.0
    score_misc: float = 0.0
    score_overall: float = 0.0
    time_source: str = "input"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class OfflineHuntResult:
    max_stage: int
    stage_name: str
    idle_time_min: float
    gold_gain: float
    exp_gain: float
    cube_gain: float
    stone_gain: float
    soul_gain: float
    dice_gain: float
    diamond_gain: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class MpwBenchmark:
    mpw: int
    run_count: int
    stage_count: int
    avg_clear_s: float | None
    median_clear_s: float | None
    min_clear_s: float | None
    max_clear_s: float | None
    best_stage_for_metric: int | None = None
    best_metric_per_min: float | None = None
    breakeven_vs_winner_s: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class AdvisorResult:
    objective: str
    event_mode_label: str
    headline: str
    summary_th: str
    recommended_stage: int
    recommended_mpw: int
    recommended_clear_s: float
    recommended_time_source: str
    recommended_metric_per_min: float
    advantage_pct_vs_runner_up: float
    breakeven_note_th: str
    offline_verdict_th: str
    mpw_benchmarks: list[MpwBenchmark] = field(default_factory=list)
    candidate_table: list[dict[str, Any]] = field(default_factory=list)
    action_checklist_th: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["mpw_benchmarks"] = [b.to_dict() for b in self.mpw_benchmarks]
        return data
