# Technical Specification: SL-01 — Slayer Legend Automated Farming Calculator Platform & Google Sheet v2

- **Feature ID:** `SL-01`
- **Branch:** `feature/SL-01-slayer-companion-platform`
- **Date:** 2026-12-27
- **Governing AI-DLC Department:** `sdlc-architecture-and-craft` (Deep Modules, zero circular dependencies, deterministic UI checks)

## 1. Problem Statement & User Impact

The legacy Slayer Legend Google Sheet (`1Zc_Jr8buAZP7cNuunmDj3iBu3erSTa3fTPY9x26i8LQ`) has four critical defects that make live farming decisions unreliable:

1. **Stale / Hardcoded Efficiency Scores:** `MATHS!V3:X4` contain static numbers instead of formulas, so `BEST GOLD & EXP`, `BEST MISC`, and `BEST OVERALL` never recalculate when inputs change.
2. **Broken Entry 2 Layout & Formula Errors:** On `Stage Compare Calculator`, Stage `661` overwrote the `ENTRY 2` label (`B27`) while `C28` is orphaned. Legacy tabs contain `36` `#REF!` errors (`OLD SETUP`) and `97` `#DIV/0!` errors (`StageDetails`).
3. **Stage 1000 Cap:** `STAGEDATA` stops at Stage `1000` and `SOULDATA` stops at Stage Main `50` (Stage `981–1000`).
4. **Massive Live Multiplier Gap:** Direct passive capture from BlueStacks (`127.0.0.1:5555`, Stage `795` — `ขอบหน้าผา 15`, 4 MPW, character `Sychronobi` Lv. `1703`) shows:
   - Observed Gold/kill = `8,048,837,819,178,503` (`1,542.6x` higher than legacy sheet formula; `285,496.22x` base Stage 795 Gold).
   - Observed EXP/kill = `1,383,598,746` (`141.9x` higher than legacy sheet formula; `425.80x` base Stage 795 EXP).
   - Measured orange wave-bar progression (`121px -> 203px` over `8.85s` across a `400px` track) gives `~43.2s` per clear.

## 2. Architecture & Deep Module Boundaries

```mermaid
flowchart LR
    BS["BlueStacks ADB (127.0.0.1:5555)"] -->|"Read-only screencap"| ADB["adapters.adb_collector"]
    ADB -->|"ClearRecord wrap events"| HIST["core.history_store"]
    DATA["data/stagedata.json & souldata.json"] --> DS["core.dataset"]
    DS --> CALC["core.calculator"]
    HIST --> ADV["core.advisor"]
    CALC --> ADV
    CALC --> WEB["web.server (127.0.0.1:8765)"]
    ADV --> WEB
    HIST --> WEB
    ADB --> WEB
    CALC --> SYNC["adapters.sheets_sync"]
    HIST --> SYNC
    SYNC -->|"gsheets CLI"| GS["Google Sheet v2 (5 Clean Tabs)"]
```

Module boundaries (strict acyclic dependency direction):
- `slayer_companion/src/core/` — Pure domain logic, zero network/UI/ADB dependencies.
  - `models.py`: Typed dataclasses (`PlayerProfile`, `EventBuffs`, `LiveCalibration`, `StageData`, `SoulData`, `StageCandidate`, `ClearRecord`, `StageYield`, `OfflineHuntResult`, `MpwBenchmark`, `AdvisorResult`).
  - `dataset.py`: Loads Stages `1–1500` and Soul Main `1–75`; resolves nearest `4 / 10 / 18 MPW` candidates below `max_stage`.
  - `calculator.py`: Mirrors Google Sheet v2 formulas exactly. Supports **Live-Calibrated Mode** and **Theoretical Mode**, `EventBuffs`, efficiency normalization, and Offline Hunt comparison.
  - `history_store.py`: Thread-safe JSON store (`data/clear_history.json`) recording historical Clear Time runs and aggregating `4 MPW`, `10 MPW`, and `18 MPW` benchmarks (count, avg, median, min, max).
  - `advisor.py`: Event-aware Smart Farming Advisor (e.g., `2x Cube Event`, `2x Gold`, `2x EXP`, `Hot Time`) with MPW advantage % and **break-even clear time** analysis.
- `slayer_companion/src/adapters/` — External I/O boundaries only.
  - `adb_collector.py`: Passive read-only `HD-Adb.exe` / `adb` screenshot collector (`shell screencap -p /sdcard/sl_cap.png` + `pull`), pure-Python PNG row decoder (`struct` + `zlib`, zero PIL dependency), `#FF8E00` wave-bar wrap detector (`prev_pct >= 70.0` and `curr_pct <= 25.0`).
  - `sheets_sync.py`: Creates and synchronizes Google Sheet v2 via `gsheets` CLI (`sheet_config.json` stores spreadsheet ID/URL).
- `slayer_companion/src/web/` — Zero-build Python stdlib `ThreadingHTTPServer` on `127.0.0.1:8765` + dark analytics console (`static/index.html`, `static/styles.css`, `static/app.js`, inline SVG icons only, zero emoji).

## 3. Dataset Scaling Contract (`STAGEDATA` 1–1500 & `SOULDATA` 1–75)

Stages `1–1000` and Soul Main `1–50` are extracted verbatim from the legacy spreadsheet and tagged `source = "verified"`. Rows beyond `1000` are tagged `source = "extrapolated"`:

### `STAGEDATA` (Stages 1001–1500)
- `mpw`: Repeats the verified 20-stage zone pattern from stages `981–1000`:
  `[4, 4, 16, 16, 10, 10, 10, 10, 18, 18, 4, 4, 6, 6, 6, 6, 4, 4, 18, 18]`
- `gold_factor`: `round(0.2 * (stage // 10) - 0.9, 2)`
- `cube_per_kill`: `1310 + 10 * ((stage - 991) // 10)`
- `idle_cubes`: `14 * cube_per_kill`
- `stone_prob`: `round(1.745 + 0.005 * ((stage - 991) // 20), 4)`
- `equip_prob`: `round(0.12 + 0.005 * ((stage - 981) // 200), 4)`
- `wave_gold`: `wave_gold(1000) * 1.00201 ** (stage - 1000)`, where `gold_per_kill = wave_gold / mpw`
- `wave_exp`: `wave_exp(1000) * 1.00105 ** (stage - 1000)`, where `exp_per_kill = wave_exp / mpw`
- `idle_gold`, `idle_exp`, `idle_stones`, `idle_dice`, `idle_soul`, `idle_diamond`: Scaled proportionally from Stage `1000`.

### `SOULDATA` (Stage Main 51–75, Stages 1001–1500)
- Repeats the verified 3-step cycle (`13 = Green`, `14 = Blue`, `15 = Red`) with probability `1.0`:
  - `Green (13)` = `round(prev_Red * 2.5)`
  - `Blue (14)` = `round(Green * 1.1)`
  - `Red (15)` = `round(Green * 1.2)`

## 4. Passive ADB Clear-Time Tracker Spec

- Strictly **read-only**: never emits `input tap`, `input swipe`, `input text`, or `keyevent`.
- Always ensures `connect 127.0.0.1:5555` before capturing.
- Captures to `/sdcard/sl_cap.png` and pulls to a local temp path to avoid Windows binary `exec-out` truncation.
- Scans row `y = int(h * 0.155)` (`y = 248` at `900x1600`) across `x in [int(w * 0.252), int(w * 0.697)]` (`x = 227..627`, `400 px` track) for orange pixels (`r > 200, 90 < g < 185, b < 60`).
- Wrap detection:
  - When `prev_pct >= 70.0` and `curr_pct <= 25.0`, compute elapsed `dt = now - cycle_start_ts`.
  - If `10.0 <= dt <= 300.0`, persist a `ClearRecord` into `HistoryStore` with `source="adb_wrap"`.
  - While inside a cycle, compute instantaneous pace estimate when `delta_pct >= 5.0`.

## 5. Smart Farming Advisor & Event Buff Optimizer

- Objective selection:
  - `auto_event`: Selects `cubes` if `cube_mult >= 2.0`, `gold` if `gold_mult >= 2.0` (and dominant), `exp` if `exp_mult >= 2.0` (and dominant), `equip` if `equip_mult >= 2.0`, `souls` if `soul_mult >= 2.0`, else `overall`.
  - Manual goals: `cubes`, `gold`, `exp`, `souls`, `equip`, `diamonds`, `stones`, `overall`.
- Evaluates best candidate stage in each MPW bracket (`4`, `10`, `18`) below `max_stage` using measured history averages when available, or clear-time estimates derived from historical scaling.
- **Break-even clear time formula** for comparing a target MPW candidate `B` against baseline `A` on metric `M` (where yield per min `Y = K / clear_time_s`):
  - `breakeven_s(B vs A) = clear_time_s(A) * (K_B / K_A)`
  - If `B` is cleared faster than `breakeven_s`, `B` strictly beats `A` on metric `M`.
  - Example during **2x Cube Event**: an `18 MPW` stage kills `~4.4x` more enemies per clear than a `4 MPW` stage (`181` vs `41` including End Chest), so it beats `4 MPW` on Cubes/min even if it takes up to `~4x` longer to clear!

## 6. Google Sheet v2 Contract (5 Clean Tabs)

1. **`Calculator`** — Color-coded inputs (editable blue cells), Player Profile, Event Buff Multipliers, Live Calibration (`Ref Stage 795`, observed Gold/EXP/kill), Best Stage Summary (`INDEX/MATCH`, zero hardcoded values), Smart Advisor summary, 5-Stage Side-by-Side Comparison (`795`, `799`, `785`, `659`, `662`), and Offline Hunt comparison.
2. **`MATHS`** — 100% live formulas across all 5 slots with `IFERROR(..., 0)` guards referencing `STAGEDATA!$A$2:$AA$1501` and `SOULDATA!$B$2:$F$76`.
3. **`ClearHistory`** — Logged runs (`Timestamp`, `Stage`, `MPW`, `Clear Time (s)`, `Source`, `Event Tag`, `Notes`) plus `AVERAGEIF` / `COUNTIF` summary for `4 MPW`, `10 MPW`, and `18 MPW`.
4. **`STAGEDATA`** — 1,500 stages (`1..1000` verified, `1001..1500` extrapolated) with explicit `SOURCE` column (`AA`).
5. **`SOULDATA`** — 75 Soul Main groups (`1..75`, covering stages `1..1500`) with explicit `SOURCE` column (`G`).

## 7. Security, Verification & Test Strategy

- **Zero-Emoji Rule:** Verified across UI HTML/CSS/JS, Python source, documentation, Google Sheet labels, and git commit messages.
- **No external JS/CSS CDNs or secrets:** Local server binds strictly to `127.0.0.1:8765`.
- **Automated Tests:**
  - `slayer_companion/tests/test_calculator_and_advisor.py`: Dataset bounds (`1500` stages / `75` soul rows), Live-Calibrated vs Theoretical parity, `2x Cube` 18 MPW vs 4 MPW recommendation & break-even math, HistoryStore aggregation, Offline Hunt comparison.
  - `slayer_companion/tests/test_adb_and_web.py`: Pure-Python PNG bar decoder on synthetic PNG bytes, wrap detection state machine, HTTP API endpoints (`/api/state`, `/api/advisor`, `/api/events`, `/api/history`).
- **Google Sheet v2 Verification:** Programmatic read-back checking zero formula errors (`#REF!`, `#DIV/0!`, `#N/A`, `#VALUE!`, `#NAME?`, `#ERROR!`), parity with Python engine (`< 0.1%`), and PNG export visual review.
- **AI-DLC Stage 3 Gate:** `python -m src.plugins.mcp_server --cli gates --dept sdlc-architecture-and-craft --query "<summary>"`.
