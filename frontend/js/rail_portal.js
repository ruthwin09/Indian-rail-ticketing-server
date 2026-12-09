import { api } from "./api.js";

const STEPS = [
  { id: 1, label: "1. Search Trains" },
  { id: 2, label: "2. Select Berths" },
  { id: 3, label: "3. Passenger Details" },
  { id: 4, label: "4. Payment Portal" },
  { id: 5, label: "5. E-Ticket (ERS)" },
];

const state = {
  step: 1,
  stations: [],
  search: {
    source_code: "ALL",
    dest_code: "ALL",
    journey_date: new Date(Date.now() + 86400000).toISOString().slice(0, 10),
    quota: "GENERAL",
    class_code: "ALL",
  },
  trains: [],
  selectedTrain: null,
  selectedClass: null,
  seatMap: null,
  activeCoach: null,
  selectedSeats: [], // [{coach, berth_no, berth_type}]
  hold: null,        // {hold_token, expires_at, ttl_seconds, seats}
  holdTimerId: null,
  passengers: [],
  contactEmail: "ruthwin@railportal.in",
  contactPhone: "9876543210",
  insuranceOpted: true,
  quote: null,
  paymentMethod: "UPI",
  selectedBank: "SBI",
  confirmedTicket: null,
};

let onErrorCb = () => {};
let onTelemetryCb = () => {};

function money(val) {
  return `₹${Number(val || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function renderStepper() {
  const el = document.getElementById("portal-stepper");
  if (!el) return;
  el.innerHTML = STEPS.map((s) => {
    const cls = s.id === state.step ? "active" : s.id < state.step ? "done" : "";
    return `<div class="step-chip ${cls}"><span class="step-num">${s.id < state.step ? "✓" : s.id}</span><span>${s.label}</span></div>`;
  }).join("");
}

function stopHoldTimer() {
  if (state.holdTimerId) {
    clearInterval(state.holdTimerId);
    state.holdTimerId = null;
  }
}

function startHoldTimer() {
  stopHoldTimer();
  const update = () => {
    const el = document.getElementById("hold-countdown");
    if (!el || !state.hold) return;
    const remMs = new Date(state.hold.expires_at).getTime() - Date.now();
    if (remMs <= 0) {
      el.textContent = "EXPIRED";
      stopHoldTimer();
      return;
    }
    const secs = Math.floor(remMs / 1000);
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    el.textContent = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  };
  update();
  state.holdTimerId = setInterval(update, 1000);
}

async function releaseCurrentHoldIfAny() {
  stopHoldTimer();
  if (state.hold?.hold_token) {
    try {
      await api.releaseHold(state.hold.hold_token);
    } catch {
      // ignore if already expired/used
    }
    state.hold = null;
  }
}

/* ---------------- STEP 1: SEARCH & TRAIN LIST ---------------- */
function renderStep1() {
  const stage = document.getElementById("portal-stage");
  const stOpts = (selected) =>
    `<option value="ALL" ${selected === "ALL" ? "selected" : ""}>All Stations</option>` +
    state.stations
      .map((s) => `<option value="${s.code}" ${selected === s.code ? "selected" : ""}>${s.city} (${s.code}) — ${s.name}</option>`)
      .join("");

  const trainCardsHtml = state.trains.length
    ? state.trains
        .map(
          (t) => `
      <div class="glass-panel train-card">
        <div class="train-card-top">
          <div>
            <span class="badge-pill mono">${t.train_no} · ${t.train_type}</span>
            <strong style="font-size:1.06rem; margin-left:8px;">${t.name}</strong>
          </div>
          <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
            ${t.has_pantry ? `<span class="pill-hit">Pantry / E-Catering</span>` : ""}
            <span class="badge-pill">${t.running_days.length === 7 ? "Runs Daily" : t.running_days.join(" · ")}</span>
          </div>
        </div>
        <div class="train-schedule-row">
          <div class="time-block">
            <strong>${t.departure_time}</strong>
            <span>${t.source_name} (${t.source_code})</span>
          </div>
          <div class="duration-line">${t.duration_label} · ${t.distance_km} km</div>
          <div class="time-block" style="text-align:right;">
            <strong>${t.arrival_time}</strong>
            <span>${t.dest_name} (${t.dest_code})</span>
          </div>
        </div>
        <div class="class-chips-row">
          ${t.classes
            .map(
              (c) => `
            <button class="class-avail-chip pick-class-btn" data-train="${t.train_no}" data-class="${c.class_code}">
              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                <strong class="mono" style="font-size:0.92rem;">${c.class_code}</strong>
                <strong class="mono" style="color:var(--mocha);">${money(c.total_fare_1pax)}</strong>
              </div>
              <div style="font-size:0.76rem; font-weight:800; color:${c.available_seats > 10 ? "var(--hit-color)" : c.available_seats > 0 ? "var(--warn-color)" : "var(--miss-color)"};">
                ${c.available_seats > 0 ? `AVAILABLE ${c.available_seats}` : "WL / FULL"}
              </div>
              <div style="font-size:0.7rem; color:#5C4B42;">Coaches: ${c.coaches.join(", ")}</div>
            </button>`
            )
            .join("")}
        </div>
      </div>`
        )
        .join("")
    : `<div class="glass-panel section-card"><p class="section-sub">No direct trains found for that route. Try setting Origin/Destination to "All Stations" or swapping routes.</p></div>`;

  stage.innerHTML = `
    <section class="glass-panel section-card">
      <div class="section-header">
        <div>
          <h2>Book Railway Tickets</h2>
          <span class="section-sub">Search live trains across India · Every search &amp; seat check runs on our L1/L2 Cache &amp; TLB engine</span>
        </div>
        <span class="badge-pill">${state.search.quota} QUOTA · ${state.trains.length} Trains</span>
      </div>
      <div class="search-bar-grid">
        <div class="field"><label for="rail-src">From Station</label><select id="rail-src">${stOpts(state.search.source_code)}</select></div>
        <button id="btn-swap-stations" class="swap-btn" title="Swap Origin & Destination">⇄</button>
        <div class="field"><label for="rail-dst">To Station</label><select id="rail-dst">${stOpts(state.search.dest_code)}</select></div>
        <div class="field"><label for="rail-date">Journey Date</label><input id="rail-date" type="date" value="${state.search.journey_date}" /></div>
        <div class="field"><label for="rail-quota">Quota</label>
          <select id="rail-quota">
            <option value="GENERAL" ${state.search.quota === "GENERAL" ? "selected" : ""}>GENERAL</option>
            <option value="TATKAL" ${state.search.quota === "TATKAL" ? "selected" : ""}>TATKAL (10 AM Surge)</option>
            <option value="LADIES" ${state.search.quota === "LADIES" ? "selected" : ""}>LADIES</option>
            <option value="SENIOR_CITIZEN" ${state.search.quota === "SENIOR_CITIZEN" ? "selected" : ""}>SENIOR CITIZEN</option>
          </select>
        </div>
        <div class="field"><label for="rail-cls">Class</label>
          <select id="rail-cls">
            <option value="ALL" ${state.search.class_code === "ALL" ? "selected" : ""}>All Classes</option>
            <option value="1A" ${state.search.class_code === "1A" ? "selected" : ""}>1A (First AC)</option>
            <option value="2A" ${state.search.class_code === "2A" ? "selected" : ""}>2A (AC 2 Tier)</option>
            <option value="3A" ${state.search.class_code === "3A" ? "selected" : ""}>3A (AC 3 Tier)</option>
            <option value="SL" ${state.search.class_code === "SL" ? "selected" : ""}>SL (Sleeper)</option>
            <option value="CC" ${state.search.class_code === "CC" ? "selected" : ""}>CC (Chair Car)</option>
            <option value="EC" ${state.search.class_code === "EC" ? "selected" : ""}>EC (Exec Chair)</option>
          </select>
        </div>
        <button id="btn-search-trains" class="btn-primary" style="height:38px;">Search Trains</button>
      </div>
    </section>
    <div id="trains-results-list">${trainCardsHtml}</div>
  `;

  document.getElementById("btn-swap-stations").addEventListener("click", () => {
    const s = document.getElementById("rail-src").value;
    const d = document.getElementById("rail-dst").value;
    document.getElementById("rail-src").value = d;
    document.getElementById("rail-dst").value = s;
  });

  document.getElementById("btn-search-trains").addEventListener("click", async () => {
    state.search.source_code = document.getElementById("rail-src").value;
    state.search.dest_code = document.getElementById("rail-dst").value;
    state.search.journey_date = document.getElementById("rail-date").value;
    state.search.quota = document.getElementById("rail-quota").value;
    state.search.class_code = document.getElementById("rail-cls").value;
    await loadTrains();
  });

  document.querySelectorAll(".pick-class-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const trainNo = btn.dataset.train;
      const cls = btn.dataset.class;
      state.selectedTrain = state.trains.find((x) => x.train_no === trainNo);
      state.selectedClass = cls;
      state.selectedSeats = [];
      await openSeatMap();
    });
  });
}

async function loadTrains() {
  try {
    const res = await api.searchTrains(state.search);
    state.trains = res.trains || [];
    if (res.coa_telemetry) onTelemetryCb(res.coa_telemetry);
    renderStepper();
    renderStep1();
  } catch (err) {
    onErrorCb(err.message);
  }
}

/* ---------------- STEP 2: INTERACTIVE COACH SEAT-MAP ---------------- */
async function openSeatMap() {
  try {
    const res = await api.getSeatMap(
      state.selectedTrain.train_no,
      state.search.journey_date,
      state.selectedClass
    );
    state.seatMap = res;
    state.activeCoach = res.coaches[0]?.coach || null;
    state.step = 2;
    if (res.coa_telemetry) onTelemetryCb(res.coa_telemetry);
    await refreshQuotePreview();
    renderStepper();
    renderStep2();
  } catch (err) {
    onErrorCb(err.message);
  }
}

async function refreshQuotePreview() {
  const paxCount = Math.max(1, state.selectedSeats.length || 1);
  try {
    state.quote = await api.quoteFare({
      train_no: state.selectedTrain.train_no,
      class_code: state.selectedClass,
      quota: state.search.quota,
      passengers_count: paxCount,
      insurance_opted: state.insuranceOpted,
    });
  } catch {
    state.quote = null;
  }
}

function renderStep2() {
  const stage = document.getElementById("portal-stage");
  const sm = state.seatMap;
  const coachObj = sm.coaches.find((c) => c.coach === state.activeCoach) || sm.coaches[0];
  const berths = coachObj ? coachObj.berths : [];
  const baySize = state.selectedClass === "2A" ? 6 : state.selectedClass === "1A" ? 4 : state.selectedClass === "CC" ? 5 : state.selectedClass === "EC" ? 4 : 8;

  const bays = [];
  for (let i = 0; i < berths.length; i += baySize) {
    bays.push(berths.slice(i, i + baySize));
  }

  const isSelected = (coach, bno) =>
    state.selectedSeats.some((s) => s.coach === coach && s.berth_no === bno);

  const selectedBadges = state.selectedSeats.length
    ? state.selectedSeats
        .map((s) => `<span class="badge-pill mono">${s.coach}-${s.berth_no} (${s.berth_type})</span>`)
        .join("")
    : `<span class="section-sub">Click up to 6 green/white available berths below</span>`;

  stage.innerHTML = `
    <section class="glass-panel section-card">
      <div class="section-header">
        <div>
          <h2>${sm.train_no} · ${sm.train_name} (${state.selectedClass})</h2>
          <span class="section-sub">Journey Date: ${sm.journey_date} · Quota: ${state.search.quota} · Spatial-locality seat-map cached in L1/L2</span>
        </div>
        <button id="btn-back-search" class="btn-secondary">&larr; Back to Trains</button>
      </div>

      <div class="coach-tabs">
        ${sm.coaches
          .map(
            (c) => `
          <button class="nav-tab coach-tab-btn ${c.coach === coachObj.coach ? "active" : ""}" data-coach="${c.coach}">
            Coach ${c.coach} <span class="mono" style="opacity:0.85;">(${c.available_count}/${c.total_count})</span>
          </button>`
          )
          .join("")}
      </div>

      <div style="display:flex; flex-wrap:wrap; gap:12px; align-items:center; margin-bottom:12px; font-size:0.78rem; font-weight:700;">
        <span class="badge-pill">□ Available</span>
        <span class="badge-pill" style="background:var(--mocha); color:#fff;">■ Selected</span>
        <span class="badge-pill" style="opacity:0.6;">▤ Booked</span>
        <span class="badge-pill" style="background:var(--warn-bg); color:var(--warn-color);">◷ Held</span>
      </div>

      <div class="coach-shell">
        <div class="coach-bays">
          ${bays
            .map(
              (bay, idx) => `
            <div class="bay-card">
              <div class="bay-title">Bay ${idx + 1} · Coach ${coachObj.coach}</div>
              <div class="berth-grid">
                ${bay
                  .map((b) => {
                    const sel = isSelected(b.coach, b.berth_no);
                    const cls = sel ? "SELECTED" : b.status;
                    return `
                      <button class="berth-btn ${cls}" data-coach="${b.coach}" data-bno="${b.berth_no}" data-btype="${b.berth_type}" ${b.status !== "AVAILABLE" && !sel ? "disabled" : ""}>
                        <span>#${b.berth_no}</span>
                        <span style="font-size:0.66rem; opacity:0.86;">${b.berth_type}</span>
                      </button>`;
                  })
                  .join("")}
              </div>
            </div>`
            )
            .join("")}
        </div>
      </div>

      <div class="glass-subcard" style="margin-top:16px; padding:14px 18px; display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:12px;">
        <div>
          <div style="font-size:0.76rem; font-weight:800; color:var(--mocha); text-transform:uppercase; margin-bottom:6px;">
            Selected Berths (${state.selectedSeats.length}/6)
          </div>
          <div style="display:flex; flex-wrap:wrap; gap:6px;">${selectedBadges}</div>
        </div>
        <div style="display:flex; align-items:center; gap:14px;">
          <div style="text-align:right;">
            <div style="font-size:0.74rem; color:var(--mocha); font-weight:700;">Estimated Total (${Math.max(1, state.selectedSeats.length)} pax)</div>
            <div id="seat-quote-total" class="mono" style="font-size:1.25rem; font-weight:800;">${state.quote ? money(state.quote.total_payable) : "--"}</div>
          </div>
          <button id="btn-lock-seats" class="btn-primary" ${state.selectedSeats.length === 0 ? "disabled" : ""}>
            Lock Berths &amp; Continue &rarr;
          </button>
        </div>
      </div>
    </section>
  `;

  document.getElementById("btn-back-search").addEventListener("click", () => {
    state.step = 1;
    renderStepper();
    renderStep1();
  });

  document.querySelectorAll(".coach-tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeCoach = btn.dataset.coach;
      renderStep2();
    });
  });

  document.querySelectorAll(".berth-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const coach = btn.dataset.coach;
      const bno = Number(btn.dataset.bno);
      const btype = btn.dataset.btype;
      const idx = state.selectedSeats.findIndex((s) => s.coach === coach && s.berth_no === bno);
      if (idx >= 0) {
        state.selectedSeats.splice(idx, 1);
      } else {
        if (state.selectedSeats.length >= 6) {
          onErrorCb("Maximum 6 passengers allowed per IRCTC PNR booking.");
          return;
        }
        state.selectedSeats.push({ coach, berth_no: bno, berth_type: btype });
      }
      await refreshQuotePreview();
      renderStep2();
    });
  });

  document.getElementById("btn-lock-seats").addEventListener("click", async () => {
    if (!state.selectedSeats.length) return;
    try {
      const res = await api.holdSeats({
        train_no: state.selectedTrain.train_no,
        journey_date: state.search.journey_date,
        class_code: state.selectedClass,
        seats: state.selectedSeats.map((s) => ({ coach: s.coach, berth_no: s.berth_no })),
      });
      state.hold = res;
      if (res.coa_telemetry) onTelemetryCb(res.coa_telemetry);
      state.passengers = state.selectedSeats.map((s, i) => ({
        name: state.passengers[i]?.name || "",
        age: state.passengers[i]?.age || "",
        gender: state.passengers[i]?.gender || "M",
        berth_pref: s.berth_type,
        meal_pref: state.selectedTrain.has_pantry ? "Veg Meal" : "None",
        seat: s,
      }));
      await refreshQuotePreview();
      state.step = 3;
      renderStepper();
      renderStep3();
      startHoldTimer();
    } catch (err) {
      onErrorCb(err.message);
      await openSeatMap();
    }
  });
}

/* ---------------- STEP 3: PASSENGER MANIFEST ---------------- */
function renderFareSummaryCard() {
  const q = state.quote;
  if (!q) return "";
  return `
    <div class="glass-panel section-card" style="position:sticky; top:16px;">
      <div class="section-header">
        <div>
          <h3>Fare &amp; Tax Summary</h3>
          <span class="section-sub">${state.selectedTrain.train_no} · ${state.selectedClass} · ${state.search.quota}</span>
        </div>
        <span class="badge-pill mono">Lock <span id="hold-countdown">05:00</span></span>
      </div>
      <div class="table-wrap" style="margin-bottom:12px;">
        <table class="glass-table">
          <tbody>
            <tr><td>Ticket Base Fare (${q.passengers_count} pax)</td><td class="mono" style="text-align:right;">${money(q.base_fare_total)}</td></tr>
            <tr><td>Tatkal Surcharge</td><td class="mono" style="text-align:right;">${money(q.tatkal_surcharge)}</td></tr>
            <tr><td>GST (${q.gst_amount > 0 ? "5%" : "0%"})</td><td class="mono" style="text-align:right;">${money(q.gst_amount)}</td></tr>
            <tr><td>IRCTC Convenience Fee</td><td class="mono" style="text-align:right;">${money(q.convenience_fee)}</td></tr>
            <tr><td>Travel Insurance</td><td class="mono" style="text-align:right;">${money(q.insurance_fee)}</td></tr>
            <tr><th>Total Payable</th><th class="mono" style="text-align:right; font-size:1rem;">${money(q.total_payable)}</th></tr>
          </tbody>
        </table>
      </div>
      <div class="glass-subcard" style="padding:10px 12px; font-size:0.75rem;">
        <div><strong>IEEE 754 FP32 Ledger:</strong> <span class="mono">${q.fp32_hex}</span></div>
        <div>Rounding Drift: <span class="mono">₹${q.rounding_drift_inr.toExponential(3)}</span> · ALU: <span class="mono">${q.alu_cycles} cyc</span></div>
      </div>
    </div>`;
}

function renderStep3() {
  const stage = document.getElementById("portal-stage");
  stage.innerHTML = `
    <div class="checkout-grid">
      <section class="glass-panel section-card">
        <div class="section-header">
          <div>
            <h2>Passenger Details &amp; Contact</h2>
            <span class="section-sub">Berths locked atomically in SQLite WAL inventory</span>
          </div>
          <div style="display:flex; gap:8px;">
            <button id="btn-autofill-pax" class="btn-secondary">Auto-Fill Sample</button>
            <button id="btn-back-seats" class="btn-secondary">&larr; Release &amp; Change Berths</button>
          </div>
        </div>

        ${state.passengers
          .map(
            (p, idx) => `
          <div class="glass-subcard" style="padding:14px; margin-bottom:12px;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
              <strong>Passenger ${idx + 1}</strong>
              <span class="badge-pill mono">Locked: ${p.seat.coach}-${p.seat.berth_no} (${p.seat.berth_type})</span>
            </div>
            <div class="config-grid">
              <div class="field"><label>Full Name</label><input class="pax-name" data-idx="${idx}" type="text" placeholder="e.g. Aarav Sharma" value="${p.name}" /></div>
              <div class="field"><label>Age</label><input class="pax-age" data-idx="${idx}" type="number" min="1" max="120" placeholder="28" value="${p.age}" /></div>
              <div class="field"><label>Gender</label>
                <select class="pax-gender" data-idx="${idx}">
                  <option value="M" ${p.gender === "M" ? "selected" : ""}>Male</option>
                  <option value="F" ${p.gender === "F" ? "selected" : ""}>Female</option>
                  <option value="T" ${p.gender === "T" ? "selected" : ""}>Transgender</option>
                </select>
              </div>
              <div class="field"><label>Meal Choice</label>
                <select class="pax-meal" data-idx="${idx}">
                  <option value="Veg Meal" ${p.meal_pref === "Veg Meal" ? "selected" : ""}>Veg Meal</option>
                  <option value="Non-Veg Meal" ${p.meal_pref === "Non-Veg Meal" ? "selected" : ""}>Non-Veg Meal</option>
                  <option value="None" ${p.meal_pref === "None" ? "selected" : ""}>No Meal</option>
                </select>
              </div>
            </div>
          </div>`
          )
          .join("")}

        <div class="glass-subcard" style="padding:14px; margin-bottom:14px;">
          <strong style="display:block; margin-bottom:10px;">Ticket Delivery &amp; Insurance</strong>
          <div class="config-grid">
            <div class="field"><label for="pax-email">E-Ticket Email</label><input id="pax-email" type="email" value="${state.contactEmail}" /></div>
            <div class="field"><label for="pax-phone">Mobile Number</label><input id="pax-phone" type="tel" value="${state.contactPhone}" /></div>
            <div class="field" style="justify-content:center;">
              <label style="display:flex; align-items:center; gap:8px; text-transform:none; font-size:0.84rem; cursor:pointer;">
                <input id="pax-insurance" type="checkbox" ${state.insuranceOpted ? "checked" : ""} style="width:auto;" />
                Opt Travel Insurance (₹0.45/pax)
              </label>
            </div>
          </div>
        </div>

        <div style="display:flex; justify-content:flex-end;">
          <button id="btn-to-payment" class="btn-primary">Proceed to Payment Portal &rarr;</button>
        </div>
      </section>

      <div>${renderFareSummaryCard()}</div>
    </div>
  `;

  startHoldTimer();

  const syncPaxInputs = () => {
    document.querySelectorAll(".pax-name").forEach((el) => (state.passengers[el.dataset.idx].name = el.value));
    document.querySelectorAll(".pax-age").forEach((el) => (state.passengers[el.dataset.idx].age = el.value));
    document.querySelectorAll(".pax-gender").forEach((el) => (state.passengers[el.dataset.idx].gender = el.value));
    document.querySelectorAll(".pax-meal").forEach((el) => (state.passengers[el.dataset.idx].meal_pref = el.value));
    state.contactEmail = document.getElementById("pax-email").value;
    state.contactPhone = document.getElementById("pax-phone").value;
  };

  document.getElementById("btn-autofill-pax").addEventListener("click", () => {
    const sampleNames = ["Aarav Sharma", "Ananya Rao", "Rohan Kulkarni", "Meera Nair", "Vikram Joshi", "Kavya Iyer"];
    state.passengers.forEach((p, i) => {
      p.name = sampleNames[i % sampleNames.length];
      p.age = 24 + i * 3;
      p.gender = i % 2 === 0 ? "M" : "F";
    });
    renderStep3();
  });

  document.getElementById("pax-insurance").addEventListener("change", async (e) => {
    syncPaxInputs();
    state.insuranceOpted = e.target.checked;
    await refreshQuotePreview();
    renderStep3();
  });

  document.getElementById("btn-back-seats").addEventListener("click", async () => {
    await releaseCurrentHoldIfAny();
    await openSeatMap();
  });

  document.getElementById("btn-to-payment").addEventListener("click", () => {
    syncPaxInputs();
    for (let i = 0; i < state.passengers.length; i++) {
      const p = state.passengers[i];
      if (!p.name.trim() || !p.age || Number(p.age) < 1 || Number(p.age) > 120) {
        onErrorCb(`Please enter a valid name and age (1–120) for Passenger ${i + 1}.`);
        return;
      }
    }
    state.step = 4;
    renderStepper();
    renderStep4();
  });
}

/* ---------------- STEP 4: PAYMENT PORTAL ---------------- */
function renderStep4() {
  const stage = document.getElementById("portal-stage");
  const m = state.paymentMethod;

  let methodBody = "";
  if (m === "UPI") {
    methodBody = `
      <div style="display:grid; grid-template-columns:1.3fr 0.9fr; gap:14px; align-items:center;">
        <div>
          <div class="field" style="margin-bottom:10px;">
            <label for="pay-upi-id">Enter UPI ID / VPA</label>
            <input id="pay-upi-id" type="text" placeholder="username@okaxis" value="ruthwin@okaxis" />
          </div>
          <div style="display:flex; flex-wrap:wrap; gap:6px;">
            <button class="btn-secondary upi-quick" data-vpa="ruthwin@okaxis">@okaxis</button>
            <button class="btn-secondary upi-quick" data-vpa="passenger@ybl">@ybl</button>
            <button class="btn-secondary upi-quick" data-vpa="railuser@oksbi">@oksbi</button>
          </div>
        </div>
        <div class="glass-subcard" style="padding:12px; text-align:center;">
          <svg viewBox="0 0 100 100" width="96" height="96" aria-label="Dynamic Payment QR">
            <rect width="100" height="100" rx="8" fill="#FFF"/>
            <rect x="8" y="8" width="26" height="26" fill="#261810"/><rect x="13" y="13" width="16" height="16" fill="#FFF"/><rect x="17" y="17" width="8" height="8" fill="#6F4E37"/>
            <rect x="66" y="8" width="26" height="26" fill="#261810"/><rect x="71" y="13" width="16" height="16" fill="#FFF"/><rect x="75" y="17" width="8" height="8" fill="#6F4E37"/>
            <rect x="8" y="66" width="26" height="26" fill="#261810"/><rect x="13" y="71" width="16" height="16" fill="#FFF"/><rect x="17" y="75" width="8" height="8" fill="#6F4E37"/>
            <rect x="42" y="14" width="14" height="14" fill="#6F4E37"/><rect x="42" y="38" width="16" height="16" fill="#261810"/>
            <rect x="66" y="44" width="22" height="12" fill="#6F4E37"/><rect x="44" y="66" width="14" height="24" fill="#261810"/>
            <rect x="68" y="68" width="22" height="22" fill="#7A639E"/>
          </svg>
          <div style="font-size:0.72rem; font-weight:800; color:var(--mocha); margin-top:4px;">Scan UPI QR</div>
        </div>
      </div>`;
  } else if (m === "CARD") {
    methodBody = `
      <div class="config-grid">
        <div class="field" style="grid-column:span 2;"><label for="pay-card-num">Card Number</label><input id="pay-card-num" type="text" placeholder="4532 1200 8899 4242" value="4532 1200 8899 4242" /></div>
        <div class="field"><label for="pay-card-exp">Expiry (MM/YY)</label><input id="pay-card-exp" type="text" placeholder="08/29" value="08/29" /></div>
        <div class="field"><label for="pay-card-cvv">CVV</label><input id="pay-card-cvv" type="password" placeholder="123" value="424" /></div>
      </div>`;
  } else if (m === "NETBANKING") {
    const banks = ["SBI", "HDFC", "ICICI", "AXIS", "KOTAK"];
    methodBody = `
      <div class="bank-grid">
        ${banks.map((b) => `<button class="bank-card ${state.selectedBank === b ? "active" : ""}" data-bank="${b}">${b}</button>`).join("")}
      </div>`;
  } else {
    methodBody = `
      <div class="field">
        <label for="pay-wallet-id">IRCTC Rail eWallet Account</label>
        <input id="pay-wallet-id" type="text" value="IRCTC-WALLET-9012" />
      </div>
      <p class="section-sub" style="margin-top:8px;">Available Simulated Balance: <strong class="mono">₹25,000.00</strong></p>`;
  }

  stage.innerHTML = `
    <div class="checkout-grid">
      <section class="glass-panel section-card">
        <div class="section-header">
          <div>
            <h2>BharatRail Secure Payment Gateway</h2>
            <span class="section-sub">256-bit TLS · Atomic PNR issuance &amp; DMA NVMe ledger persistence</span>
          </div>
          <button id="btn-back-pax" class="btn-secondary">&larr; Back to Passengers</button>
        </div>

        <div class="pay-method-tabs">
          <button class="pay-tab-btn ${m === "UPI" ? "active" : ""}" data-method="UPI">UPI / QR</button>
          <button class="pay-tab-btn ${m === "CARD" ? "active" : ""}" data-method="CARD">Credit / Debit Card</button>
          <button class="pay-tab-btn ${m === "NETBANKING" ? "active" : ""}" data-method="NETBANKING">Net Banking</button>
          <button class="pay-tab-btn ${m === "EWALLET" ? "active" : ""}" data-method="EWALLET">Rail eWallet</button>
        </div>

        <div class="glass-subcard" style="padding:16px; margin-bottom:14px;">${methodBody}</div>

        <label style="display:flex; align-items:center; gap:8px; font-size:0.8rem; font-weight:700; color:var(--miss-color); margin-bottom:14px; cursor:pointer;">
          <input id="pay-sim-fail" type="checkbox" />
          Simulate Bank Timeout (verify failed payment keeps seat hold intact for retry)
        </label>

        <div id="pay-progress-box" style="display:none; margin-bottom:12px;" class="glass-subcard"></div>

        <div style="display:flex; justify-content:flex-end;">
          <button id="btn-pay-now" class="btn-primary" style="font-size:0.95rem; padding:12px 24px;">
            Pay ${money(state.quote?.total_payable)} Securely
          </button>
        </div>
      </section>

      <div>${renderFareSummaryCard()}</div>
    </div>
  `;

  startHoldTimer();

  document.querySelectorAll(".pay-tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.paymentMethod = btn.dataset.method;
      renderStep4();
    });
  });

  document.querySelectorAll(".upi-quick").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("pay-upi-id").value = btn.dataset.vpa;
    });
  });

  document.querySelectorAll(".bank-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedBank = btn.dataset.bank;
      renderStep4();
    });
  });

  document.getElementById("btn-back-pax").addEventListener("click", () => {
    state.step = 3;
    renderStepper();
    renderStep3();
  });

  document.getElementById("btn-pay-now").addEventListener("click", executePayment);
}

async function executePayment() {
  const btn = document.getElementById("btn-pay-now");
  const prog = document.getElementById("pay-progress-box");
  btn.disabled = true;
  prog.style.display = "block";
  prog.style.padding = "12px 14px";
  prog.innerHTML = `<strong class="mono">Authorizing ${state.paymentMethod} → Computing IEEE 754 Ledger → Issuing PNR via DMA Burst...</strong>`;

  let paymentDetails = {};
  if (state.paymentMethod === "UPI") {
    paymentDetails = { upi_id: document.getElementById("pay-upi-id").value };
  } else if (state.paymentMethod === "CARD") {
    paymentDetails = {
      card_number: document.getElementById("pay-card-num").value,
      expiry: document.getElementById("pay-card-exp").value,
      cvv: document.getElementById("pay-card-cvv").value,
    };
  } else if (state.paymentMethod === "NETBANKING") {
    paymentDetails = { bank_code: state.selectedBank };
  } else {
    paymentDetails = { wallet_id: document.getElementById("pay-wallet-id").value };
  }

  const simFail = document.getElementById("pay-sim-fail").checked;

  try {
    await new Promise((r) => setTimeout(r, 450));
    const ticket = await api.bookAndPay({
      hold_token: state.hold.hold_token,
      train_no: state.selectedTrain.train_no,
      journey_date: state.search.journey_date,
      class_code: state.selectedClass,
      quota: state.search.quota,
      passengers: state.passengers.map((p) => ({
        name: p.name,
        age: Number(p.age),
        gender: p.gender,
        berth_pref: p.berth_pref,
        meal_pref: p.meal_pref,
      })),
      contact_email: state.contactEmail,
      contact_phone: state.contactPhone,
      payment_method: state.paymentMethod,
      payment_details: paymentDetails,
      insurance_opted: state.insuranceOpted,
      simulate_gateway_failure: simFail,
    });
    stopHoldTimer();
    state.hold = null;
    state.confirmedTicket = ticket;
    if (ticket.coa_telemetry) onTelemetryCb(ticket.coa_telemetry);
    state.step = 5;
    renderStepper();
    renderStep5();
  } catch (err) {
    prog.style.display = "none";
    btn.disabled = false;
    onErrorCb(err.message);
  }
}

/* ---------------- STEP 5 & E-TICKET (ERS) RENDERER ---------------- */
export function buildETicketHtml(ticketData, allowActions = true) {
  const b = ticketData.booking;
  const pax = ticketData.passengers || [];
  const pays = ticketData.payments || [];
  const statusPill = b.status === "CONFIRMED" ? "pill-hit" : b.status === "PARTIAL_CANCELLED" ? "pill-warn" : "pill-miss";

  return `
    <div class="eticket-card">
      <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:12px; border-bottom:1px solid rgba(111,78,55,0.2); padding-bottom:12px; margin-bottom:14px;">
        <div>
          <div style="font-size:0.74rem; font-weight:800; color:var(--mocha); text-transform:uppercase;">Electronic Reservation Slip (ERS)</div>
          <div style="font-size:1.3rem; font-weight:800;" class="mono">PNR: ${b.pnr}</div>
        </div>
        <div style="display:flex; gap:8px; align-items:center;">
          <span class="${statusPill}" style="font-size:0.84rem; padding:5px 12px;">${b.status}</span>
          ${allowActions ? `<button class="btn-secondary no-print" onclick="window.print()">Print E-Ticket</button>` : ""}
        </div>
      </div>

      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px; margin-bottom:16px;">
        <div class="glass-subcard" style="padding:10px 12px;">
          <div class="kpi-label">Train</div>
          <div><strong>${b.train_no} · ${b.train_name}</strong></div>
          <div class="section-sub">${b.class_code} · ${b.quota}</div>
        </div>
        <div class="glass-subcard" style="padding:10px 12px;">
          <div class="kpi-label">Journey</div>
          <div><strong>${b.source_code} (${b.departure_time}) &rarr; ${b.dest_code} (${b.arrival_time})</strong></div>
          <div class="section-sub">Date: ${b.journey_date}</div>
        </div>
        <div class="glass-subcard" style="padding:10px 12px;">
          <div class="kpi-label">Payment &amp; IEEE 754 Ledger</div>
          <div><strong class="mono">${money(b.total_paid)}</strong> ${b.refund_amount > 0 ? `<span class="pill-hit">Refund: ${money(b.refund_amount)}</span>` : ""}</div>
          <div class="section-sub mono">FP32: ${b.fp32_hex}</div>
        </div>
      </div>

      <h4 style="margin:0 0 8px;">Passenger Manifest</h4>
      <div class="table-wrap" style="margin-bottom:14px;">
        <table class="glass-table">
          <thead><tr><th>#</th><th>Name</th><th>Age/Sex</th><th>Coach</th><th>Berth</th><th>Meal</th><th>Status</th></tr></thead>
          <tbody>
            ${pax
              .map(
                (p, i) => `
              <tr>
                <td class="mono">${i + 1}</td>
                <td><strong>${p.passenger_name}</strong></td>
                <td class="mono">${p.age} / ${p.gender}</td>
                <td class="mono">${p.coach}</td>
                <td class="mono">${p.berth_no} (${p.berth_type})</td>
                <td>${p.meal_pref}</td>
                <td><span class="${p.booking_status === "CNF" ? "pill-hit" : "pill-miss"}">${p.booking_status}</span></td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>

      <h4 style="margin:0 0 8px;">Transaction Audit Log</h4>
      <div class="table-wrap">
        <table class="glass-table">
          <thead><tr><th>Tx ID</th><th>Type</th><th>Method</th><th>Instrument</th><th>Gateway Ref</th><th>Amount</th><th>Status</th></tr></thead>
          <tbody>
            ${pays
              .map(
                (tx) => `
              <tr>
                <td class="mono">${tx.tx_id}</td>
                <td>${tx.tx_type}</td>
                <td>${tx.method}</td>
                <td class="mono">${tx.masked_instrument}</td>
                <td class="mono">${tx.gateway_ref}</td>
                <td class="mono">${money(tx.amount)}</td>
                <td><span class="pill-hit">${tx.status}</span></td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

function renderStep5() {
  const stage = document.getElementById("portal-stage");
  stage.innerHTML = `
    <section class="glass-panel section-card">
      ${buildETicketHtml(state.confirmedTicket, true)}
      <div style="display:flex; flex-wrap:wrap; justify-content:space-between; gap:10px; margin-top:16px;" class="no-print">
        <button id="btn-book-another" class="btn-primary">Book Another Ticket</button>
        <button id="btn-goto-pnr" class="btn-secondary">Manage / Cancel in My Bookings</button>
      </div>
    </section>`;

  document.getElementById("btn-book-another").addEventListener("click", async () => {
    state.step = 1;
    state.selectedSeats = [];
    await loadTrains();
  });

  document.getElementById("btn-goto-pnr").addEventListener("click", () => {
    document.querySelector('.nav-tab[data-tab="bookings"]').click();
    loadPnrDetail(state.confirmedTicket.booking.pnr);
  });
}

/* ---------------- MY BOOKINGS & PNR MANAGEMENT ---------------- */
export async function loadBookingsList() {
  try {
    const data = await api.listBookings();
    const rows = data.bookings || [];
    const box = document.getElementById("bookings-list-box");
    if (!rows.length) {
      box.innerHTML = `<p class="section-sub">No tickets booked yet. Book a train in the "Book Tickets" tab to see persistent SQLite PNRs here.</p>`;
      return;
    }
    box.innerHTML = `
      <div class="table-wrap">
        <table class="glass-table">
          <thead><tr><th>PNR</th><th>Train</th><th>Route</th><th>Date</th><th>Class / Quota</th><th>Pax</th><th>Paid</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${rows
              .map(
                (r) => `
              <tr>
                <td class="mono"><strong>${r.pnr}</strong></td>
                <td>${r.train_no} · ${r.train_name}</td>
                <td class="mono">${r.source_code} &rarr; ${r.dest_code}</td>
                <td class="mono">${r.journey_date}</td>
                <td class="mono">${r.class_code} / ${r.quota}</td>
                <td class="mono">${r.active_pax}/${r.total_pax}</td>
                <td class="mono">${money(r.total_paid)}</td>
                <td><span class="${r.status === "CONFIRMED" ? "pill-hit" : r.status === "PARTIAL_CANCELLED" ? "pill-warn" : "pill-miss"}">${r.status}</span></td>
                <td><button class="btn-secondary view-pnr-btn" data-pnr="${r.pnr}">Inspect / Cancel</button></td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;

    box.querySelectorAll(".view-pnr-btn").forEach((b) => {
      b.addEventListener("click", () => loadPnrDetail(b.dataset.pnr));
    });
  } catch (err) {
    onErrorCb(err.message);
  }
}

export async function loadPnrDetail(pnr) {
  if (!pnr) return;
  try {
    const data = await api.getPnrStatus(pnr);
    if (data.coa_telemetry) onTelemetryCb(data.coa_telemetry);
    const activePax = (data.passengers || []).filter((p) => p.booking_status === "CNF");

    const cancelPanel = activePax.length
      ? `
      <div class="glass-subcard" style="padding:14px; margin-top:14px;">
        <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:10px;">
          <div>
            <strong>Cancel Ticket &amp; Process Instant Refund</strong>
            <div class="section-sub">Releases berths back to coach inventory &amp; computes IRCTC refund via IEEE 754 ALU</div>
          </div>
          <div style="display:flex; gap:8px; align-items:center;">
            <label style="font-size:0.78rem; font-weight:700;">Hours Prior:
              <input id="cancel-hrs-input" type="number" value="24" min="0" max="240" style="width:70px; padding:6px; border-radius:8px; border:1px solid rgba(111,78,55,0.28);" />
            </label>
            <button id="btn-cancel-full" class="btn-danger-soft" data-pnr="${data.booking.pnr}">Cancel All Active (${activePax.length})</button>
          </div>
        </div>
      </div>`
      : "";

    document.getElementById("pnr-detail-box").innerHTML = `${buildETicketHtml(data, true)}${cancelPanel}`;

    const cancelBtn = document.getElementById("btn-cancel-full");
    if (cancelBtn) {
      cancelBtn.addEventListener("click", async () => {
        try {
          const hrs = Number(document.getElementById("cancel-hrs-input").value || 24);
          const res = await api.cancelBooking({ pnr: cancelBtn.dataset.pnr, hours_before_departure: hrs });
          if (res.coa_telemetry) onTelemetryCb(res.coa_telemetry);
          await loadPnrDetail(cancelBtn.dataset.pnr);
          await loadBookingsList();
        } catch (err) {
          onErrorCb(err.message);
        }
      });
    }
  } catch (err) {
    onErrorCb(err.message);
  }
}

export async function initRailPortal({ onError, onTelemetry }) {
  onErrorCb = onError;
  onTelemetryCb = onTelemetry;

  try {
    const stData = await api.getStations();
    state.stations = stData.stations || [];
  } catch (err) {
    onErrorCb(err.message);
  }

  await loadTrains();
  await loadBookingsList();

  document.getElementById("btn-pnr-lookup").addEventListener("click", () => {
    const pnr = document.getElementById("pnr-search-input").value.trim();
    if (!pnr) return onErrorCb("Enter a 10-digit PNR number.");
    loadPnrDetail(pnr);
  });

  document.getElementById("btn-refresh-bookings").addEventListener("click", loadBookingsList);
}
