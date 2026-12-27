# Slayer Companion

Automated farming calculator, passive BlueStacks ADB clear-time tracker, MPW benchmark history, and Google Sheet v2 sync for **Slayer Legend** (zero runtime dependencies, Python 3.10+ stdlib only).

## Features

- **Expanded Stage & Soul Dataset:** Stages `1-1000` verified plus `1001-1500` extrapolated (`STAGEDATA`), and Soul Main `1-75` (`SOULDATA`).
- **Live-Calibrated Math Engine:** Derives effective Gold and EXP multipliers directly from observed in-game kill rewards, alongside Theoretical Mode.
- **Event-Aware Smart Farming Advisor:** Detects active events (such as `2x Cube Event`, `2x Gold`, `2x EXP`, `2x Equip`, `Hot Time`) and recommends the best stage across `4 MPW`, `10 MPW`, and `18 MPW` with break-even clear time analysis.
- **Clear Time History & MPW Benchmarks:** Stores measured runs in `slayer_companion/data/clear_history.json` and computes count, average, median, min, and max clear times per stage and MPW bracket.
- **Passive Read-Only BlueStacks ADB Tracker:** Measures `#FF8E00` wave-bar wrap durations from `127.0.0.1:5555` using screenshot pulls only (no touch/key input).
- **Local Web Console:** Zero-build dark analytics dashboard served at `http://127.0.0.1:8765`.
- **Google Sheet v2 Sync:** Creates and updates a 5-tab spreadsheet (`Calculator`, `MATHS`, `ClearHistory`, `STAGEDATA`, `SOULDATA`) via the `gsheets` CLI.

## Architecture

- `slayer_companion/src/core/` — Pure domain models, dataset loader, calculator engine, history store, and advisor.
- `slayer_companion/src/adapters/` — External I/O boundaries (`adb_collector.py`, `sheets_sync.py`).
- `slayer_companion/src/web/` — Stdlib `ThreadingHTTPServer` REST API and static frontend (`HTML/CSS/JS`).
- `doc/TECHNICAL_SPEC_SL-01.md` — Technical specification and scaling formulas.

## Quick Start

```powershell
# Start the local web dashboard (http://127.0.0.1:8765)
python -m slayer_companion.src.web.server

# Run automated unit and integration tests
python -m unittest discover -s slayer_companion/tests -v

# Configure Google Sheet v2 sync (copy example config and set your Sheet ID)
Copy-Item slayer_companion/data/sheet_config.example.json slayer_companion/data/sheet_config.json
python -m slayer_companion.src.adapters.sheets_sync --sync
```
