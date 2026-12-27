---
id: farming-mpw-addendum
title: "Farming Strategies Addendum: 4 vs 10 vs 18 MPW & 2x Cube Events"
description: Ready-to-merge addendum for public/content/resources/farming.md covering MPW density tiers, measured clear-time break-even math, and 2x Cube event optimization.
tags:
  - resources
  - farming
  - cubes
  - mpw
  - events
category: Resources
date: 2026-12-27
---

<!-- Merge the section below into public/content/resources/farming.md -->

# Choosing Between 4 MPW, 10 MPW, and 18 MPW

Every stage spawns **4**, **10**, or **18 Monsters Per Wave (MPW)**. Higher MPW multiplies enemy count per cycle, meaning your **Cube, Stone, Soul, and Equipment drops per hour** jump sharply—*as long as your clear time stays fast*.

## Measured Live Example (Stage 795 vs Stage 790)

| Stage | MPW | Measured Full Clear Time | Primary Strength |
|-------|----:|-------------------------:|------------------|
| **Stage 795** *(near max)* | `4 MPW` | `43.2s` | Highest **Gold & EXP** scaling per kill |
| **Stage 790 (`Cliff Edge X`)** | `18 MPW` | `71.0s` full wrap *(~54s steady-state bar)* | Massively higher **Cubes / hr** & material drops |

Even though `Stage 790` takes roughly **1.6x longer** to wrap than `Stage 795`, it delivers **4.5x more monsters per wave (`18 / 4`)**, making it dramatically stronger for Cube and material farming!

## Simple Break-Even Rule

You should drop down to a nearby **`18 MPW`** stage for Cubes/materials whenever:

```text
(18 MPW Clear Time) < (4 MPW Clear Time) x (18 / 4)
                    = (4 MPW Clear Time) x 4.5
```

Or against a **`10 MPW`** stage:

```text
(18 MPW Clear Time) < (10 MPW Clear Time) x (18 / 10)
                    = (10 MPW Clear Time) x 1.8
```

As long as you are **not dying** and can one-shot most mobs with AoE skills (`Fulgurous`, `Red Lightning`, `Supersonic`, `Blizzard`, `Agile`), **`18 MPW` beats `4 MPW` for Cubes almost every time**.

## Optimizing `2x Cube` Events

1. **Park on your highest comfortable `18 MPW` stage:** Stack the `2x Cube` event with your Cube Scroll blessing (`3x`), **Zeke's Wisdom**, and `Je-Pe-Mus` + `Golden Bat` (`+30% MSPD`).
2. **Switch to `4 MPW` only when chasing Gold/EXP pushes:** When `2x Cube` ends and Hot Time focuses on Gold/EXP, return to your highest fast-clearing `4 MPW` stage with `Todd` / `Luga`.
3. **Avoid single-target boss skills on your farm bar:** Remove `Demon Hunt`, `Wrath of Gods`, and `Rave` from Preset 1; prioritize `Agile` (movement speed), wide AoE skills, and `Meditation`.
4. **Watch out for Power Save / Offline drops:** If you plan to farm actively during a `2x Cube` window, keep your screen awake (or verify your in-game sleep settings), since active `18 MPW` clears dramatically outpace offline idle Cube income.
