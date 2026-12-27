"""Dataset loader and stage lookup utilities (Stages 1-1500, Soul Main 1-75)."""

from __future__ import annotations

import json
import math
from pathlib import Path

from .models import SoulData, StageData

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class SlayerDataset:
    def __init__(self, stages: list[StageData], souls: list[SoulData]) -> None:
        self.stages: dict[int, StageData] = {s.stage: s for s in stages}
        self.souls: dict[int, SoulData] = {s.stage_main: s for s in souls}
        self.min_stage = min(self.stages) if self.stages else 1
        self.max_stage = max(self.stages) if self.stages else 1
        self.max_soul_main = max(self.souls) if self.souls else 1

    def get_stage(self, stage: int) -> StageData:
        if stage in self.stages:
            return self.stages[stage]
        clamped = max(self.min_stage, min(self.max_stage, int(stage)))
        return self.stages[clamped]

    def get_soul_for_stage(self, stage: int) -> SoulData:
        stage_main = max(1, math.ceil(stage / 20.0))
        if stage_main in self.souls:
            return self.souls[stage_main]
        clamped = max(1, min(self.max_soul_main, stage_main))
        return self.souls[clamped]

    def find_nearest_stages_by_mpw(
        self,
        max_stage: int,
        mpw_targets: tuple[int, ...] = (4, 10, 18),
        lookback: int = 160,
    ) -> list[StageData]:
        """Return the highest stage <= max_stage for each requested MPW bracket."""
        results: list[StageData] = []
        floor_stage = max(self.min_stage, max_stage - lookback)
        for mpw in mpw_targets:
            found = None
            for s in range(min(max_stage, self.max_stage), floor_stage - 1, -1):
                st = self.stages.get(s)
                if st is not None and st.mpw == mpw:
                    found = st
                    break
            if found is not None:
                results.append(found)
        return results

    def find_top_stages_per_mpw(
        self,
        max_stage: int,
        mpw_targets: tuple[int, ...] = (4, 10, 18),
        per_bracket: int = 2,
        lookback: int = 180,
    ) -> list[StageData]:
        """Return up to `per_bracket` recent stages for each MPW bracket <= max_stage."""
        results: list[StageData] = []
        floor_stage = max(self.min_stage, max_stage - lookback)
        for mpw in mpw_targets:
            picked: list[StageData] = []
            for s in range(min(max_stage, self.max_stage), floor_stage - 1, -1):
                st = self.stages.get(s)
                if st is not None and st.mpw == mpw:
                    picked.append(st)
                    if len(picked) >= per_bracket:
                        break
            results.extend(picked)
        return results


def load_default_dataset(data_dir: Path | None = None) -> SlayerDataset:
    base = data_dir or DEFAULT_DATA_DIR
    stages_raw = json.loads((base / "stagedata.json").read_text(encoding="utf-8"))
    souls_raw = json.loads((base / "souldata.json").read_text(encoding="utf-8"))
    stages = [StageData.from_dict(item) for item in stages_raw]
    souls = [SoulData.from_dict(item) for item in souls_raw]
    return SlayerDataset(stages=stages, souls=souls)
