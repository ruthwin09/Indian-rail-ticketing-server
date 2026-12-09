import { api } from "./api.js";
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
    l2_size_bytes: 16384,
    l2_associativity: 8,
    physical_memory_bytes: 262144,
    page_size_bytes: 4096,
    tlb_entries: 16,
    page_replacement_policy: "LRU",
  },
  peak_tatkal: {
    workload_mode: "peak_tatkal",
    num_requests: 3000,
    locality: 0.78,
    num_cores: 4,
    l1_size_bytes: 2048,
    l1_block_size_bytes: 64,
    l1_associativity: 4,
    l1_replacement: "LRU",
    l1_write_policy: "write-back",
    l2_enabled: true,
    l2_size_bytes: 16384,
    l2_associativity: 8,
    physical_memory_bytes: 262144,
    page_size_bytes: 4096,
    tlb_entries: 16,
    page_replacement_policy: "LRU",
  },
  thrashing: {
    workload_mode: "peak_tatkal",
    num_requests: 2500,
    locality: 0.45,
    num_cores: 8,
    l1_size_bytes: 1024,
    l1_block_size_bytes: 64,
    l1_associativity: 1,
    l1_replacement: "FIFO",
    l1_write_policy: "write-through",
    l2_enabled: true,
    l2_size_bytes: 4096,
    l2_associativity: 2,
    physical_memory_bytes: 65536,
    page_size_bytes: 4096,
    tlb_entries: 8,
    page_replacement_policy: "FIFO",
  },
  optimal: {
    workload_mode: "peak_tatkal",
    num_requests: 3000,
    locality: 0.85,
    num_cores: 4,
    l1_size_bytes: 4096,
    l1_block_size_bytes: 64,
    l1_associativity: 8,
    l1_replacement: "LRU",
    l1_write_policy: "write-back",
    l2_enabled: true,
    l2_size_bytes: 32768,
    l2_associativity: 8,
    physical_memory_bytes: 524288,
    page_size_bytes: 4096,
    tlb_entries: 32,
    page_replacement_policy: "LRU",
  },
};

let latestSim = null;
let loadedArtifacts = [];

function showError(msg) {
  const banner = document.getElementById("error-banner");
  document.getElementById("error-text").textContent = msg;
  banner.classList.add("visible");
}

function clearError() {
  document.getElementById("error-banner").classList.remove("visible");
}

function readConfigFromUI() {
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
    l2_size_bytes: Number(document.getElementById("cfg-l2-size").value),
    l2_associativity: Number(document.getElementById("cfg-l2-assoc").value),
    physical_memory_bytes: Number(document.getElementById("cfg-ram-bytes").value),
    page_size_bytes: Number(document.getElementById("cfg-page-size").value),
    tlb_entries: Number(document.getElementById("cfg-tlb-entries").value),
    tlb_associativity: Number(document.getElementById("cfg-tlb-entries").value),
    page_replacement_policy: document.getElementById("cfg-page-policy").value,
    tlb_policy: document.getElementById("cfg-page-policy").value,
    base_fare: Number(document.getElementById("fp-base-fare").value),
    train_class: document.getElementById("fp-class").value,
    passengers: Number(document.getElementById("fp-passengers").value),
    is_tatkal: document.getElementById("fp-tatkal").value === "true",
    rounding_mode: document.getElementById("fp-rounding").value,
  };
}

function applyPresetToUI(presetKey) {
  const p = PRESETS[presetKey];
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
  document.getElementById("cfg-l2-size").value = p.l2_size_bytes;
  document.getElementById("cfg-l2-assoc").value = p.l2_associativity;
  document.getElementById("cfg-ram-bytes").value = p.physical_memory_bytes;
  document.getElementById("cfg-page-size").value = p.page_size_bytes;
  document.getElementById("cfg-tlb-entries").value = p.tlb_entries;
  document.getElementById("cfg-page-policy").value = p.page_replacement_policy;
}

function renderKPIs(sim) {
  const k = sim.kpis;
  const cards = [
    { label: "L1 Cache Hit Ratio", val: `${(k.l1_hit_ratio * 100).toFixed(2)}%`, sub: `${sim.cache.l1.mapping_type} · ${sim.cache.l1.replacement_policy}` },
    { label: "L2 Cache Hit Ratio", val: k.l2_hit_ratio !== null ? `${(k.l2_hit_ratio * 100).toFixed(2)}%` : "Disabled", sub: `Global Hit: ${(k.global_hit_ratio * 100).toFixed(2)}%` },
    { label: "Theoretical AMAT", val: `${k.theoretical_amat_cycles.toFixed(2)} cyc`, sub: `Effective: ${k.effective_amat_cycles.toFixed(2)} cyc` },
    { label: "TLB Hit Rate", val: `${(k.tlb_hit_rate * 100).toFixed(2)}%`, sub: `Page Faults: ${k.page_faults} (${(k.page_fault_rate * 100).toFixed(2)}%)` },
    { label: "Total Exec Cycles", val: k.total_execution_cycles.toLocaleString(), sub: `Average CPI: ${k.cpi.toFixed(2)}` },
    { label: "CPU Cycles Saved (DMA)", val: k.cpu_cycles_saved_by_dma.toLocaleString(), sub: `${sim.io_dma.summary.speedup_vs_pio}x vs PIO` },
    { label: "Parallel Speedup", val: `${k.parallel_speedup}x`, sub: `${sim.parallel.num_cores} Cores · ${k.coherence_misses} Coh. Misses` },
    { label: "Server Throughput", val: `${k.throughput_krps.toLocaleString()} kRPS`, sub: `Mode: ${sim.workload.mode}` },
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
}

function renderOverviewBoxes(sim) {
  const w = sim.workload;
  document.getElementById("workload-pill").textContent =
    w.mode === "peak_tatkal" ? "10 AM Peak Tatkal Window" : "Normal Booking Window";

  const cats = Object.entries(w.category_counts);
  document.getElementById("workload-summary-box").innerHTML = `
    <div style="display:flex; flex-direction:column; gap:10px;">
      ${cats
        .map(([name, cnt]) => {
          const pct = ((cnt / Math.max(1, w.total_requests)) * 100).toFixed(1);
          return `
            <div>
              <div style="display:flex; justify-content:space-between; font-size:0.83rem; font-weight:700;">
                <span>${name.replace("_", " ").toUpperCase()}</span>
                <span class="mono">${cnt} (${pct}%)</span>
              </div>
              <div style="height:12px; background:rgba(255,255,255,0.6); border-radius:8px; overflow:hidden; margin-top:4px;">
                <div style="width:${pct}%; height:100%; background:linear-gradient(90deg, #6F4E37, #7A639E);"></div>
              </div>
            </div>`;
        })
        .join("")}
      <div class="glass-subcard" style="padding:10px 12px; font-size:0.8rem;">
        Reads: <strong class="mono">${w.read_count}</strong> · Writes: <strong class="mono">${w.write_count}</strong> ·
        Unique 4KB Pages: <strong class="mono">${w.unique_4kb_pages}</strong> · Block Reuse: <strong class="mono">${w.address_reuse_factor}x</strong>
      </div>
    </div>`;

  const c = sim.cache;
  document.getElementById("amat-summary-box").innerHTML = `
    <div class="table-wrap">
      <table class="glass-table">
        <thead><tr><th>Metric</th><th>Value</th></tr></thead>
        <tbody>
          <tr><td>L1 Accesses / Hits / Misses</td><td class="mono">${c.l1.accesses} / ${c.l1.hits} / ${c.l1.misses}</td></tr>
          <tr><td>L2 Accesses / Hits / Misses</td><td class="mono">${c.l2 ? `${c.l2.accesses} / ${c.l2.hits} / ${c.l2.misses}` : "Bypassed"}</td></tr>
          <tr><td>Theoretical AMAT</td><td class="mono">${c.theoretical_amat_cycles} cycles</td></tr>
          <tr><td>Effective Simulated AMAT</td><td class="mono">${c.effective_amat_cycles} cycles</td></tr>
          <tr><td>Main Memory Traffic</td><td class="mono">${c.main_memory_reads} reads, ${c.main_memory_writes} writes</td></tr>
          <tr><td>Total Memory Subsystem Cycles</td><td class="mono">${c.total_memory_cycles.toLocaleString()} cycles</td></tr>
        </tbody>
      </table>
    </div>`;

  const tbody = document.querySelector("#trace-table tbody");
  tbody.innerHTML = sim.trace_sample
    .map(
      (r) => `
      <tr>
        <td class="mono">${r.seq_id}</td>
        <td class="mono">C${r.core_id}</td>
        <td><span class="${r.op === "R" ? "pill-hit" : "pill-warn"}">${r.op}</span></td>
        <td>${r.category}</td>
        <td class="mono">${r.train_no}</td>
        <td class="mono">${r.va_hex}</td>
        <td><span class="${r.tlb_hit ? "pill-hit" : "pill-miss"}">${r.tlb_hit ? "HIT" : "MISS"}</span></td>
        <td><span class="${r.page_fault ? "pill-miss" : "pill-hit"}">${r.page_fault ? "FAULT" : "OK"}</span></td>
        <td class="mono">${r.pa_hex}</td>
        <td><span class="${r.l1_hit ? "pill-hit" : "pill-miss"}">${r.l1_hit ? "HIT" : "MISS"}</span></td>
        <td>${r.l2_hit === null ? "-" : `<span class="${r.l2_hit ? "pill-hit" : "pill-miss"}">${r.l2_hit ? "HIT" : "MISS"}</span>`}</td>
        <td class="mono">${r.resolved_at}</td>
        <td class="mono">${r.total_step_cycles}</td>
      </tr>`
    )
    .join("");
}

function renderCacheMatrix(sim) {
  const sets = sim.cache_snapshot.l1_sets || [];
  document.getElementById("l1-matrix").innerHTML = sets
    .map(
      (s) => `
      <div class="cache-set-row">
        <div class="set-label">Set ${s.set_index}</div>
        <div class="way-grid">
          ${s.ways
            .map(
              (w) => `
              <div class="way-box ${w.valid ? "valid" : ""} ${w.dirty ? "dirty" : ""}">
                <div><strong>W${w.way}</strong> · V:${w.valid ? 1 : 0} D:${w.dirty ? 1 : 0}</div>
                <div>Tag: ${w.tag_hex}</div>
                <div>Blk: ${w.block_addr_hex}</div>
              </div>`
            )
            .join("")}
        </div>
      </div>`
    )
    .join("");
}

function renderVirtualMemoryTab(sim) {
  const vm = sim.virtual_memory;
  document.getElementById("vm-kpis").innerHTML = [
    { label: "TLB Hit Rate", val: `${(vm.tlb_hit_rate * 100).toFixed(2)}%`, sub: `${vm.tlb_hits} Hits / ${vm.tlb_misses} Misses` },
    { label: "Page Fault Rate", val: `${(vm.page_fault_rate * 100).toFixed(2)}%`, sub: `${vm.page_faults} Faults / ${vm.translations} Accesses` },
    { label: "Physical Frames", val: `${vm.resident_pages} / ${vm.physical_frames}`, sub: `Page Size: ${vm.page_size_bytes} B` },
    { label: "Page Evictions", val: `${vm.page_evictions}`, sub: `Dirty Swaps: ${vm.dirty_page_swaps} (${vm.page_replacement_policy})` },
  ]
    .map(
      (c) => `<div class="glass-subcard kpi-card"><div class="kpi-label">${c.label}</div><div class="kpi-value">${c.val}</div><div class="kpi-detail">${c.sub}</div></div>`
    )
    .join("");

  document.querySelector("#tlb-table tbody").innerHTML = sim.vm_snapshot.tlb
    .map(
      (e) => `
      <tr>
        <td class="mono">${e.set}</td>
        <td class="mono">${e.way}</td>
        <td><span class="${e.valid ? "pill-hit" : "pill-miss"}">${e.valid ? "1" : "0"}</span></td>
        <td class="mono">${e.vpn_hex}</td>
        <td class="mono">${e.pfn}</td>
        <td class="mono">${e.dirty ? "1" : "0"}</td>
        <td class="mono">${e.last_used_tick}</td>
      </tr>`
    )
    .join("");

  document.querySelector("#pt-table tbody").innerHTML = sim.vm_snapshot.page_table
    .map(
      (p) => `
      <tr>
        <td class="mono">${p.vpn_hex}</td>
        <td class="mono">${p.pfn}</td>
        <td><span class="${p.valid ? "pill-hit" : "pill-miss"}">${p.valid ? "1" : "0"}</span></td>
        <td class="mono">${p.dirty ? "1" : "0"}</td>
        <td class="mono">${p.referenced ? "1" : "0"}</td>
        <td class="mono">${p.loaded_tick}</td>
        <td class="mono">${p.last_used_tick}</td>
      </tr>`
    )
    .join("");
}

function renderFp32BitRegister(title, decoded) {
  const [sStr, eStr, mStr] = decoded.binary_grouped.split(" | ");
  const expCells = eStr
    .split("")
    .map((b, i) => `<span class="bit-cell bit-exp" title="Bit ${30 - i} (Exp[${7 - i}]) = ${b}">${b}</span>`)
    .join("");
  const mantCells = mStr
    .split("")
    .map((b, i) => `<span class="bit-cell bit-mant" title="Bit ${22 - i} (Mant[${22 - i}]) = ${b}">${b}</span>`)
    .join("");

  return `
    <div class="glass-subcard" style="padding:14px 16px; margin-bottom:12px;">
      <div style="display:flex; flex-wrap:wrap; justify-content:space-between; gap:8px; align-items:center;">
        <strong>${title}: <span class="mono">${decoded.value_str}</span></strong>
        <span class="badge-pill mono">${decoded.hex_str} · ${decoded.category} · Exp=${decoded.exponent_unbiased ?? "Spec"}</span>
      </div>
      <div class="fp32-bits-row">
        <div class="fp32-group">
          <span class="fp32-group-label">Sign (1b)</span>
          <div class="bit-cells"><span class="bit-cell bit-sign" title="Bit 31 (Sign) = ${sStr}">${sStr}</span></div>
        </div>
        <div class="fp32-group">
          <span class="fp32-group-label">Exponent (8b, Bias 127)</span>
          <div class="bit-cells">${expCells}</div>
        </div>
        <div class="fp32-group">
          <span class="fp32-group-label">Mantissa (23b)</span>
          <div class="bit-cells">${mantCells}</div>
        </div>
      </div>
    </div>`;
}

function renderIEEE754Fare(res) {
  const p = res.primary;
  const cmp = p.components;
  const ex = p.exact_decimal;

  document.getElementById("fp-fare-output").innerHTML = `
    <div class="kpi-grid">
      <div class="glass-subcard kpi-card"><div class="kpi-label">FP32 Total Payable</div><div class="kpi-value">₹${cmp.total_fare_fp32.value_str}</div><div class="kpi-detail">Exact Decimal: ₹${ex.total_fare.toFixed(4)}</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Tatkal + GST</div><div class="kpi-value">₹${cmp.tatkal_surcharge_fp32.value_str} + ₹${cmp.gst_fp32.value_str}</div><div class="kpi-detail">${res.inputs.class_label}</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Cancellation Refund</div><div class="kpi-value">₹${cmp.refund_fp32.value_str}</div><div class="kpi-detail">${p.refund_rule}</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">100K-Tx Rounding Drift</div><div class="kpi-value">₹${p.rounding_error.scale_100k_bookings_drift_inr.toFixed(2)}</div><div class="kpi-detail">ALU Cycles: ${p.alu_cycles} · Err: ₹${p.rounding_error.total_abs_error_inr.toExponential(3)}</div></div>
    </div>
    ${renderFp32BitRegister("Total Payable (IEEE 754 FP32)", cmp.total_fare_fp32)}
    ${renderFp32BitRegister("GST Tax Component", cmp.gst_fp32)}
    ${renderFp32BitRegister("Cancellation Refund", cmp.refund_fp32)}
    <h4 style="margin:14px 0 8px;">Rounding Mode Error Comparison (vs Exact Decimal)</h4>
    <div class="table-wrap">
      <table class="glass-table">
        <thead><tr><th>Rounding Mode</th><th>FP32 Hex</th><th>FP32 Value</th><th>Exact Decimal</th><th>Single-Tx Error (INR)</th><th>100K Bookings Drift (INR)</th></tr></thead>
        <tbody>
          ${res.rounding_comparison
            .map(
              (r) => `
              <tr>
                <td><strong>${r.rounding_mode}</strong></td>
                <td class="mono">${r.fp32_hex}</td>
                <td class="mono">${r.fp32_total}</td>
                <td class="mono">${r.exact_total}</td>
                <td class="mono">${r.abs_error_inr.toExponential(4)}</td>
                <td class="mono">₹${r.drift_100k_tx_inr.toFixed(3)}</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>`;
}

function renderIODMAComparison(ioRes) {
  const s = ioRes.summary;
  const maxCyc = Math.max(...ioRes.modes.map((m) => m.total_transfer_cycles), 1);

  document.getElementById("io-comparison-output").innerHTML = `
    <div class="kpi-grid">
      <div class="glass-subcard kpi-card"><div class="kpi-label">PIO CPU Cycles</div><div class="kpi-value">${s.pio_cpu_cycles.toLocaleString()}</div><div class="kpi-detail">100% CPU Polling Block</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Interrupt I/O CPU Cycles</div><div class="kpi-value">${s.irq_cpu_cycles.toLocaleString()}</div><div class="kpi-detail">${ioRes.num_irq_chunks} Interrupts</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Max Cycles Saved by DMA</div><div class="kpi-value">${s.max_cpu_cycles_saved_by_dma.toLocaleString()}</div><div class="kpi-detail">${s.speedup_vs_pio}x CPU Efficiency vs PIO</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Transfer Size</div><div class="kpi-value">${ioRes.config.transfer_size_bytes} B</div><div class="kpi-detail">${ioRes.num_words} Words @ ${ioRes.config.cpu_clock_ghz} GHz</div></div>
    </div>
    <div style="display:flex; flex-direction:column; gap:14px;">
      ${ioRes.modes
        .map((m) => {
          const widthPct = ((m.total_transfer_cycles / maxCyc) * 100).toFixed(1);
          const segs = m.timeline
            .map((t) => {
              const p = ((t.cycles / m.total_transfer_cycles) * 100).toFixed(1);
              const pctNum = Number(p);
              const labelText = pctNum >= 24 ? t.phase : pctNum >= 12 ? t.phase.split(" ")[0] : "";
              return `<div class="tl-seg actor-${t.actor}" style="width:${p}%" title="${t.phase}: ${t.cycles} cyc">${labelText}</div>`;
            })
            .join("");
          return `
            <div class="glass-subcard" style="padding:12px 14px;">
              <div style="display:flex; flex-wrap:wrap; justify-content:space-between; margin-bottom:6px; font-size:0.84rem;">
                <strong>${m.label}</strong>
                <span class="mono">Total: ${m.total_transfer_cycles} cyc · CPU Busy: ${m.cpu_busy_cycles} · Saved: ${m.cpu_cycles_saved_vs_pio} · ${m.throughput_mbps} MB/s</span>
              </div>
              <div class="timeline-bar" style="width:${widthPct}%; min-width:120px;">${segs}</div>
            </div>`;
        })
        .join("")}
    </div>`;
}

function renderParallelPanel(p) {
  document.getElementById("parallel-output").innerHTML = `
    <div class="kpi-grid">
      <div class="glass-subcard kpi-card"><div class="kpi-label">Parallel Speedup</div><div class="kpi-value">${p.effective_speedup}x</div><div class="kpi-detail">${p.num_cores} Cores Active</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Coherence Invalidations</div><div class="kpi-value">${p.coherence_invalidations}</div><div class="kpi-detail">Coherence Misses: ${p.coherence_misses}</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">L2 Contention Stall</div><div class="kpi-value">${p.l2_contention_cycles.toLocaleString()} cyc</div><div class="kpi-detail">Shared L2 Hit: ${(p.shared_l2_hit_ratio * 100).toFixed(2)}%</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Aggregate CPI</div><div class="kpi-value">${p.avg_cpi}</div><div class="kpi-detail">${p.throughput_k_requests_per_sec} kRPS</div></div>
    </div>
    <div class="table-wrap">
      <table class="glass-table">
        <thead><tr><th>Core</th><th>Booking Ops</th><th>Core Cycles</th><th>Core CPI</th><th>L1 Hit Ratio</th><th>L1 Misses</th><th>Coherence Misses</th></tr></thead>
        <tbody>
          ${p.per_core
            .map(
              (c) => `
              <tr>
                <td class="mono">Core ${c.core_id}</td>
                <td class="mono">${c.ops}</td>
                <td class="mono">${c.cycles.toLocaleString()}</td>
                <td class="mono">${c.cpi}</td>
                <td class="mono">${(c.l1_hit_ratio * 100).toFixed(2)}%</td>
                <td class="mono">${c.l1_misses}</td>
                <td class="mono">${c.coherence_misses}</td>
              </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>`;
}

async function runFullSimulation() {
  clearError();
  const btn = document.getElementById("btn-run-sim");
  btn.disabled = true;
  btn.textContent = "Simulating...";
  try {
    const cfg = readConfigFromUI();
    const sim = await api.runSimulation(cfg);
    latestSim = sim;

    renderKPIs(sim);
    renderPipelineDiagram(document.getElementById("pipeline-diagram"), sim);
    renderOverviewBoxes(sim);
    renderThreeCsChart(document.getElementById("three-cs-chart"), sim.cache);
    renderCacheMatrix(sim);
    renderVirtualMemoryTab(sim);
    renderIEEE754Fare(sim.ieee754_fee);
    renderIODMAComparison(sim.io_dma);
    renderParallelPanel(sim.parallel);

    const sweepAxis = document.getElementById("sweep-axis").value;
    const sweep = await api.runSweep(cfg, sweepAxis);
    renderSweepChart(document.getElementById("sweep-chart"), sweep);
  } catch (err) {
    showError(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Full Simulation";
  }
}

async function runSweepOnly() {
  clearError();
  try {
    const cfg = readConfigFromUI();
    const axis = document.getElementById("sweep-axis").value;
    const sweep = await api.runSweep(cfg, axis);
    renderSweepChart(document.getElementById("sweep-chart"), sweep);
  } catch (err) {
    showError(err.message);
  }
}

async function runFareOnly() {
  clearError();
  try {
    const cancelVal = document.getElementById("fp-cancel-hrs").value;
    const res = await api.calcRailFare({
      base_fare: Number(document.getElementById("fp-base-fare").value),
      train_class: document.getElementById("fp-class").value,
      passengers: Number(document.getElementById("fp-passengers").value),
      is_tatkal: document.getElementById("fp-tatkal").value === "true",
      cancellation_hours_before: cancelVal === "" ? null : Number(cancelVal),
      rounding_mode: document.getElementById("fp-rounding").value,
    });
    renderIEEE754Fare(res);
  } catch (err) {
    showError(err.message);
  }
}

async function runAluOnly(trapExceptions = true) {
  clearError();
  try {
    const res = await api.runFp32Alu({
      operand_a: Number(document.getElementById("alu-a").value),
      operand_b: Number(document.getElementById("alu-b").value),
      operation: document.getElementById("alu-op").value,
      rounding_mode: document.getElementById("fp-rounding").value,
      trap_exceptions: trapExceptions,
    });
    document.getElementById("alu-output").innerHTML = `
      ${renderFp32BitRegister("Operand A", res.operand_a)}
      ${renderFp32BitRegister("Operand B", res.operand_b)}
      ${renderFp32BitRegister("ALU Result", res.result)}
      <div class="badge-pill">Flags: Overflow=${res.flags.overflow} · Underflow=${res.flags.underflow} · Inexact=${res.flags.inexact} · Div0=${res.flags.div_by_zero} · Invalid=${res.flags.invalid_op}</div>`;
  } catch (err) {
    showError(`Hardware FP32 Exception Trapped -> ${err.message}`);
  }
}

async function runIOOnly() {
  clearError();
  try {
    const res = await api.compareIO({
      transfer_size_bytes: Number(document.getElementById("io-size").value),
      interrupt_block_bytes: Number(document.getElementById("io-chunk").value),
      device_latency_cycles: Number(document.getElementById("io-dev-lat").value),
      isr_overhead_cycles: Number(document.getElementById("io-isr").value),
      cpu_clock_ghz: Number(document.getElementById("io-clock").value),
    });
    renderIODMAComparison(res);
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
    if (!loadedArtifacts.length) {
      tabsEl.innerHTML = "<span class='section-sub'>Hardware files loading...</span>";
      return;
    }
    tabsEl.innerHTML = loadedArtifacts
      .map(
        (a, idx) =>
          `<button class="btn-secondary artifact-btn" data-idx="${idx}">${a.category}/${a.name}</button>`
      )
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

function renderLiveTelemetry(t) {
  if (!t) return;
  const pill = document.getElementById("live-telemetry-pill");
  if (pill) {
    pill.innerHTML = `<span class="status-dot"></span> L1: ${(t.l1_hit_ratio * 100).toFixed(1)}% · TLB: ${(t.tlb_hit_rate * 100).toFixed(1)}% · DMA: ${t.dma_cycles_saved_total.toLocaleString()} cyc`;
  }

  const panel = document.getElementById("live-telemetry-panel");
  if (!panel) return;
  const events = t.recent_events || [];
  panel.innerHTML = `
    <div class="kpi-grid" style="margin-bottom:14px;">
      <div class="glass-subcard kpi-card"><div class="kpi-label">Live Portal Actions</div><div class="kpi-value">${t.total_portal_events}</div><div class="kpi-detail">${t.total_memory_accesses} Memory Probes</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Live L1 Hit Ratio</div><div class="kpi-value">${(t.l1_hit_ratio * 100).toFixed(2)}%</div><div class="kpi-detail">L2 Hit: ${(t.l2_hit_ratio * 100).toFixed(2)}% · AMAT ${t.theoretical_amat_cycles.toFixed(2)}</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">Live TLB Hit Rate</div><div class="kpi-value">${(t.tlb_hit_rate * 100).toFixed(2)}%</div><div class="kpi-detail">Page Faults: ${t.page_faults}</div></div>
      <div class="glass-subcard kpi-card"><div class="kpi-label">DMA + FP32 Offload</div><div class="kpi-value">${t.dma_cycles_saved_total.toLocaleString()} cyc</div><div class="kpi-detail">FP32 ALU: ${t.fp32_alu_cycles_total} cycles</div></div>
    </div>
    ${events.length ? `
    <div class="table-wrap">
      <table class="glass-table">
        <thead><tr><th>Time</th><th>Portal Action</th><th>Segment</th><th>Op</th><th>Probes</th><th>L1 Hits</th><th>TLB Hits</th><th>DMA Saved</th><th>Last VA &rarr; PA</th><th>Detail</th></tr></thead>
        <tbody>
          ${events.slice(0, 10).map((e) => `
            <tr>
              <td class="mono">${e.timestamp}</td>
              <td><strong>${e.action}</strong></td>
              <td class="mono">${e.segment}</td>
              <td><span class="${e.op === "R" ? "pill-hit" : "pill-warn"}">${e.op}</span></td>
              <td class="mono">${e.accesses}</td>
              <td class="mono">${e.l1_hits}/${e.accesses}</td>
              <td class="mono">${e.tlb_hits}/${e.accesses}</td>
              <td class="mono">${e.dma_saved_cycles}</td>
              <td class="mono">${e.last_va} &rarr; ${e.last_pa}</td>
              <td>${e.detail}</td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>` : `<p class="section-sub">Search trains, open a coach seat-map, or book a ticket to see real hardware memory events stream here.</p>`}
  `;
}

function wireEvents() {
  const coaControls = document.getElementById("coa-controls-wrap");
  document.querySelectorAll("nav.nav-tabs .nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("nav.nav-tabs .nav-tab").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-view").forEach((v) => v.classList.remove("active"));
      btn.classList.add("active");
      const tab = btn.dataset.tab;
      document.getElementById(`tab-${tab}`).classList.add("active");
      if (coaControls) {
        coaControls.style.display = (tab === "portal" || tab === "bookings") ? "none" : "block";
      }
      if (tab === "bookings") {
        loadBookingsList();
      }
    });
  });

  document.getElementById("btn-reset-telemetry")?.addEventListener("click", async () => {
    try {
      const t = await api.resetLiveTelemetry();
      renderLiveTelemetry(t);
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("btn-toggle-config").addEventListener("click", () => {
    const drawer = document.getElementById("config-drawer");
    drawer.classList.toggle("open");
  });

  // Cursor-tracking frosted glass specular sheen across panels & subcards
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

  document.getElementById("btn-dismiss-error").addEventListener("click", clearError);
  document.getElementById("btn-run-sim").addEventListener("click", runFullSimulation);
  document.getElementById("btn-run-sweep").addEventListener("click", runSweepOnly);
  document.getElementById("btn-calc-fare").addEventListener("click", runFareOnly);
  document.getElementById("btn-run-alu").addEventListener("click", () => runAluOnly(true));
  document.getElementById("btn-run-io").addEventListener("click", runIOOnly);
  document.getElementById("btn-run-tagcmp").addEventListener("click", runTagComparator);

  document.querySelectorAll(".fp-trap-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("alu-a").value = btn.dataset.a;
      document.getElementById("alu-b").value = btn.dataset.b;
      document.getElementById("alu-op").value = btn.dataset.op;
      runAluOnly(true);
    });
  });

  document.getElementById("btn-copy-artifact").addEventListener("click", () => {
    const text = document.getElementById("artifact-code").textContent;
    navigator.clipboard?.writeText(text);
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
    runAluOnly(false),
    runTagComparator(),
    loadArtifacts(),
  ]);
});
