"""Fetch structured Slayer Legend Wiki JSON datasets (skills, familiars, spirits, companions)."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

BASE_URL = "https://slayerlegend.wiki/data"
FILES = {
    "skills.json": "skills.json",
    "familiars.json": "familiars.json",
    "prime_familiars.json": "prime-familiars.json",
    "spirits.json": "spirit-characters.json",
    "companions.json": "companion-characters.json",
}


def fetch_all(out_dir: Path | None = None) -> dict[str, int]:
    target_dir = out_dir or Path(__file__).resolve().parent
    target_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    for local_name, remote_name in FILES.items():
        url = f"{BASE_URL}/{remote_name}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=25).read().decode("utf-8")
        data = json.loads(raw)
        (target_dir / local_name).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        if isinstance(data, list):
            counts[local_name] = len(data)
        elif isinstance(data, dict):
            for key in ("primeFamiliars", "spirits", "skills", "familiars"):
                if key in data and isinstance(data[key], list):
                    counts[local_name] = len(data[key])
                    break
            else:
                counts[local_name] = len(data)
    return counts


if __name__ == "__main__":
    summary = fetch_all()
    for name, count in summary.items():
        print(f"Fetched {name}: {count} entries")
