"use strict";

let appState = null;
let historyFilter = "all";

function fmt(num) {
  if (num === null || num === undefined || Number.isNaN(Number(num))) return "--";
  const n = Number(num);
  const abs = Math.abs(n);
  const units = [
    [1e24, "Sp"], [1e21, "Sx"], [1e18, "Qi"], [1e15, "Qa"],
    [1e12, "T"], [1e9, "B"], [1e6, "M"], [1e3, "K"],
  ];
  for (const [th, suf] of units) {
    if (abs >= th) return (n / th).toFixed(2) + suf;
  }
  return abs >= 100 ? Math.round(n).toLocaleString() : n.toFixed(2);
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => { el.hidden = true; }, 3200);
}

async function api(path, method = "GET", body = null) {
  const opts = { method, headers: {} };
  if (body !== null) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
  return data;
}

function mpwBadge(mpw) {
  const cls = mpw === 4 ? "mpw-4" : mpw === 10 ? "mpw-10" : "mpw-18";
  return `<span class="mpw-pill ${cls}">${mpw} MPW</span>`;
}

function renderAdb(adb) {
  const dot = document.getElementById("adbDot");
  const statusText = document.getElementById("adbStatusText");
  const metrics = document.getElementById("adbMetrics");
  const bar = document.getElementById("adbProgressBar");
  const startBtn = document.getElementById("startAdbBtn");
  const stopBtn = document.getElementById("stopAdbBtn");

  dot.className = "status-dot" + (adb.connected && !adb.in_power_save ? " online" : "");
  const stateLabel = adb.in_power_save
    ? "Game in Power-Saving Mode (swipe down in BlueStacks to wake)"
    : adb.running
    ? (adb.connected ? "Auto-Tracking Live" : "Running (Reconnecting...)")
    : (adb.connected ? "ADB Connected (Idle)" : (adb.last_error || "ADB Standby"));
  statusText.textContent = stateLabel;

  const pct = adb.progress_pct !== null && adb.progress_pct !== undefined ? adb.progress_pct : 0;
  const pace = adb.pace_estimate_s ? `${adb.pace_estimate_s}s` : "--";
  metrics.textContent = `Progress: ${adb.progress_pct !== null ? pct.toFixed(1) : "--"}% | Pace: ${pace} | Completed Runs: ${adb.completed_runs || 0}`;
  bar.style.width = `${Math.max(0, Math.min(100, pct))}%`;

  startBtn.hidden = Boolean(adb.running);
  stopBtn.hidden = !adb.running;
}

function renderAdvisor(adv) {
  document.getElementById("advisorModeBadge").textContent = adv.event_mode_label;
  document.getElementById("advisorHeadline").textContent = adv.headline;
  document.getElementById("advisorSummary").textContent = adv.summary_th;
  document.getElementById("advisorBreakeven").textContent = adv.breakeven_note_th;
  document.getElementById("advisorOffline").textContent = adv.offline_verdict_th;

  const list = document.getElementById("advisorChecklist");
  list.innerHTML = (adv.action_checklist_th || [])
    .map((item) => `<li>${item}</li>`)
    .join("");
}

function renderControls(state) {
  const { profile, events, calibration, multipliers, goal, sheet } = state;
  document.getElementById("evCube").value = events.cube_mult;
  document.getElementById("evGold").value = events.gold_mult;
  document.getElementById("evExp").value = events.exp_mult;
  document.getElementById("evEquip").value = events.equip_mult;
  document.getElementById("evSoul").value = events.soul_mult;
  document.getElementById("goalSelect").value = goal;

  document.getElementById("profMaxStage").value = profile.max_stage;
  document.getElementById("profIdleMin").value = profile.idle_time_min;
  document.getElementById("calEnabled").checked = calibration.enabled;
  document.getElementById("calRefStage").value = calibration.ref_stage;
  document.getElementById("calGold").value = calibration.observed_gold_per_kill;
  document.getElementById("calExp").value = calibration.observed_exp_per_kill;

  const modeBadge = document.getElementById("modeBadge");
  modeBadge.textContent = multipliers.mode === "live_calibrated" ? "LIVE CALIBRATED" : "THEORETICAL";

  document.getElementById("multInfo").textContent =
    `Gold Mult: ${fmt(multipliers.gold_eff_mult)}x (${fmt(multipliers.gold_ratio_vs_theo)}x vs legacy) | ` +
    `EXP Mult: ${fmt(multipliers.exp_eff_mult)}x (${fmt(multipliers.exp_ratio_vs_theo)}x vs legacy)`;

  const sheetLink = document.getElementById("sheetLink");
  if (sheet && sheet.spreadsheet_url) {
    sheetLink.href = sheet.spreadsheet_url;
    sheetLink.hidden = false;
  } else {
    sheetLink.hidden = true;
  }
}

function renderComparison(yields) {
  const head = document.getElementById("compareHead");
  const body = document.getElementById("compareBody");

  head.innerHTML = `<tr>
    <th>Metric</th>
    ${yields.map((y, idx) => `<th>Slot ${idx + 1} ${mpwBadge(y.mpw)}</th>`).join("")}
  </tr>`;

  const rowInput = (label, key, step = "1") => `<tr>
    <td><strong>${label}</strong></td>
    ${yields.map((y, i) => `<td><input class="cand-input" data-idx="${i}" data-key="${key}" type="number" step="${step}" value="${y[key]}" /></td>`).join("")}
  </tr>`;

  const rowMetric = (label, key, formatFn = fmt, highlightMax = true) => {
    const vals = yields.map((y) => Number(y[key]));
    const maxVal = Math.max(...vals);
    return `<tr>
      <td>${label}</td>
      ${yields.map((y) => {
        const isWin = highlightMax && maxVal > 0 && Number(y[key]) === maxVal;
        return `<td class="${isWin ? "winner-cell" : ""}">${formatFn(y[key])}</td>`;
      }).join("")}
    </tr>`;
  };

  body.innerHTML = [
    rowInput("Stage Number", "stage", "1"),
    rowInput("Clear Time (s)", "clear_time_s", "0.1"),
    rowInput("Farm Time (min)", "farm_time_min", "5"),
    `<tr><td>Soul Type</td>${yields.map((y) => `<td>${y.soul_name}</td>`).join("")}</tr>`,
    rowMetric("Gold (Total)", "gold_total"),
    rowMetric("EXP (Total)", "exp_total"),
    rowMetric("Cubes (Total)", "cubes_total"),
    rowMetric("Stones (Total)", "stones_total"),
    rowMetric("Diamonds (Total)", "diamonds_total"),
    rowMetric("Souls (Total)", "souls_total"),
    rowMetric("Equipment (Total)", "equip_total"),
    rowMetric("Score: Gold + EXP", "score_gold_exp", (v) => Number(v).toFixed(3)),
    rowMetric("Score: Misc", "score_misc", (v) => Number(v).toFixed(3)),
    rowMetric("Score: Overall", "score_overall", (v) => Number(v).toFixed(3)),
    `<tr><td>Data Source</td>${yields.map((y) => `<td class="muted">${y.source}</td>`).join("")}</tr>`,
  ].join("");
}

function renderBenchmarks(benches, offline) {
  document.getElementById("mpwBenchBody").innerHTML = benches.map((b) => `<tr>
    <td>${mpwBadge(b.mpw)}</td>
    <td>${b.run_count}</td>
    <td>${b.avg_clear_s !== null ? b.avg_clear_s.toFixed(1) : "--"}</td>
    <td>${b.min_clear_s !== null ? `${b.min_clear_s.toFixed(1)} / ${b.max_clear_s.toFixed(1)}` : "--"}</td>
    <td>${b.best_stage_for_metric ? `Stage ${b.best_stage_for_metric}` : "--"}</td>
    <td>${b.breakeven_vs_winner_s !== null ? `${b.breakeven_vs_winner_s.toFixed(1)}s` : "--"}</td>
  </tr>`).join("");

  const kpis = [
    ["Gold", fmt(offline.gold_gain)],
    ["EXP", fmt(offline.exp_gain)],
    ["Cubes", fmt(offline.cube_gain)],
    ["Stones", fmt(offline.stone_gain)],
    ["Souls", fmt(offline.soul_gain)],
    ["Diamonds", fmt(offline.diamond_gain)],
  ];
  document.getElementById("offlineGrid").innerHTML = kpis
    .map(([l, v]) => `<div class="kpi-box"><div class="kpi-label">${l}</div><div class="kpi-value">${v}</div></div>`)
    .join("");
}

function renderHistory(records) {
  const filtered = historyFilter === "all"
    ? records
    : records.filter((r) => String(r.mpw) === historyFilter);
  const body = document.getElementById("historyBody");
  if (!filtered.length) {
    body.innerHTML = `<tr><td colspan="6" class="muted">No runs recorded for this filter yet.</td></tr>`;
    return;
  }
  body.innerHTML = filtered.map((r) => `<tr>
    <td class="muted">${(r.timestamp || "").replace("T", " ").slice(0, 19)}</td>
    <td><strong>${r.stage}</strong></td>
    <td>${mpwBadge(r.mpw)}</td>
    <td>${Number(r.clear_time_s).toFixed(2)}s</td>
    <td>${r.event_tag}</td>
    <td class="muted">${r.source}</td>
  </tr>`).join("");
}

function renderAll(state) {
  appState = state;
  renderAdb(state.adb);
  renderAdvisor(state.advisor);
  renderControls(state);
  renderComparison(state.stage_yields);
  renderBenchmarks(state.advisor.mpw_benchmarks || state.mpw_benchmarks, state.offline_hunt);
  renderHistory(state.history);
}

async function refreshState() {
  try {
    const state = await api("/api/state");
    renderAll(state);
  } catch (err) {
    showToast(`Failed to load state: ${err.message}`);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  refreshState();

  // Poll ADB status softly every 3 seconds
  setInterval(async () => {
    try {
      const adb = await api("/api/adb/status");
      renderAdb(adb);
    } catch (_) {
      // ignore transient poll failures
    }
  }, 3000);

  // Event preset buttons
  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const p = btn.dataset.preset;
      const payload = { cube_mult: 1, gold_mult: 1, exp_mult: 1, equip_mult: 1, soul_mult: 1, hot_time: true, goal: "auto_event", label: "Normal" };
      if (p === "cube2x") { payload.cube_mult = 2; payload.label = "2x Cube Event"; }
      if (p === "gold2x") { payload.gold_mult = 2; payload.label = "2x Gold Event"; }
      if (p === "exp2x") { payload.exp_mult = 2; payload.label = "2x EXP Event"; }
      if (p === "equip2x") { payload.equip_mult = 2; payload.label = "2x Equip Event"; }
      const state = await api("/api/events", "POST", payload);
      renderAll(state);
      showToast(`Event preset applied: ${payload.label}`);
    });
  });

  // Apply settings
  document.getElementById("applySettingsBtn").addEventListener("click", async () => {
    try {
      await api("/api/profile", "POST", {
        max_stage: Number(document.getElementById("profMaxStage").value),
        idle_time_min: Number(document.getElementById("profIdleMin").value),
      });
      await api("/api/calibration", "POST", {
        enabled: document.getElementById("calEnabled").checked,
        ref_stage: Number(document.getElementById("calRefStage").value),
        observed_gold_per_kill: Number(document.getElementById("calGold").value),
        observed_exp_per_kill: Number(document.getElementById("calExp").value),
      });
      const state = await api("/api/events", "POST", {
        cube_mult: Number(document.getElementById("evCube").value),
        gold_mult: Number(document.getElementById("evGold").value),
        exp_mult: Number(document.getElementById("evExp").value),
        equip_mult: Number(document.getElementById("evEquip").value),
        soul_mult: Number(document.getElementById("evSoul").value),
        goal: document.getElementById("goalSelect").value,
      });
      renderAll(state);
      showToast("Settings recalculated.");
    } catch (err) {
      showToast(`Error: ${err.message}`);
    }
  });

  // Update 5 candidate slots
  document.getElementById("applyCandidatesBtn").addEventListener("click", async () => {
    const inputs = document.querySelectorAll(".cand-input");
    const cands = [0, 1, 2, 3, 4].map(() => ({ stage: 795, clear_time_s: 43.2, farm_time_min: 60 }));
    inputs.forEach((inp) => {
      const idx = Number(inp.dataset.idx);
      const key = inp.dataset.key;
      if (cands[idx]) cands[idx][key] = Number(inp.value);
    });
    const state = await api("/api/candidates", "POST", { candidates: cands });
    renderAll(state);
    showToast("Comparison updated.");
  });

  // Log manual history run
  document.getElementById("historyForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const res = await api("/api/history", "POST", {
        stage: Number(document.getElementById("histStage").value),
        clear_time_s: Number(document.getElementById("histTime").value),
        notes: document.getElementById("histNotes").value,
        source: "manual",
      });
      document.getElementById("histNotes").value = "";
      renderAll(res.state);
      showToast(`Logged Stage ${res.record.stage} (${res.record.clear_time_s}s)`);
    } catch (err) {
      showToast(`Error: ${err.message}`);
    }
  });

  // MPW history filters
  document.querySelectorAll("[data-mpw]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-mpw]").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      historyFilter = btn.dataset.mpw;
      if (appState) renderHistory(appState.history);
    });
  });

  // ADB controls
  document.getElementById("startAdbBtn").addEventListener("click", async () => {
    renderAdb(await api("/api/adb/start", "POST"));
    showToast("Passive ADB tracker started.");
  });
  document.getElementById("stopAdbBtn").addEventListener("click", async () => {
    renderAdb(await api("/api/adb/stop", "POST"));
    showToast("ADB tracker stopped.");
  });
  document.getElementById("snapBtn").addEventListener("click", async () => {
    const res = await api("/api/adb/snapshot", "POST");
    renderAdb(res.status);
    showToast(res.reading ? `Captured: ${res.reading.progress_pct}%` : "No frame captured");
  });

  // Sync Google Sheet v2
  document.getElementById("syncBtn").addEventListener("click", async () => {
    const btn = document.getElementById("syncBtn");
    btn.disabled = true;
    try {
      const res = await api("/api/sync-sheets", "POST");
      showToast(`Synced Google Sheet v2 (${res.synced_history_rows} history rows).`);
      await refreshState();
    } catch (err) {
      showToast(`Sync failed: ${err.message}`);
    } finally {
      btn.disabled = false;
    }
  });
});
