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

__all__ = [
    "AdvisorResult",
    "ClearRecord",
    "EventBuffs",
    "HistoryStore",
    "LiveCalibration",
    "MpwBenchmark",
    "OfflineHuntResult",
    "PlayerProfile",
    "SPIRIT_SKILL_BONUS",
    "SlayerDataset",
    "SoulData",
    "StageCandidate",
    "StageData",
    "StageYield",
    "build_advisor_report",
    "compute_offline_hunt",
    "evaluate_stage",
    "evaluate_stages",
    "format_compact",
    "load_default_dataset",
    "resolve_effective_multipliers",
]
