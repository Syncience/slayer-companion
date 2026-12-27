"""Public interface for Slayer Companion core domain module."""

from .advisor import build_advisor_report
from .calculator import (
    SPIRIT_SKILL_BONUS,
    compute_offline_hunt,
    evaluate_stage,
    evaluate_stages,
    format_compact,
    resolve_effective_multipliers,
)
from .dataset import SlayerDataset, load_default_dataset
from .history_store import HistoryStore
from .models import (
    AdvisorResult,
    ClearRecord,
    EventBuffs,
    LiveCalibration,
    MpwBenchmark,
    OfflineHuntResult,
    PlayerProfile,
    SoulData,
    StageCandidate,
    StageData,
    StageYield,
)
from .synergy_engine import (
    LoadoutEvaluation,
    RiftLoadout,
    SkillStoneSpec,
    SynergyDatabase,
    compare_rift_loadouts,
    evaluate_rift_loadout,
)

__all__ = [
    "AdvisorResult",
    "ClearRecord",
    "EventBuffs",
    "HistoryStore",
    "LiveCalibration",
    "LoadoutEvaluation",
    "MpwBenchmark",
    "OfflineHuntResult",
    "PlayerProfile",
    "RiftLoadout",
    "SPIRIT_SKILL_BONUS",
    "SkillStoneSpec",
    "SlayerDataset",
    "SoulData",
    "StageCandidate",
    "StageData",
    "StageYield",
    "SynergyDatabase",
    "build_advisor_report",
    "compare_rift_loadouts",
    "compute_offline_hunt",
    "evaluate_rift_loadout",
    "evaluate_stage",
    "evaluate_stages",
    "format_compact",
    "load_default_dataset",
    "resolve_effective_multipliers",
]
