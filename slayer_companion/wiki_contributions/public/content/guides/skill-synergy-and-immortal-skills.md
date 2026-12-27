---
id: skill-synergy-and-immortal-skills
title: Skill Sub-Systems & Immortal Skills Guide
description: Visual walkthrough of the four Skill header orbs (Familiars, Skill Refinement Grounds, Skill Mastery, Immortal Skills) plus exact Rave vs Mantra statistics and cross-system synergy rules.
tags:
  - guides
  - skills
  - immortal-skills
  - rave
  - mantra
  - synergy
category: Guides
date: 2026-12-27
---

# Skill Sub-Systems & Immortal Skills Guide

Slayer Legend hides four major power systems inside the **Skill** tab header. Understanding how those four orbs connect with **Spirits** and **Beasts** is the fastest way to jump from random skill loadouts to optimized rotations.

![Cross-system synergy flowchart connecting Skill Stones, Prime Familiars, Spirits, Skill Mastery, Immortal Skills, and Beasts](/images/content/guides/synergy-loop-diagram.jpg)

## The 4 Orbs in the Skill Header (Left to Right)

Open **Skill** from the bottom bar and look directly above your skill grid:

![English Skill tab header showing Skill Proficiency Lv.37 and the four colored orbs](/images/content/guides/skills-header-subsystems.jpg)

| Orb (Left -> Right) | System Name | What It Does |
|---------------------|-------------|--------------|
| **Purple Demon** | **Familiar** | Combine `Attribute + Battle + Weapon` into a Prime Familiar skill ([Familiar Guide](/guides/familiars-guide)) |
| **Silver Hexagon** | **Skill Refinement Grounds** | Timed `5-minute` training arena with Sepir to unlock/refine **Skill Stones** |
| **Cyan Star** | **Skill Mastery** | Branching passive point tree that permanently strengthens combat stats and skill power |
| **Gold Orb** | **Immortal Skills** | Houses endgame Immortal skills: **Rave** (equippable burst echo) and **Mantra** (0-slot global passive) |

### Quick Visual Reference: Refinement Grounds & Skill Mastery

![Skill Refinement Grounds showing Sepir and the 5-minute refinement slots](/images/content/guides/skill-refinement-grounds.jpg)

![Skill Mastery branching passive tree](/images/content/guides/skill-mastery-tree.jpg)

## Skill Stones: Triangle, Square, and Diamond

Skill Stones attach to your setup by **element** (`Fire`, `Water`, `Wind`, `Earth`) and **shape**:

| Shape | Stone Type | Tier A | Tier B | Best Paired With |
|-------|------------|--------|--------|------------------|
| **Triangle** | **Cooldown Stone** | `-4% CD` | `-7% CD` | `Meditation` (Water), `Demon Hunt` (Earth), `Blizzard` (Water) |
| **Square** | **Time Stone** | `+4% Duration` | `+7% Duration` | Timed buffs like `Wrath of Gods` (Earth), `Strong Current` (Water) |
| **Diamond** | **Heat Stone** | `-4% Required Hits` | `-7% Required Hits` | Hit-ramping passives like `Earth's Will` (Earth), `Speed Sword` (Wind) |

> **Golden Rule:** A Skill Stone only helps if you actually equip skills matching **both its element and mechanic**. For example, a `Water Cooldown B (-7%)` stone directly accelerates `Meditation`, multiplying the cast rate of your entire bar.

## Immortal Skills Deep Dive: `Rave` vs `Mantra`

![In-game Rave modal showing 70% echo of damage done to one enemy for 5 seconds, 60s CD, 50 MP](/images/content/guides/immortal-rave-stats.jpg)

![In-game Mantra modal showing Total ATK and HP +30% applied without occupying a skill slot](/images/content/guides/immortal-mantra-stats.jpg)

<img src="/images/content/skills/icons/Rave.png" alt="Rave icon" width="40" /> **Rave** (Active, `60s CD`, `50 MP`, range `6`, max Lv.`5`) echoes `70%` (+`10%`/Lv) of all damage dealt to one enemy during a `5-second` window.

<img src="/images/content/skills/icons/16_BlazeDance.png" alt="Mantra icon" width="40" /> **Mantra** (Passive, `0 MP`, **0 slots used**, max Lv.`5`) permanently multiplies **Total ATK and HP** by `+30%` (+`10%`/Lv).

### Exact Lv.1-5 Scaling Table

Values below come from a modeled 60-second **Dimensional Rift** boss simulation (`Sala Lv.100`, `Loar Lv.99`, `Noah Lv.98`, `Ti-Ku-Na`, `Water CD B` / `Earth Time A` / `Earth Heat A` stones, `Meditation` + `Wrath of Gods`):

| Skill & Level | Effect | Effective DMG/min Index | Change vs Baseline | Verdict |
|---------------|--------|------------------------:|-------------------:|---------|
| **Mantra Lv.1** | `+30%` Total ATK & HP (**0 slots**) | `142,154.8` | **+30.00%** (vs no Mantra) | **S+ Mandatory** |
| **Mantra Lv.2** | `+40%` Total ATK & HP | `153,089.7` | **+40.00%** | Huge global spike |
| **Mantra Lv.3** | `+50%` Total ATK & HP | `164,024.7` | **+50.00%** | Huge global spike |
| **Mantra Lv.4** | `+60%` Total ATK & HP | `174,959.7` | **+60.00%** | Huge global spike |
| **Mantra Lv.5** | `+70%` Total ATK & HP | `185,894.7` | **+70.00%** | Endgame ceiling |
| **Rave Lv.1** *(replacing `Strong Current`)* | `70%` 5s echo | `142,154.8` | **-8.95%** | **Do NOT drop `Strong Current`** |
| **Rave Lv.2** *(replacing `Strong Current`)* | `80%` 5s echo | `145,900.8` | `-6.55%` | Still worse |
| **Rave Lv.3** *(replacing `Strong Current`)* | `90%` 5s echo | `149,646.8` | `-4.15%` | Still worse |
| **Rave Lv.4** *(replacing `Strong Current`)* | `100%` 5s echo | `153,392.8` | `-1.75%` | Almost even |
| **Rave Lv.5** *(replacing `Strong Current`)* | `110%` 5s echo | `157,138.8` | **+0.64%** | Breaks even with `Strong Current` |

### Why `Rave Lv.1` Is Amazing in Boss Slots—But Not Everywhere

| Scenario | Change vs Current Setup | Should You Equip Rave? |
|----------|------------------------:|------------------------|
| **Boss Preset (filling empty slot alongside `Wrath of Gods`)** | **+86.87%** (up to **+172.50%** with `Sala/Loar/Noah`) | **YES — top pick** |
| **Dimensional Rift (replacing `Strong Current` at Lv.1)** | **-8.95%** | **NO** — `Strong Current` boosts attack speed and ramps `Earth's Will` / `Speed Sword` |
| **Dimensional Rift (replacing `Dancing Waves` at Lv.1)** | **+106.27%** (`dodge = False`) | **ONLY if you survive without dodge** |
| **Stage Farming (`18 MPW`)** | Hurts wave-clear tempo (`60s CD` single target) | **NO** — use `Agile` / AoE lightning skills instead |

## Step-by-Step Burst Checklist (Boss & Rift)

1. Equip <img src="/images/content/skills/icons/06_Supernatural.png" alt="Wrath of Gods icon" width="24" /> **Wrath of Gods** + **Rave** together when you have a free slot so Rave echoes your peak 5-second burst.
2. Never swap out **Strong Current** for **Rave Lv.1** in a 60-second Rift fight—wait until you either do not need `Dancing Waves` or have higher Rave levels.
3. Pair **Sala + Loar + Noah** with **Ti-Ku-Na** (or **Hi-Ku-Na** for Fire builds) and matching Skill Stones.
4. Keep **Mantra** unlocked and leveled whenever possible—because it requires **zero skill slots**, it boosts *every* mode including stage farming.

## Related Tools & Guides

- [Skill Database](/database/skills)
- [Skill Builder Tool](/skill-builder)
- [Spirit Information](/spirits/information)
- [Familiar Guide](/guides/familiars-guide)
- [Beasts System Guide](/guides/beasts-guide)
