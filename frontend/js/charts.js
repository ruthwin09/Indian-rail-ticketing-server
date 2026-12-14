/** Interactive SVG Chart & Hardware Schematic Renderers (Mocha / Platinum / Lavender palette). */

export function renderPipelineDiagram(container, sim) {
  const k = sim.kpis;
  const l1 = sim.cache.l1;
  const l2 = sim.cache.l2;
  const vm = sim.virtual_memory;

  const l2HitStr = l2 ? `${(l2.hit_ratio * 100).toFixed(1)}%` : "Disabled";
  const l2SubStr = l2 ? `${l2.size_bytes / 1024}KB · ${l2.associativity}-way` : "Bypassed";

  container.innerHTML = `
  <svg viewBox="0 0 1040 190" width="100%" height="190" role="img" aria-label="Memory Subsystem Flow Diagram">
    <defs>
      <linearGradient id="mochaGrad" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#2347C6"/>
        <stop offset="100%" stop-color="#132C86"/>
      </linearGradient>
      <linearGradient id="glassNode" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="rgba(255,255,255,0.88)"/>
        <stop offset="100%" stop-color="rgba(227, 234, 255,0.72)"/>
      </linearGradient>
      <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#2347C6"/>
      </marker>
    </defs>

    <!-- Animated Data-Flow Arrows -->
    <line x1="158" y1="88" x2="205" y2="88" stroke="#2347C6" stroke-width="2.6" class="flow-line-anim" marker-end="url(#arrow)"/>
    <line x1="365" y1="88" x2="412" y2="88" stroke="#2347C6" stroke-width="2.6" class="flow-line-anim" marker-end="url(#arrow)"/>
    <line x1="572" y1="88" x2="619" y2="88" stroke="#2347C6" stroke-width="2.6" class="flow-line-anim" marker-end="url(#arrow)"/>
    <line x1="779" y1="88" x2="826" y2="88" stroke="#2347C6" stroke-width="2.6" class="flow-line-anim" marker-end="url(#arrow)"/>

    <!-- Node 1: CPU Cores -->
    <g class="svg-node">
      <rect x="12" y="34" width="146" height="108" rx="16" fill="url(#mochaGrad)" stroke="#E7ECF6" stroke-width="1.5"/>
      <text x="85" y="64" text-anchor="middle" fill="#E7ECF6" font-size="13" font-weight="800">CPU CORES (${sim.parallel.num_cores})</text>
      <text x="85" y="88" text-anchor="middle" fill="#FFFFFF" font-size="16" font-weight="800" font-family="JetBrains Mono, monospace">CPI ${k.cpi.toFixed(2)}</text>
      <text x="85" y="112" text-anchor="middle" fill="#E3EAFF" font-size="11" font-weight="600">${sim.workload.total_requests} Mem Ops</text>
      <text x="85" y="129" text-anchor="middle" fill="#E3EAFF" font-size="10.5">${sim.parallel.effective_speedup}x Speedup</text>
    </g>

    <!-- Node 2: TLB & Page Table -->
    <g class="svg-node">
      <rect x="208" y="34" width="157" height="108" rx="16" fill="url(#glassNode)" stroke="#2347C6" stroke-width="1.4"/>
      <text x="286" y="60" text-anchor="middle" fill="#132C86" font-size="12.5" font-weight="800">TLB + PAGING</text>
      <text x="286" y="85" text-anchor="middle" fill="#0B8A66" font-size="16" font-weight="800" font-family="JetBrains Mono, monospace">${(vm.tlb_hit_rate * 100).toFixed(1)}% TLB</text>
      <text x="286" y="108" text-anchor="middle" fill="#2347C6" font-size="11" font-weight="700">Faults: ${vm.page_faults} (${(vm.page_fault_rate * 100).toFixed(2)}%)</text>
      <text x="286" y="127" text-anchor="middle" fill="#3B4A6E" font-size="10.5">${vm.page_size_bytes}B Page · ${vm.page_replacement_policy}</text>
    </g>

    <!-- Node 3: L1 Cache -->
    <g class="svg-node">
      <rect x="415" y="34" width="157" height="108" rx="16" fill="url(#glassNode)" stroke="#2347C6" stroke-width="1.4"/>
      <text x="493" y="60" text-anchor="middle" fill="#132C86" font-size="12.5" font-weight="800">L1 CACHE</text>
      <text x="493" y="85" text-anchor="middle" fill="#0B8A66" font-size="16" font-weight="800" font-family="JetBrains Mono, monospace">${(l1.hit_ratio * 100).toFixed(1)}% Hit</text>
      <text x="493" y="108" text-anchor="middle" fill="#2347C6" font-size="11" font-weight="700">${l1.size_bytes}B · ${l1.associativity}-way</text>
      <text x="493" y="127" text-anchor="middle" fill="#3B4A6E" font-size="10.5">${l1.replacement_policy} · ${l1.write_policy}</text>
    </g>

    <!-- Node 4: L2 Cache -->
    <g class="svg-node">
      <rect x="622" y="34" width="157" height="108" rx="16" fill="url(#glassNode)" stroke="#2347C6" stroke-width="1.4"/>
      <text x="700" y="60" text-anchor="middle" fill="#132C86" font-size="12.5" font-weight="800">SHARED L2 CACHE</text>
      <text x="700" y="85" text-anchor="middle" fill="#2347C6" font-size="16" font-weight="800" font-family="JetBrains Mono, monospace">${l2HitStr}</text>
      <text x="700" y="108" text-anchor="middle" fill="#2347C6" font-size="11" font-weight="700">${l2SubStr}</text>
      <text x="700" y="127" text-anchor="middle" fill="#3B4A6E" font-size="10.5">AMAT: ${k.theoretical_amat_cycles.toFixed(2)} cyc</text>
    </g>

    <!-- Node 5: Main Memory & DMA -->
    <g class="svg-node">
      <rect x="829" y="34" width="196" height="108" rx="16" fill="url(#glassNode)" stroke="#F2871F" stroke-width="1.6"/>
      <text x="927" y="60" text-anchor="middle" fill="#132C86" font-size="12.5" font-weight="800">DRAM + DMA NVMe</text>
      <text x="927" y="85" text-anchor="middle" fill="#2347C6" font-size="14.5" font-weight="800" font-family="JetBrains Mono, monospace">${sim.cache.main_memory_reads}R / ${sim.cache.main_memory_writes}W</text>
      <text x="927" y="108" text-anchor="middle" fill="#0B8A66" font-size="11" font-weight="700">DMA Saved: ${k.cpu_cycles_saved_by_dma.toLocaleString()} cyc</text>
      <text x="927" y="127" text-anchor="middle" fill="#3B4A6E" font-size="10.5">FP32 ALU · Fee &amp; Refund</text>
    </g>
  </svg>`;
}

export function renderSweepChart(container, sweep) {
  const pts = sweep.points || [];
  if (!pts.length) {
    container.innerHTML = "<p class='section-sub'>No sweep data.</p>";
    return;
  }

  const w = 640;
  const h = 290;
  const padL = 56;
  const padR = 56;
  const padT = 36;
  const padB = 54;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  const isCoreSweep = sweep.sweep_axis === "num_cores";
  const lineKey = isCoreSweep ? "speedup" : "amat";
  const lineLabel = isCoreSweep ? "Speedup (x)" : "AMAT (cycles)";
  const maxLine = Math.max(...pts.map((p) => Number(p[lineKey] || 0)), 1) * 1.15;

  const stepX = plotW / pts.length;
  const barW = Math.min(44, stepX * 0.55);

  const shortenLabel = (lbl) =>
    String(lbl)
      .replace("-Way Set-Associative", "-Way")
      .replace("Direct-Mapped", "Direct")
      .replace("Fully-Associative", "Full-Assoc");

  const bars = pts
    .map((p, i) => {
      const hr = (p.l1_hit_ratio || 0) * 100;
      const bh = (hr / 100) * plotH;
      const x = padL + i * stepX + (stepX - barW) / 2;
      const y = padT + plotH - bh;
      const shortLbl = shortenLabel(p.label);
      return `
        <g>
          <rect x="${x}" y="${y}" width="${barW}" height="${bh}" rx="6" fill="rgba(35, 71, 198,0.78)" stroke="#132C86" stroke-width="1" class="svg-bar"><title>${p.label}: ${hr.toFixed(2)}% L1 Hit Ratio</title></rect>
          <text x="${x + barW / 2}" y="${y - 6}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0B1B3F">${hr.toFixed(1)}%</text>
          <text x="${x + barW / 2}" y="${h - 24}" text-anchor="middle" font-size="10" font-weight="700" fill="#132C86">${shortLbl}</text>
        </g>`;
    })
    .join("");

  const polyPoints = pts
    .map((p, i) => {
      const cx = padL + i * stepX + stepX / 2;
      const val = Number(p[lineKey] || 0);
      const cy = padT + plotH - (val / maxLine) * plotH;
      return `${cx},${cy}`;
    })
    .join(" ");

  const dots = pts
    .map((p, i) => {
      const cx = padL + i * stepX + stepX / 2;
      const val = Number(p[lineKey] || 0);
      const cy = padT + plotH - (val / maxLine) * plotH;
      return `
        <circle cx="${cx}" cy="${cy}" r="5" fill="#E3EAFF" stroke="#F2871F" stroke-width="2.5" class="svg-dot"><title>${p.label}: ${val.toFixed(2)} ${lineLabel}</title></circle>
        <text x="${cx}" y="${cy - 10}" text-anchor="middle" font-size="10" font-weight="800" fill="#132C86">${val.toFixed(2)}</text>`;
    })
    .join("");

  container.innerHTML = `
  <svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}">
    <rect x="${padL}" y="${padT}" width="${plotW}" height="${plotH}" rx="8" fill="rgba(255,255,255,0.45)" stroke="rgba(35, 71, 198,0.18)"/>
    <text x="${padL}" y="18" font-size="11.5" font-weight="800" fill="#2347C6">Bars: L1 Hit Ratio (%)</text>
    <text x="${w - padR}" y="18" text-anchor="end" font-size="11.5" font-weight="800" fill="#132C86">Line: ${lineLabel}</text>
    ${bars}
    <polyline fill="none" stroke="#F2871F" stroke-width="2.8" points="${polyPoints}"/>
    ${dots}
  </svg>`;
}

export function renderThreeCsChart(container, cacheMetrics) {
  const l1 = cacheMetrics.l1;
  const items = [
    { label: "Compulsory (Cold)", value: l1.compulsory_misses, color: "#F2871F" },
    { label: "Capacity", value: l1.capacity_misses, color: "#2347C6" },
    { label: "Conflict", value: l1.conflict_misses, color: "#D13F37" },
  ];
  const total = Math.max(1, items.reduce((s, x) => s + x.value, 0));

  container.innerHTML = `
    <div style="display:flex; flex-direction:column; gap:14px;">
      ${items
        .map((it) => {
          const pct = ((it.value / total) * 100).toFixed(1);
          return `
            <div>
              <div style="display:flex; justify-content:space-between; font-size:0.84rem; font-weight:700; margin-bottom:5px;">
                <span>${it.label}</span>
                <span class="mono">${it.value} misses (${pct}%)</span>
              </div>
              <div style="height:18px; background:rgba(255,255,255,0.55); border-radius:9px; overflow:hidden; border:1px solid rgba(35, 71, 198,0.18);">
                <div class="progress-fill-anim" style="width:${pct}%; height:100%; background:${it.color}; border-radius:9px;"></div>
              </div>
            </div>`;
        })
        .join("")}
      <div class="glass-subcard" style="padding:12px 14px; font-size:0.82rem;">
        <strong>Write Traffic:</strong> L1 Write-Backs = <span class="mono">${l1.write_backs}</span> ·
        Write-Throughs = <span class="mono">${l1.write_throughs}</span> ·
        Evictions = <span class="mono">${l1.evictions}</span>
      </div>
    </div>`;
}

export function renderTagComparatorCircuit(container, hw) {
  const d = hw.decoded_address;
  const ways = hw.way_comparators;
  const hit = hw.or_gate_cache_hit === 1;

  const rowY = (i) => 55 + i * 58;
  const svgH = 70 + ways.length * 58;

  const wayRows = ways
    .map((w, i) => {
      const y = rowY(i);
      const xnorFill = w.xnor_comparator_out ? "#0B8A66" : "#D13F37";
      const andFill = w.and_hit_out ? "#0B8A66" : "#2347C6";
      return `
        <text x="18" y="${y + 4}" font-size="11" font-weight="800" fill="#132C86" font-family="JetBrains Mono, monospace">Way ${w.way} Tag: ${w.stored_tag_hex}</text>
        <line x1="168" y1="${y}" x2="235" y2="${y}" stroke="#2347C6" stroke-width="2"/>
        <rect x="235" y="${y - 17}" width="115" height="34" rx="8" fill="${xnorFill}"/>
        <text x="292" y="${y + 4}" text-anchor="middle" fill="#FFF" font-size="11" font-weight="800">XNOR CMP = ${w.xnor_comparator_out}</text>
        <line x1="350" y1="${y}" x2="415" y2="${y}" stroke="${xnorFill}" stroke-width="2"/>
        <text x="380" y="${y - 16}" font-size="10" font-weight="800" fill="#132C86">Valid=${w.valid_bit}</text>
        <rect x="415" y="${y - 17}" width="102" height="34" rx="8" fill="${andFill}"/>
        <text x="466" y="${y + 4}" text-anchor="middle" fill="#FFF" font-size="11" font-weight="800">AND = ${w.and_hit_out}</text>
        <line x1="517" y1="${y}" x2="600" y2="${svgH / 2}" stroke="${andFill}" stroke-width="2.2"/>
      `;
    })
    .join("");

  container.innerHTML = `
    <div style="margin-bottom:12px; display:flex; flex-wrap:wrap; gap:10px;">
      <span class="badge-pill mono">Addr: ${d.address_hex}</span>
      <span class="badge-pill mono">Tag (${d.bit_widths.tag_bits}b): ${d.tag_hex}</span>
      <span class="badge-pill mono">Set Index (${d.bit_widths.index_bits}b): ${d.set_index}</span>
      <span class="badge-pill mono">Offset (${d.bit_widths.offset_bits}b): ${d.block_offset}</span>
    </div>
    <svg viewBox="0 0 780 ${svgH}" width="100%" height="${svgH}">
      <rect x="8" y="8" width="764" height="${svgH - 16}" rx="14" fill="rgba(255,255,255,0.5)" stroke="rgba(35, 71, 198,0.22)"/>
      <text x="18" y="28" font-size="12" font-weight="800" fill="#2347C6">Incoming CPU Tag: ${d.tag_hex}</text>
      ${wayRows}
      <rect x="600" y="${svgH / 2 - 26}" width="150" height="52" rx="12" fill="${hit ? "#0B8A66" : "#D13F37"}"/>
      <text x="675" y="${svgH / 2 - 3}" text-anchor="middle" fill="#FFF" font-size="12" font-weight="800">OR GATE: ${hit ? "CACHE HIT" : "CACHE MISS"}</text>
      <text x="675" y="${svgH / 2 + 15}" text-anchor="middle" fill="#E7ECF6" font-size="10.5" font-weight="700">${hit ? `Matched Way ${hw.hit_way}` : "Fetch from L2/RAM"}</text>
    </svg>`;
}
