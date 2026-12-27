# Slayer Companion (`SL-01`)

Automated farming calculator platform and Google Sheet v2 companion for **Slayer Legend**.

## Features
- **Expanded Dataset:** Stages `1–1000` verified + `1001–1500` extrapolated (`STAGEDATA`) and Soul Main `1–75` (`SOULDATA`).
- **Live-Calibrated Math Engine:** Derives exact effective Gold and EXP multipliers directly from observed in-game kills (fixing the `1,542x` Gold / `142x` EXP gap in the legacy sheet) and supports Theoretical Mode.
- **Smart Farming Advisor & Event Buff Optimizer:** Detects active events (such as `2x Cube Event`, `2x Gold`, `2x EXP`, `Hot Time`) and recommends the best stage across `4 MPW`, `10 MPW`, and `18 MPW` with **break-even clear time** analysis.
- **Clear Time History & MPW Benchmark:** Stores measured runs and aggregates average/median/min/max clear time by stage and MPW bracket.
- **Passive Read-Only BlueStacks ADB Tracker:** Measures `#FF8E00` wave-bar wrap durations from `127.0.0.1:5555` without sending any touch/key inputs.
- **Google Sheet v2 Sync:** Creates and updates a clean 5-tab spreadsheet (`Calculator`, `MATHS`, `ClearHistory`, `STAGEDATA`, `SOULDATA`) via `gsheets` CLI.

## Quick Start

```powershell
# Start local web dashboard on http://127.0.0.1:8765
python -m slayer_companion.src.web.server

# Run automated test suite
python -m unittest discover -s slayer_companion/tests -v

# Create or sync Google Sheet v2
python -m slayer_companion.src.adapters.sheets_sync --sync
```
