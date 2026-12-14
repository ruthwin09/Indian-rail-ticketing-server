import { api } from "./api.js";
import { mountMemoryWalkthrough } from "./motion.js";
import {
  renderPipelineDiagram,
  renderSweepChart,
  renderTagComparatorCircuit,
  renderThreeCsChart,
} from "./charts.js";
import { initRailPortal, loadBookingsList } from "./rail_portal.js";

const PRESETS = {
  normal: {
    workload_mode: "normal",
    num_requests: 2000,
    locality: 0.85,
    num_cores: 2,
    l1_size_bytes: 2048,
    l1_block_size_bytes: 64,
    l1_associativity: 4,
    l1_replacement: "LRU",
    l1_write_policy: "write-back",
    l2_enabled: true,
    physical_memory_bytes: 262144,
    tlb_entries: 16,
    page_replacement_policy: "LRU",
  },
  peak_tatkal: {
    workload_mode: "peak_tatkal",
    num_requests: 2000,
    locality: 0.80,
    num_cores: 4,
    l1_size_bytes: 2048,
    l1_block_size_bytes: 64,
    l1_associativity: 4,
    l1_replacement: "LRU",
    l1_write_policy: "write-back",
    l2_enabled: true,
    physical_memory_bytes: 262144,
    tlb_entries: 16,
    page_replacement_policy: "LRU",
  },
  thrashing: {
    workload_mode: "peak_tatkal",
    num_requests: 2000,
    locality: 0.45,
    num_cores: 8,
    l1_size_bytes: 1024,
    l1_block_size_bytes: 64,
    l1_associativity: 1,
    l1_replacement: "FIFO",
    l1_write_policy: "write-through",
    l2_enabled: false,
    physical_memory_bytes: 65536,
    tlb_entries: 8,
    page_replacement_policy: "FIFO",
  },
  optimal: {
    workload_mode: "peak_tatkal",
    num_requests: 2000,
    locality: 0.85,
    num_cores: 4,
    l1_size_bytes: 8192,
    l1_block_size_bytes: 64,
    l1_associativity: 8,
    l1_replacement: "LRU",
    l1_write_policy: "write-back",
    l2_enabled: true,
    physical_memory_bytes: 524288,
    tlb_entries: 32,
    page_replacement_policy: "LRU",
  },
};

let loadedArtifacts = [];

function showError(msg) {
  const banner = document.getElementById("error-banner");
  document.getElementById("error-text").textContent = msg;
  banner.classList.add("visible");
  banner.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function clearError() {
  document.getElementById("error-banner").classList.remove("visible");
}

function readConfigFromUI() {
  const tlb = Number(document.getElementById("cfg-tlb-entries").value);
  return {
    workload_mode: document.getElementById("cfg-workload-mode").value,
    num_requests: Number(document.getElementById("cfg-num-requests").value),
    locality: Number(document.getElementById("cfg-locality").value),
    num_cores: Number(document.getElementById("cfg-num-cores").value),
    l1_size_bytes: Number(document.getElementById("cfg-l1-size").value),
    l1_block_size_bytes: Number(document.getElementById("cfg-l1-block").value),
    l1_associativity: Number(document.getElementById("cfg-l1-assoc").value),
    l1_replacement: document.getElementById("cfg-l1-policy").value,
    l1_write_policy: document.getElementById("cfg-l1-write").value,
    l2_enabled: document.getElementById("cfg-l2-enabled").value === "true",
    l2_size_bytes: 16384,
    l2_associativity: 8,
    physical_memory_bytes: Number(document.getElementById("cfg-ram-bytes").value),
    page_size_bytes: 4096,
    tlb_entries: tlb,
    tlb_associativity: tlb,
    page_replacement_policy: document.getElementById("cfg-page-policy").value,
    tlb_policy: document.getElementById("cfg-page-policy").value,
    base_fare: Number(document.getElementById("fp-base-fare").value),
    train_class: document.getElementById("fp-class").value,
    passengers: Number(document.getElementById("fp-passengers").value),
    is_tatkal: document.getElementById("fp-tatkal").value === "true",
    rounding_mode: "round_nearest_even",
  };
}

function applyPresetToUI(key) {
  const p = PRESETS[key];
  if (!p) return;
  document.getElementById("cfg-workload-mode").value = p.workload_mode;
  document.getElementById("cfg-num-requests").value = p.num_requests;
  document.getElementById("cfg-locality").value = p.locality;
  document.getElementById("cfg-num-cores").value = p.num_cores;
  document.getElementById("cfg-l1-size").value = p.l1_size_bytes;
  document.getElementById("cfg-l1-block").value = p.l1_block_size_bytes;
  document.getElementById("cfg-l1-assoc").value = p.l1_associativity;
  document.getElementById("cfg-l1-policy").value = p.l1_replacement;
  document.getElementById("cfg-l1-write").value = p.l1_write_policy;
  document.getElementById("cfg-l2-enabled").value = String(p.l2_enabled);
  document.getElementById("cfg-ram-bytes").value = p.physical_memory_bytes;
  document.getElementById("cfg-tlb-entries").value = p.tlb_entries;
  document.getElementById("cfg-page-policy").value = p.page_replacement_policy;
}

function renderKPIs(sim) {
  const k = sim.kpis;
  const cards = [
    { label: "L1 Cache Hit Rate", val: `${(k.l1_hit_ratio * 100).toFixed(1)}%`, sub: `L2 Hit: ${k.l2_hit_ratio !== null ? `${(k.l2_hit_ratio * 100).toFixed(1)}%` : "Off"}` },
    { label: "Memory Speed (AMAT)", val: `${k.theoretical_amat_cycles.toFixed(1)} cyc`, sub: `CPI: ${k.cpi.toFixed(1)}` },
    { label: "TLB Hit & Page Faults", val: `${(k.tlb_hit_rate * 100).toFixed(1)}%`, sub: `${k.page_faults} Page Faults (${(k.page_fault_rate * 100).toFixed(1)}%)` },
    { label: "DMA & Parallel Boost", val: `${k.parallel_speedup}x`, sub: `DMA Saved: ${k.cpu_cycles_saved_by_dma.toLocaleString()} cyc` },
  ];

  document.getElementById("kpi-grid").innerHTML = cards
    .map(
      (c) => `
      <div class="glass-subcard kpi-card">
        <div class="kpi-label">${c.label}</div>
        <div class="kpi-value">${c.val}</div>
        <div class="kpi-detail">${c.sub}</div>
      </div>`
    )
    .join("");

  document.getElementById("workload-pill").textContent =
    sim.workload.mode === "peak_tatkal" ? "Peak Tatkal Load" : "Normal Traffic";
}

function renderIOSummary(ioRes) {
  const maxCyc = Math.max(...ioRes.modes.map((m) => m.total_transfer_cycles), 1);
  document.getElementById("io-comparison-output").innerHTML = `
    <div class="glass-subcard" style="padding:12px 14px; margin-bottom:12px;">
      <strong>DMA saves ${ioRes.summary.max_cpu_cycles_saved_by_dma.toLocaleString()} CPU cycles</strong>
      <span class="section-sub"> (${ioRes.summary.speedup_vs_pio}x faster CPU efficiency than Programmed I/O for a 4 KB ticket/seat-map write)</span>
    </div>
    <div class="io-modes">
      ${ioRes.modes
        .map((m) => {
          const widthPct = ((m.total_transfer_cycles / maxCyc) * 100).toFixed(1);
          const segs = m.timeline
            .map((t) => {
              const p = ((t.cycles / m.total_transfer_cycles) * 100).toFixed(1);
              return `<div class="tl-seg actor-${t.actor}" style="width:${p}%" title="${t.phase}: ${t.cycles} cyc"><span>${t.phase}</span></div>`;
            })
            .join("");
          const legend = m.timeline
            .map((t) => `<span class="tl-key"><i class="actor-${t.actor}"></i>${t.phase} <b class="mono">${t.cycles.toLocaleString()}</b></span>`)
            .join("");
          return `
            <div class="io-mode">
              <div class="io-mode-head">
                <strong>${m.label}</strong>
                <span class="mono">CPU busy: ${m.cpu_busy_cycles.toLocaleString()} cyc</span>
              </div>
              <div class="timeline-bar" style="width:${widthPct}%;">${segs}</div>
              <div class="tl-legend">${legend}</div>
            </div>`;
        })
        .join("")}
    </div>`;
  // Show a phase name inside its segment only when the whole name fits; the legend always has it.
  requestAnimationFrame(() => {
    document.querySelectorAll("#io-comparison-output .tl-seg").forEach((seg) => {
      const label = seg.firstElementChild;
      seg.classList.toggle("fits", label.scrollWidth + 12 <= seg.clientWidth);
    });
  });
}

function renderSimpleFare(res) {
  const p = res.primary;
  const cmp = p.components;
  const ex = p.exact_decimal;

  document.getElementById("fp-fare-output").innerHTML = `
    <div class="table-wrap">
      <table class="glass-table">
        <thead><tr><th>Component</th><th>IEEE 754 FP32</th><th>32-Bit Hex</th><th>Exact (₹)</th></tr></thead>
        <tbody>
          <tr><td>Tatkal + GST</td><td class="mono">₹${cmp.tatkal_surcharge_fp32.value_str} + ₹${cmp.gst_fp32.value_str}</td><td class="mono">${cmp.gst_fp32.hex_str}</td><td class="mono">₹${(ex.tatkal_surcharge + ex.gst).toFixed(2)}</td></tr>
          <tr><td><strong>Total Payable</strong></td><td class="mono"><strong>₹${cmp.total_fare_fp32.value_str}</strong></td><td class="mono">${cmp.total_fare_fp32.hex_str}</td><td class="mono">₹${ex.total_fare.toFixed(3)}</td></tr>
          <tr><td>100K-Tx Rounding Drift</td><td colspan="3" class="mono">₹${p.rounding_error.scale_100k_bookings_drift_inr.toFixed(2)} (Single-tx err: ₹${p.rounding_error.total_abs_error_inr.toExponential(2)})</td></tr>
        </tbody>
      </table>
    </div>`;
}

function renderLiveTelemetry(t) {
  if (!t) return;
  const pill = document.getElementById("live-telemetry-pill");
  if (pill) {
    pill.innerHTML = `<span class="status-dot"></span> L1: ${(t.l1_hit_ratio * 100).toFixed(1)}% · TLB: ${(t.tlb_hit_rate * 100).toFixed(1)}% · DMA: ${t.dma_cycles_saved_total.toLocaleString()} cyc`;
  }

  const panel = document.getElementById("live-telemetry-panel");
  if (!panel) return;
  const events = t.recent_events || [];
  panel.innerHTML = events.length
    ? `
    <div style="display:flex; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
      <span class="badge-pill mono">Actions: ${t.total_portal_events}</span>
      <span class="badge-pill mono">L1 Hit: ${(t.l1_hit_ratio * 100).toFixed(1)}%</span>
      <span class="badge-pill mono">TLB Hit: ${(t.tlb_hit_rate * 100).toFixed(1)}%</span>
      <span class="badge-pill mono">DMA Saved: ${t.dma_cycles_saved_total.toLocaleString()} cyc</span>
    </div>
    <div class="table-wrap">
      <table class="glass-table">
        <thead><tr><th>Time</th><th>Action</th><th>L1 Hits</th><th>DMA Saved</th><th>Detail</th></tr></thead>
        <tbody>
          ${events
            .slice(0, 6)
            .map(
              (e) => `
            <tr>
              <td class="mono">${e.timestamp}</td>
              <td><strong>${e.action}</strong></td>
              <td class="mono">${e.l1_hits}/${e.accesses}</td>
              <td class="mono">${e.dma_saved_cycles}</td>
              <td>${e.detail}</td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>`
    : `<p class="section-sub">Search a train or book a seat in "Book Tickets" to see real hardware cache &amp; DMA operations here.</p>`;
}

async function runFullSimulation() {
  clearError();
  const btn = document.getElementById("btn-run-sim");
  btn.disabled = true;
  btn.textContent = "Running...";
  try {
    const cfg = readConfigFromUI();
    const sim = await api.runSimulation(cfg);
    renderKPIs(sim);
    renderPipelineDiagram(document.getElementById("pipeline-diagram"), sim);
    mountMemoryWalkthrough(document.getElementById("memory-walkthrough"), sim);
    renderThreeCsChart(document.getElementById("three-cs-chart"), sim.cache);
    renderIOSummary(sim.io_dma);
    renderSimpleFare(sim.ieee754_fee);

    const sweep = await api.runSweep(cfg, document.getElementById("sweep-axis").value);
    renderSweepChart(document.getElementById("sweep-chart"), sweep);
  } catch (err) {
    showError(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Simulation";
  }
}

async function runSweepOnly() {
  clearError();
  try {
    const sweep = await api.runSweep(readConfigFromUI(), document.getElementById("sweep-axis").value);
    renderSweepChart(document.getElementById("sweep-chart"), sweep);
  } catch (err) {
    showError(err.message);
  }
}

async function runFareOnly() {
  clearError();
  try {
    const res = await api.calcRailFare({
      base_fare: Number(document.getElementById("fp-base-fare").value),
      train_class: document.getElementById("fp-class").value,
      passengers: Number(document.getElementById("fp-passengers").value),
      is_tatkal: document.getElementById("fp-tatkal").value === "true",
      cancellation_hours_before: null,
      rounding_mode: "round_nearest_even",
    });
    renderSimpleFare(res);
  } catch (err) {
    showError(err.message);
  }
}

async function runTagComparator() {
  clearError();
  try {
    const addr = parseInt(document.getElementById("hw-addr").value, 16);
    const w0 = parseInt(document.getElementById("hw-way0-tag").value, 16);
    const w1 = parseInt(document.getElementById("hw-way1-tag").value, 16);
    const w1v = document.getElementById("hw-way1-valid").value === "1";

    const res = await api.evalTagComparator({
      address: Number.isNaN(addr) ? -1 : addr,
      cache_size_bytes: 2048,
      block_size_bytes: 64,
      associativity: 4,
      way_tags: [
        { way: 0, valid: true, tag: Number.isNaN(w0) ? 0 : w0 },
        { way: 1, valid: w1v, tag: Number.isNaN(w1) ? 0 : w1 },
        { way: 2, valid: false, tag: 0x0 },
        { way: 3, valid: true, tag: 0xff },
      ],
    });
    renderTagComparatorCircuit(document.getElementById("tagcmp-output"), res);
  } catch (err) {
    showError(err.message);
  }
}

async function loadArtifacts() {
  try {
    const data = await api.getHardwareArtifacts();
    loadedArtifacts = data.artifacts || [];
    const tabsEl = document.getElementById("artifact-tabs");
    if (!loadedArtifacts.length) return;
    tabsEl.innerHTML = loadedArtifacts
      .map((a, idx) => `<button class="btn-secondary artifact-btn" data-idx="${idx}">${a.category}/${a.name}</button>`)
      .join("");

    const selectArtifact = (idx) => {
      const a = loadedArtifacts[idx];
      if (!a) return;
      document.getElementById("artifact-meta").textContent = `${a.path} (${a.size_bytes} bytes)`;
      document.getElementById("artifact-code").textContent = a.content;
      document.getElementById("artifact-code").dataset.filename = a.name;
    };

    tabsEl.querySelectorAll(".artifact-btn").forEach((btn) => {
      btn.addEventListener("click", () => selectArtifact(Number(btn.dataset.idx)));
    });
    selectArtifact(0);
  } catch (err) {
    showError(err.message);
  }
}

function wireEvents() {
  document.querySelectorAll("nav.nav-tabs .nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("nav.nav-tabs .nav-tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-view").forEach((v) => v.classList.remove("active"));
      btn.classList.add("active");
      const tab = btn.dataset.tab;
      document.getElementById(`tab-${tab}`).classList.add("active");
      if (tab === "bookings") loadBookingsList();
    });
  });

  // Cursor-tracking frosted glass sheen
  let rafPending = false;
  document.addEventListener("mousemove", (e) => {
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(() => {
      rafPending = false;
      const target = e.target?.closest?.(".glass-panel, .glass-subcard");
      if (!target) return;
      const rect = target.getBoundingClientRect();
      target.style.setProperty("--mx", `${e.clientX - rect.left}px`);
      target.style.setProperty("--my", `${e.clientY - rect.top}px`);
    });
  }, { passive: true });

  document.getElementById("btn-toggle-advanced").addEventListener("click", () => {
    document.getElementById("config-drawer").classList.toggle("open");
  });

  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      applyPresetToUI(btn.dataset.preset);
      runFullSimulation();
    });
  });

  document.getElementById("btn-test-invalid-cfg").addEventListener("click", async () => {
    try {
      await api.runSimulation({ ...readConfigFromUI(), l1_size_bytes: 3000 });
    } catch (err) {
      showError(`Verified Exception Handler -> ${err.message}`);
    }
  });

  document.querySelectorAll(".fp-trap-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.runFp32Alu({
          operand_a: Number(btn.dataset.a),
          operand_b: Number(btn.dataset.b),
          operation: btn.dataset.op,
          trap_exceptions: true,
        });
      } catch (err) {
        showError(`IEEE 754 Hardware Exception Trapped -> ${err.message}`);
      }
    });
  });

  document.getElementById("btn-preset-hit").addEventListener("click", () => {
    document.getElementById("hw-addr").value = "0x041248";
    document.getElementById("hw-way1-tag").value = "0x209";
    document.getElementById("hw-way1-valid").value = "1";
    runTagComparator();
  });

  document.getElementById("btn-reset-telemetry").addEventListener("click", async () => {
    try {
      renderLiveTelemetry(await api.resetLiveTelemetry());
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("btn-dismiss-error").addEventListener("click", clearError);
  document.getElementById("btn-run-sim").addEventListener("click", runFullSimulation);
  document.getElementById("btn-run-sweep").addEventListener("click", runSweepOnly);
  document.getElementById("btn-calc-fare").addEventListener("click", runFareOnly);
  document.getElementById("btn-run-tagcmp").addEventListener("click", runTagComparator);

  document.getElementById("btn-copy-artifact").addEventListener("click", () => {
    navigator.clipboard?.writeText(document.getElementById("artifact-code").textContent);
  });

  document.getElementById("btn-dl-artifact").addEventListener("click", () => {
    const pre = document.getElementById("artifact-code");
    const blob = new Blob([pre.textContent], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = pre.dataset.filename || "artifact.txt";
    a.click();
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  wireEvents();
  applyPresetToUI("peak_tatkal");
  await Promise.all([
    initRailPortal({ onError: showError, onTelemetry: renderLiveTelemetry }),
    runFullSimulation(),
    runTagComparator(),
    loadArtifacts(),
  ]);
  try {
    renderLiveTelemetry(await api.getLiveTelemetry());
  } catch {
    // ignore
  }
});
