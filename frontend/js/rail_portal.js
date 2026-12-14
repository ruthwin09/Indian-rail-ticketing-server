import { api } from "./api.js";
import { animateOperation } from "./motion.js";

const STEPS = [
  { id: 1, label: "1. Search Trains" },
  { id: 2, label: "2. Pick Seats" },
  { id: 3, label: "3. Passengers & Pay" },
  { id: 4, label: "4. E-Ticket (PNR)" },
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
  selectedSeats: [],
  hold: null,
  holdTimerId: null,
  passengers: [],
  contactEmail: "passenger@railmitra.in",
  contactPhone: "9876543210",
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
    el.textContent = `${String(Math.floor(secs / 60)).padStart(2, "0")}:${String(secs % 60).padStart(2, "0")}`;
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
      // ignore if expired
    }
    state.hold = null;
  }
}

/* ---------------- STEP 1: SEARCH TRAINS ---------------- */
function renderStep1() {
  const stage = document.getElementById("portal-stage");
  const stOpts = (selected) =>
    `<option value="ALL" ${selected === "ALL" ? "selected" : ""}>All Stations</option>` +
    state.stations
      .map((s) => `<option value="${s.code}" ${selected === s.code ? "selected" : ""}>${s.city} (${s.code})</option>`)
      .join("");

  const trainCardsHtml = state.trains.length
    ? state.trains
        .map(
          (t) => `
      <div class="glass-panel train-card">
        <div class="train-card-top">
          <div>
            <span class="badge-pill mono">${t.train_no}</span>
            <strong style="font-size:1.04rem; margin-left:8px;">${t.name}</strong>
          </div>
          <span class="badge-pill">${t.train_type} · ${t.duration_label}</span>
        </div>
        <div class="train-schedule-row">
          <div class="time-block">
            <strong>${t.departure_time}</strong>
            <span>${t.source_name} (${t.source_code})</span>
          </div>
          <div class="duration-line">${t.distance_km} km</div>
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
                ${c.available_seats > 0 ? `Available: ${c.available_seats}` : "Full"}
              </div>
            </button>`
            )
            .join("")}
        </div>
      </div>`
        )
        .join("")
    : `<div class="glass-panel section-card"><p class="section-sub">No trains found for that route. Try "All Stations".</p></div>`;

  stage.innerHTML = `
    <section class="glass-panel section-card">
      <div class="section-header">
        <div>
          <h2>Find &amp; Book Trains</h2>
          <span class="section-sub">Pick origin, destination, date, and quota — then tap any available class to pick seats</span>
        </div>
        <span class="badge-pill">${state.trains.length} Trains</span>
      </div>
      <div class="search-bar-grid">
        <div class="field"><label for="rail-src">From</label><select id="rail-src">${stOpts(state.search.source_code)}</select></div>
        <button id="btn-swap-stations" class="swap-btn" title="Swap Stations">⇄</button>
        <div class="field"><label for="rail-dst">To</label><select id="rail-dst">${stOpts(state.search.dest_code)}</select></div>
        <div class="field"><label for="rail-date">Date</label><input id="rail-date" type="date" value="${state.search.journey_date}" /></div>
        <div class="field"><label for="rail-quota">Quota</label>
          <select id="rail-quota">
            <option value="GENERAL" ${state.search.quota === "GENERAL" ? "selected" : ""}>General</option>
            <option value="TATKAL" ${state.search.quota === "TATKAL" ? "selected" : ""}>Tatkal</option>
            <option value="LADIES" ${state.search.quota === "LADIES" ? "selected" : ""}>Ladies</option>
            <option value="SENIOR_CITIZEN" ${state.search.quota === "SENIOR_CITIZEN" ? "selected" : ""}>Senior Citizen</option>
          </select>
        </div>
        <div class="field"><label for="rail-cls">Class</label>
          <select id="rail-cls">
            <option value="ALL" ${state.search.class_code === "ALL" ? "selected" : ""}>All</option>
            <option value="1A" ${state.search.class_code === "1A" ? "selected" : ""}>1A</option>
            <option value="2A" ${state.search.class_code === "2A" ? "selected" : ""}>2A</option>
            <option value="3A" ${state.search.class_code === "3A" ? "selected" : ""}>3A</option>
            <option value="SL" ${state.search.class_code === "SL" ? "selected" : ""}>SL</option>
            <option value="CC" ${state.search.class_code === "CC" ? "selected" : ""}>CC</option>
            <option value="EC" ${state.search.class_code === "EC" ? "selected" : ""}>EC</option>
          </select>
        </div>
        <button id="btn-search-trains" class="btn-primary" style="height:38px;">Search</button>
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
      state.selectedTrain = state.trains.find((x) => x.train_no === btn.dataset.train);
      state.selectedClass = btn.dataset.class;
      state.selectedSeats = [];
      await openSeatMap();
    });
  });
}

async function loadTrains() {
  const finish = animateOperation("Searching train services", ["Query timetable", "Read available trains", "Update results"]);
  try {
    const res = await api.searchTrains(state.search);
    finish(true, "Train search results received.");
    state.trains = res.trains || [];
    if (res.coa_telemetry) onTelemetryCb(res.coa_telemetry);
    renderStepper();
    renderStep1();
  } catch (err) {
    finish(false, "Train search failed.");
    onErrorCb(err.message);
  }
}

/* ---------------- STEP 2: PICK SEATS ---------------- */
async function openSeatMap() {
  const finish = animateOperation("Opening coach seat map", ["Request berth inventory", "Check seat availability", "Display coach layout"]);
  try {
    const res = await api.getSeatMap(
      state.selectedTrain.train_no,
      state.search.journey_date,
      state.selectedClass
    );
    finish(true, "Seat availability confirmed.");
    state.seatMap = res;
    state.activeCoach = res.coaches[0]?.coach || null;
    state.step = 2;
    if (res.coa_telemetry) onTelemetryCb(res.coa_telemetry);
    await refreshQuotePreview();
    renderStepper();
    renderStep2();
  } catch (err) {
    finish(false, "Could not load seat map.");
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
      insurance_opted: true,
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
    ? state.selectedSeats.map((s) => `<span class="badge-pill mono">${s.coach}-${s.berth_no} (${s.berth_type})</span>`).join("")
    : `<span class="section-sub">Tap 1–6 available berths below</span>`;

  stage.innerHTML = `
    <section class="glass-panel section-card">
      <div class="section-header">
        <div>
          <h2>${sm.train_no} · ${sm.train_name} (${state.selectedClass})</h2>
          <span class="section-sub">Date: ${sm.journey_date} · Quota: ${state.search.quota}</span>
        </div>
        <button id="btn-back-search" class="btn-secondary">&larr; Back</button>
      </div>

      <div class="coach-tabs">
        ${sm.coaches
          .map(
            (c) => `
          <button class="nav-tab coach-tab-btn ${c.coach === coachObj.coach ? "active" : ""}" data-coach="${c.coach}">
            Coach ${c.coach} (${c.available_count} free)
          </button>`
          )
          .join("")}
      </div>

      <div class="coach-shell">
        <div class="coach-bays">
          ${bays
            .map(
              (bay, idx) => `
            <div class="bay-card">
              <div class="bay-title">Bay ${idx + 1}</div>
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
        <div style="display:flex; flex-wrap:wrap; gap:6px; align-items:center;">${selectedBadges}</div>
        <div style="display:flex; align-items:center; gap:14px;">
          <div style="text-align:right;">
            <div style="font-size:0.74rem; color:var(--mocha); font-weight:700;">Total (${Math.max(1, state.selectedSeats.length)} pax)</div>
            <div class="mono" style="font-size:1.25rem; font-weight:800;">${state.quote ? money(state.quote.total_payable) : "--"}</div>
          </div>
          <button id="btn-lock-seats" class="btn-primary" ${state.selectedSeats.length === 0 ? "disabled" : ""}>
            Continue to Pay &rarr;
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
          onErrorCb("Maximum 6 seats per booking.");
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
    const finish = animateOperation("Reserving selected berths", ["Submit seat selection", "Verify berth availability", "Create temporary seat hold"]);
    try {
      const res = await api.holdSeats({
        train_no: state.selectedTrain.train_no,
        journey_date: state.search.journey_date,
        class_code: state.selectedClass,
        seats: state.selectedSeats.map((s) => ({ coach: s.coach, berth_no: s.berth_no })),
      });
      finish(true, "Your seats are now held temporarily.");
      state.hold = res;
      if (res.coa_telemetry) onTelemetryCb(res.coa_telemetry);
      state.passengers = state.selectedSeats.map((s, i) => ({
        name: state.passengers[i]?.name || "",
        age: state.passengers[i]?.age || "",
        gender: state.passengers[i]?.gender || "M",
        berth_pref: s.berth_type,
        meal_pref: "None",
        seat: s,
      }));
      await refreshQuotePreview();
      state.step = 3;
      renderStepper();
      renderStep3Checkout();
      startHoldTimer();
    } catch (err) {
      finish(false, "Seat hold failed.");
      onErrorCb(err.message);
      await openSeatMap();
    }
  });
}

/* ---------------- STEP 3: PAYMENT OPTIONS DASHBOARD & PASSENGERS ---------------- */
function renderStep3Checkout() {
  const stage = document.getElementById("portal-stage");
  const q = state.quote;
  const m = state.paymentMethod;

  const methodCards = [
    { id: "UPI", title: "UPI / QR Code", sub: "GPay · PhonePe · Paytm · BHIM" },
    { id: "CARD", title: "Credit / Debit Card", sub: "Visa · Mastercard · RuPay" },
    { id: "NETBANKING", title: "Net Banking", sub: "SBI · HDFC · ICICI · Axis · Kotak" },
    { id: "EWALLET", title: "RailMitra eWallet", sub: "Instant Balance: ₹25,000" },
  ];

  let payInputs = "";
  if (m === "UPI") {
    payInputs = `
      <div style="display:grid; grid-template-columns:1.3fr 0.8fr; gap:14px; align-items:center;">
        <div>
          <div class="field" style="margin-bottom:8px;">
            <label for="pay-upi-id">UPI ID / VPA</label>
            <input id="pay-upi-id" type="text" value="passenger@okaxis" />
          </div>
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button type="button" class="btn-secondary upi-quick" data-vpa="passenger@okaxis">@okaxis</button>
            <button type="button" class="btn-secondary upi-quick" data-vpa="railuser@ybl">@ybl</button>
            <button type="button" class="btn-secondary upi-quick" data-vpa="railmitra@oksbi">@oksbi</button>
          </div>
        </div>
        <div class="glass-subcard" style="padding:10px; text-align:center;">
          <svg viewBox="0 0 41 41" width="164" height="164" style="max-width:100%;height:auto" role="img" aria-label="Scannable demo QR, no payment link" shape-rendering="crispEdges"><rect width="41" height="41" fill="white"/><path fill="#111" d="M4 4h1v1h-1zM5 4h1v1h-1zM6 4h1v1h-1zM7 4h1v1h-1zM8 4h1v1h-1zM9 4h1v1h-1zM10 4h1v1h-1zM12 4h1v1h-1zM13 4h1v1h-1zM14 4h1v1h-1zM15 4h1v1h-1zM17 4h1v1h-1zM18 4h1v1h-1zM19 4h1v1h-1zM20 4h1v1h-1zM23 4h1v1h-1zM30 4h1v1h-1zM31 4h1v1h-1zM32 4h1v1h-1zM33 4h1v1h-1zM34 4h1v1h-1zM35 4h1v1h-1zM36 4h1v1h-1zM4 5h1v1h-1zM10 5h1v1h-1zM17 5h1v1h-1zM18 5h1v1h-1zM20 5h1v1h-1zM22 5h1v1h-1zM23 5h1v1h-1zM24 5h1v1h-1zM26 5h1v1h-1zM30 5h1v1h-1zM36 5h1v1h-1zM4 6h1v1h-1zM6 6h1v1h-1zM7 6h1v1h-1zM8 6h1v1h-1zM10 6h1v1h-1zM15 6h1v1h-1zM16 6h1v1h-1zM18 6h1v1h-1zM19 6h1v1h-1zM21 6h1v1h-1zM22 6h1v1h-1zM23 6h1v1h-1zM24 6h1v1h-1zM25 6h1v1h-1zM26 6h1v1h-1zM27 6h1v1h-1zM28 6h1v1h-1zM30 6h1v1h-1zM32 6h1v1h-1zM33 6h1v1h-1zM34 6h1v1h-1zM36 6h1v1h-1zM4 7h1v1h-1zM6 7h1v1h-1zM7 7h1v1h-1zM8 7h1v1h-1zM10 7h1v1h-1zM12 7h1v1h-1zM13 7h1v1h-1zM15 7h1v1h-1zM16 7h1v1h-1zM20 7h1v1h-1zM21 7h1v1h-1zM23 7h1v1h-1zM25 7h1v1h-1zM26 7h1v1h-1zM30 7h1v1h-1zM32 7h1v1h-1zM33 7h1v1h-1zM34 7h1v1h-1zM36 7h1v1h-1zM4 8h1v1h-1zM6 8h1v1h-1zM7 8h1v1h-1zM8 8h1v1h-1zM10 8h1v1h-1zM12 8h1v1h-1zM13 8h1v1h-1zM14 8h1v1h-1zM16 8h1v1h-1zM20 8h1v1h-1zM23 8h1v1h-1zM25 8h1v1h-1zM27 8h1v1h-1zM30 8h1v1h-1zM32 8h1v1h-1zM33 8h1v1h-1zM34 8h1v1h-1zM36 8h1v1h-1zM4 9h1v1h-1zM10 9h1v1h-1zM12 9h1v1h-1zM14 9h1v1h-1zM15 9h1v1h-1zM19 9h1v1h-1zM24 9h1v1h-1zM25 9h1v1h-1zM26 9h1v1h-1zM30 9h1v1h-1zM36 9h1v1h-1zM4 10h1v1h-1zM5 10h1v1h-1zM6 10h1v1h-1zM7 10h1v1h-1zM8 10h1v1h-1zM9 10h1v1h-1zM10 10h1v1h-1zM12 10h1v1h-1zM14 10h1v1h-1zM16 10h1v1h-1zM18 10h1v1h-1zM20 10h1v1h-1zM22 10h1v1h-1zM24 10h1v1h-1zM26 10h1v1h-1zM28 10h1v1h-1zM30 10h1v1h-1zM31 10h1v1h-1zM32 10h1v1h-1zM33 10h1v1h-1zM34 10h1v1h-1zM35 10h1v1h-1zM36 10h1v1h-1zM12 11h1v1h-1zM15 11h1v1h-1zM18 11h1v1h-1zM21 11h1v1h-1zM23 11h1v1h-1zM24 11h1v1h-1zM25 11h1v1h-1zM27 11h1v1h-1zM28 11h1v1h-1zM4 12h1v1h-1zM8 12h1v1h-1zM10 12h1v1h-1zM11 12h1v1h-1zM12 12h1v1h-1zM14 12h1v1h-1zM15 12h1v1h-1zM19 12h1v1h-1zM21 12h1v1h-1zM22 12h1v1h-1zM24 12h1v1h-1zM25 12h1v1h-1zM28 12h1v1h-1zM29 12h1v1h-1zM30 12h1v1h-1zM31 12h1v1h-1zM32 12h1v1h-1zM33 12h1v1h-1zM36 12h1v1h-1zM4 13h1v1h-1zM6 13h1v1h-1zM9 13h1v1h-1zM18 13h1v1h-1zM19 13h1v1h-1zM20 13h1v1h-1zM21 13h1v1h-1zM22 13h1v1h-1zM23 13h1v1h-1zM25 13h1v1h-1zM31 13h1v1h-1zM34 13h1v1h-1zM35 13h1v1h-1zM4 14h1v1h-1zM7 14h1v1h-1zM9 14h1v1h-1zM10 14h1v1h-1zM13 14h1v1h-1zM15 14h1v1h-1zM16 14h1v1h-1zM17 14h1v1h-1zM18 14h1v1h-1zM19 14h1v1h-1zM20 14h1v1h-1zM22 14h1v1h-1zM24 14h1v1h-1zM27 14h1v1h-1zM28 14h1v1h-1zM31 14h1v1h-1zM32 14h1v1h-1zM5 15h1v1h-1zM8 15h1v1h-1zM11 15h1v1h-1zM12 15h1v1h-1zM13 15h1v1h-1zM14 15h1v1h-1zM15 15h1v1h-1zM17 15h1v1h-1zM19 15h1v1h-1zM20 15h1v1h-1zM24 15h1v1h-1zM26 15h1v1h-1zM27 15h1v1h-1zM28 15h1v1h-1zM29 15h1v1h-1zM30 15h1v1h-1zM32 15h1v1h-1zM35 15h1v1h-1zM6 16h1v1h-1zM8 16h1v1h-1zM9 16h1v1h-1zM10 16h1v1h-1zM12 16h1v1h-1zM13 16h1v1h-1zM14 16h1v1h-1zM15 16h1v1h-1zM17 16h1v1h-1zM20 16h1v1h-1zM23 16h1v1h-1zM26 16h1v1h-1zM28 16h1v1h-1zM30 16h1v1h-1zM31 16h1v1h-1zM32 16h1v1h-1zM35 16h1v1h-1zM7 17h1v1h-1zM8 17h1v1h-1zM11 17h1v1h-1zM14 17h1v1h-1zM15 17h1v1h-1zM17 17h1v1h-1zM18 17h1v1h-1zM22 17h1v1h-1zM23 17h1v1h-1zM24 17h1v1h-1zM27 17h1v1h-1zM29 17h1v1h-1zM31 17h1v1h-1zM34 17h1v1h-1zM35 17h1v1h-1zM4 18h1v1h-1zM8 18h1v1h-1zM9 18h1v1h-1zM10 18h1v1h-1zM14 18h1v1h-1zM15 18h1v1h-1zM18 18h1v1h-1zM19 18h1v1h-1zM21 18h1v1h-1zM24 18h1v1h-1zM25 18h1v1h-1zM26 18h1v1h-1zM27 18h1v1h-1zM31 18h1v1h-1zM33 18h1v1h-1zM35 18h1v1h-1zM4 19h1v1h-1zM5 19h1v1h-1zM7 19h1v1h-1zM11 19h1v1h-1zM12 19h1v1h-1zM16 19h1v1h-1zM17 19h1v1h-1zM18 19h1v1h-1zM19 19h1v1h-1zM20 19h1v1h-1zM21 19h1v1h-1zM25 19h1v1h-1zM26 19h1v1h-1zM30 19h1v1h-1zM36 19h1v1h-1zM7 20h1v1h-1zM8 20h1v1h-1zM9 20h1v1h-1zM10 20h1v1h-1zM11 20h1v1h-1zM12 20h1v1h-1zM14 20h1v1h-1zM15 20h1v1h-1zM16 20h1v1h-1zM21 20h1v1h-1zM22 20h1v1h-1zM23 20h1v1h-1zM24 20h1v1h-1zM26 20h1v1h-1zM28 20h1v1h-1zM30 20h1v1h-1zM31 20h1v1h-1zM32 20h1v1h-1zM33 20h1v1h-1zM35 20h1v1h-1zM36 20h1v1h-1zM4 21h1v1h-1zM6 21h1v1h-1zM9 21h1v1h-1zM11 21h1v1h-1zM12 21h1v1h-1zM14 21h1v1h-1zM16 21h1v1h-1zM19 21h1v1h-1zM22 21h1v1h-1zM23 21h1v1h-1zM26 21h1v1h-1zM29 21h1v1h-1zM31 21h1v1h-1zM4 22h1v1h-1zM5 22h1v1h-1zM6 22h1v1h-1zM8 22h1v1h-1zM9 22h1v1h-1zM10 22h1v1h-1zM13 22h1v1h-1zM14 22h1v1h-1zM15 22h1v1h-1zM16 22h1v1h-1zM19 22h1v1h-1zM21 22h1v1h-1zM24 22h1v1h-1zM25 22h1v1h-1zM26 22h1v1h-1zM27 22h1v1h-1zM29 22h1v1h-1zM32 22h1v1h-1zM35 22h1v1h-1zM7 23h1v1h-1zM13 23h1v1h-1zM16 23h1v1h-1zM18 23h1v1h-1zM21 23h1v1h-1zM22 23h1v1h-1zM24 23h1v1h-1zM25 23h1v1h-1zM27 23h1v1h-1zM28 23h1v1h-1zM30 23h1v1h-1zM31 23h1v1h-1zM35 23h1v1h-1zM6 24h1v1h-1zM7 24h1v1h-1zM8 24h1v1h-1zM9 24h1v1h-1zM10 24h1v1h-1zM13 24h1v1h-1zM14 24h1v1h-1zM15 24h1v1h-1zM18 24h1v1h-1zM19 24h1v1h-1zM22 24h1v1h-1zM24 24h1v1h-1zM30 24h1v1h-1zM32 24h1v1h-1zM36 24h1v1h-1zM4 25h1v1h-1zM7 25h1v1h-1zM8 25h1v1h-1zM11 25h1v1h-1zM12 25h1v1h-1zM14 25h1v1h-1zM15 25h1v1h-1zM18 25h1v1h-1zM20 25h1v1h-1zM21 25h1v1h-1zM23 25h1v1h-1zM26 25h1v1h-1zM27 25h1v1h-1zM29 25h1v1h-1zM31 25h1v1h-1zM33 25h1v1h-1zM34 25h1v1h-1zM36 25h1v1h-1zM8 26h1v1h-1zM9 26h1v1h-1zM10 26h1v1h-1zM11 26h1v1h-1zM12 26h1v1h-1zM14 26h1v1h-1zM20 26h1v1h-1zM21 26h1v1h-1zM22 26h1v1h-1zM23 26h1v1h-1zM25 26h1v1h-1zM26 26h1v1h-1zM27 26h1v1h-1zM32 26h1v1h-1zM33 26h1v1h-1zM35 26h1v1h-1zM7 27h1v1h-1zM8 27h1v1h-1zM11 27h1v1h-1zM12 27h1v1h-1zM14 27h1v1h-1zM21 27h1v1h-1zM22 27h1v1h-1zM23 27h1v1h-1zM24 27h1v1h-1zM25 27h1v1h-1zM26 27h1v1h-1zM29 27h1v1h-1zM31 27h1v1h-1zM32 27h1v1h-1zM35 27h1v1h-1zM4 28h1v1h-1zM5 28h1v1h-1zM6 28h1v1h-1zM7 28h1v1h-1zM10 28h1v1h-1zM11 28h1v1h-1zM12 28h1v1h-1zM13 28h1v1h-1zM14 28h1v1h-1zM16 28h1v1h-1zM18 28h1v1h-1zM19 28h1v1h-1zM21 28h1v1h-1zM22 28h1v1h-1zM24 28h1v1h-1zM26 28h1v1h-1zM28 28h1v1h-1zM29 28h1v1h-1zM30 28h1v1h-1zM31 28h1v1h-1zM32 28h1v1h-1zM33 28h1v1h-1zM12 29h1v1h-1zM16 29h1v1h-1zM18 29h1v1h-1zM19 29h1v1h-1zM20 29h1v1h-1zM21 29h1v1h-1zM22 29h1v1h-1zM23 29h1v1h-1zM25 29h1v1h-1zM28 29h1v1h-1zM32 29h1v1h-1zM33 29h1v1h-1zM35 29h1v1h-1zM4 30h1v1h-1zM5 30h1v1h-1zM6 30h1v1h-1zM7 30h1v1h-1zM8 30h1v1h-1zM9 30h1v1h-1zM10 30h1v1h-1zM12 30h1v1h-1zM15 30h1v1h-1zM18 30h1v1h-1zM19 30h1v1h-1zM20 30h1v1h-1zM22 30h1v1h-1zM24 30h1v1h-1zM27 30h1v1h-1zM28 30h1v1h-1zM30 30h1v1h-1zM32 30h1v1h-1zM33 30h1v1h-1zM35 30h1v1h-1zM4 31h1v1h-1zM10 31h1v1h-1zM13 31h1v1h-1zM15 31h1v1h-1zM16 31h1v1h-1zM17 31h1v1h-1zM26 31h1v1h-1zM28 31h1v1h-1zM32 31h1v1h-1zM36 31h1v1h-1zM4 32h1v1h-1zM6 32h1v1h-1zM7 32h1v1h-1zM8 32h1v1h-1zM10 32h1v1h-1zM12 32h1v1h-1zM13 32h1v1h-1zM18 32h1v1h-1zM19 32h1v1h-1zM20 32h1v1h-1zM26 32h1v1h-1zM28 32h1v1h-1zM29 32h1v1h-1zM30 32h1v1h-1zM31 32h1v1h-1zM32 32h1v1h-1zM34 32h1v1h-1zM4 33h1v1h-1zM6 33h1v1h-1zM7 33h1v1h-1zM8 33h1v1h-1zM10 33h1v1h-1zM13 33h1v1h-1zM15 33h1v1h-1zM16 33h1v1h-1zM22 33h1v1h-1zM23 33h1v1h-1zM24 33h1v1h-1zM28 33h1v1h-1zM29 33h1v1h-1zM30 33h1v1h-1zM32 33h1v1h-1zM34 33h1v1h-1zM35 33h1v1h-1zM4 34h1v1h-1zM6 34h1v1h-1zM7 34h1v1h-1zM8 34h1v1h-1zM10 34h1v1h-1zM14 34h1v1h-1zM16 34h1v1h-1zM17 34h1v1h-1zM18 34h1v1h-1zM19 34h1v1h-1zM21 34h1v1h-1zM24 34h1v1h-1zM25 34h1v1h-1zM26 34h1v1h-1zM27 34h1v1h-1zM30 34h1v1h-1zM32 34h1v1h-1zM33 34h1v1h-1zM34 34h1v1h-1zM4 35h1v1h-1zM10 35h1v1h-1zM13 35h1v1h-1zM14 35h1v1h-1zM15 35h1v1h-1zM17 35h1v1h-1zM18 35h1v1h-1zM19 35h1v1h-1zM20 35h1v1h-1zM21 35h1v1h-1zM25 35h1v1h-1zM28 35h1v1h-1zM29 35h1v1h-1zM32 35h1v1h-1zM4 36h1v1h-1zM5 36h1v1h-1zM6 36h1v1h-1zM7 36h1v1h-1zM8 36h1v1h-1zM9 36h1v1h-1zM10 36h1v1h-1zM12 36h1v1h-1zM14 36h1v1h-1zM16 36h1v1h-1zM17 36h1v1h-1zM21 36h1v1h-1zM23 36h1v1h-1zM26 36h1v1h-1zM27 36h1v1h-1zM28 36h1v1h-1zM30 36h1v1h-1zM31 36h1v1h-1zM32 36h1v1h-1zM36 36h1v1h-1z"/></svg>
          <div style="font-size:0.7rem; font-weight:800; color:var(--mocha); margin-top:4px;">Demo QR · No real payment</div>
        </div>
      </div>`;
  } else if (m === "CARD") {
    payInputs = `
      <div class="config-grid">
        <div class="field" style="grid-column:span 2;"><label for="pay-card-num">Card Number</label><input id="pay-card-num" type="text" value="4532 1200 8899 4242" /></div>
        <div class="field"><label for="pay-card-exp">Expiry (MM/YY)</label><input id="pay-card-exp" type="text" value="08/29" /></div>
        <div class="field"><label for="pay-card-cvv">CVV</label><input id="pay-card-cvv" type="password" value="424" /></div>
      </div>`;
  } else if (m === "NETBANKING") {
    const banks = ["SBI", "HDFC", "ICICI", "AXIS", "KOTAK"];
    payInputs = `<div class="bank-grid">${banks.map((b) => `<button type="button" class="bank-card ${state.selectedBank === b ? "active" : ""}" data-bank="${b}">${b}</button>`).join("")}</div>`;
  } else {
    payInputs = `
      <div class="field"><label for="pay-wallet-id">RailMitra Wallet ID</label><input id="pay-wallet-id" type="text" value="RM-WALLET-9012" /></div>
      <p class="section-sub" style="margin-top:8px;">Instant zero-fee wallet checkout · Balance: <strong class="mono">₹25,000.00</strong></p>`;
  }

  stage.innerHTML = `
    <div class="checkout-grid">
      <section class="glass-panel section-card">
        <div class="section-header">
          <div>
            <h2>RailMitra Payment Options Dashboard</h2>
            <span class="section-sub">Simulation only — no money is transferred. Use sample payment details.</span>
          </div>
          <button type="button" id="btn-back-seats" class="btn-secondary">&larr; Change Seats</button>
        </div>

        <!-- Visual 4-Card Payment Options Dashboard -->
        <div class="pay-method-tabs" style="margin-bottom: 14px;">
          ${methodCards
            .map(
              (c) => `
            <button type="button" class="pay-tab-btn ${m === c.id ? "active" : ""}" data-method="${c.id}" style="text-align:left; padding:12px;">
              <div style="font-size:0.88rem; font-weight:800;">${c.title}</div>
              <div style="font-size:0.71rem; opacity:0.82; margin-top:3px;">${c.sub}</div>
            </button>`
            )
            .join("")}
        </div>

        <div class="glass-subcard" style="padding:16px; margin-bottom:16px;">${payInputs}</div>

        <div class="section-header" style="margin-bottom:10px;">
          <div>
            <h3 style="margin:0;">Passenger Details</h3>
            <span class="section-sub">Edit names below or leave blank to book with default guest details</span>
          </div>
          <button type="button" id="btn-autofill-pax" class="btn-secondary">Quick Fill Names</button>
        </div>

        ${state.passengers
          .map(
            (p, idx) => `
          <div class="glass-subcard" style="padding:12px; margin-bottom:10px;">
            <div style="display:flex; justify-content:space-between; margin-bottom:8px; font-size:0.84rem;">
              <strong>Passenger ${idx + 1}</strong>
              <span class="badge-pill mono">${p.seat.coach}-${p.seat.berth_no} (${p.seat.berth_type})</span>
            </div>
            <div class="config-grid">
              <div class="field"><label>Name</label><input class="pax-name" data-idx="${idx}" type="text" placeholder="Passenger ${idx + 1}" value="${p.name}" /></div>
              <div class="field"><label>Age</label><input class="pax-age" data-idx="${idx}" type="number" min="1" max="120" placeholder="25" value="${p.age}" /></div>
              <div class="field"><label>Gender</label>
                <select class="pax-gender" data-idx="${idx}">
                  <option value="M" ${p.gender === "M" ? "selected" : ""}>Male</option>
                  <option value="F" ${p.gender === "F" ? "selected" : ""}>Female</option>
                  <option value="T" ${p.gender === "T" ? "selected" : ""}>Other</option>
                </select>
              </div>
            </div>
          </div>`
          )
          .join("")}

        <div class="config-grid" style="margin-bottom: 14px;">
          <div class="field"><label for="pax-email">Email</label><input id="pax-email" type="email" value="${state.contactEmail}" /></div>
          <div class="field"><label for="pax-phone">Mobile</label><input id="pax-phone" type="tel" value="${state.contactPhone}" /></div>
        </div>

        <div id="checkout-inline-status" class="section-sub" style="margin-bottom:10px; color:var(--miss-color); display:none;"></div>

        <div style="display:flex; justify-content:flex-end;">
          <button type="button" id="btn-pay-now" class="btn-primary" style="font-size:0.96rem; padding:12px 26px;">
            Pay ${money(q?.total_payable)} via ${m} &amp; Issue Ticket
          </button>
        </div>
      </section>

      <div class="glass-panel section-card" style="position:sticky; top:16px;">
        <div class="section-header">
          <div>
            <h3>Fare Summary</h3>
            <span class="section-sub">${state.selectedTrain.train_no} · ${state.selectedClass}</span>
          </div>
          <span class="badge-pill mono">Lock <span id="hold-countdown">05:00</span></span>
        </div>
        ${
          q
            ? `<div class="table-wrap">
                <table class="glass-table">
                  <tbody>
                    <tr><td>Base Fare (${q.passengers_count} pax)</td><td class="mono" style="text-align:right;">${money(q.base_fare_total)}</td></tr>
                    ${q.tatkal_surcharge > 0 ? `<tr><td>Tatkal Fee</td><td class="mono" style="text-align:right;">${money(q.tatkal_surcharge)}</td></tr>` : ""}
                    <tr><td>GST &amp; Convenience</td><td class="mono" style="text-align:right;">${money(q.gst_amount + q.convenience_fee + q.insurance_fee)}</td></tr>
                    <tr><th>Total Payable</th><th class="mono" style="text-align:right;">${money(q.total_payable)}</th></tr>
                  </tbody>
                </table>
              </div>`
            : ""
        }
      </div>
    </div>
  `;

  startHoldTimer();

  const syncInputs = () => {
    document.querySelectorAll(".pax-name").forEach((el) => (state.passengers[el.dataset.idx].name = el.value));
    document.querySelectorAll(".pax-age").forEach((el) => (state.passengers[el.dataset.idx].age = el.value));
    document.querySelectorAll(".pax-gender").forEach((el) => (state.passengers[el.dataset.idx].gender = el.value));
    state.contactEmail = document.getElementById("pax-email").value;
    state.contactPhone = document.getElementById("pax-phone").value;
  };

  document.getElementById("btn-autofill-pax").addEventListener("click", () => {
    const names = ["Aarav Sharma", "Ananya Rao", "Rohan Kulkarni", "Meera Nair", "Vikram Joshi", "Kavya Iyer"];
    state.passengers.forEach((p, i) => {
      p.name = names[i % names.length];
      p.age = 24 + i * 3;
      p.gender = i % 2 === 0 ? "M" : "F";
    });
    renderStep3Checkout();
  });

  document.getElementById("btn-back-seats").addEventListener("click", async () => {
    await releaseCurrentHoldIfAny();
    await openSeatMap();
  });

  document.querySelectorAll(".pay-tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      syncInputs();
      state.paymentMethod = btn.dataset.method;
      renderStep3Checkout();
    });
  });

  document.querySelectorAll(".upi-quick").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("pay-upi-id").value = btn.dataset.vpa;
    });
  });

  document.querySelectorAll(".bank-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      syncInputs();
      state.selectedBank = btn.dataset.bank;
      renderStep3Checkout();
    });
  });

  document.getElementById("btn-pay-now").addEventListener("click", async () => {
    syncInputs();
    const inlineStatus = document.getElementById("checkout-inline-status");
    inlineStatus.style.display = "none";

    // Auto-default blank passenger names/ages so demo payments work smoothly on 1 click
    state.passengers.forEach((p, idx) => {
      if (!String(p.name || "").trim()) p.name = `Passenger ${idx + 1}`;
      if (!p.age || Number(p.age) < 1 || Number(p.age) > 120) p.age = 25;
    });

    let paymentDetails = {};
    if (state.paymentMethod === "UPI") {
      paymentDetails = { upi_id: document.getElementById("pay-upi-id").value.trim() || "passenger@okaxis" };
    } else if (state.paymentMethod === "CARD") {
      paymentDetails = {
        card_number: document.getElementById("pay-card-num").value,
        expiry: document.getElementById("pay-card-exp").value,
        cvv: document.getElementById("pay-card-cvv").value,
      };
    } else if (state.paymentMethod === "NETBANKING") {
      paymentDetails = { bank_code: state.selectedBank };
    } else {
      paymentDetails = { wallet_id: document.getElementById("pay-wallet-id").value.trim() || "RM-WALLET-9012" };
    }

    const btn = document.getElementById("btn-pay-now");
    btn.disabled = true;
    btn.textContent = "Processing Payment...";
    const finish = animateOperation("Issuing your railway ticket", ["Validate seat hold", "Submit payment", "Confirm booking and generate PNR"]);

    try {
      // Refresh hold transparently if expired
      if (!state.hold?.hold_token || new Date(state.hold.expires_at).getTime() <= Date.now()) {
        state.hold = await api.holdSeats({
          train_no: state.selectedTrain.train_no,
          journey_date: state.search.journey_date,
          class_code: state.selectedClass,
          seats: state.selectedSeats.map((s) => ({ coach: s.coach, berth_no: s.berth_no })),
        });
      }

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
          meal_pref: "None",
        })),
        contact_email: state.contactEmail,
        contact_phone: state.contactPhone,
        payment_method: state.paymentMethod,
        payment_details: paymentDetails,
        insurance_opted: true,
        simulate_gateway_failure: false,
      });
      finish(true, "Booking confirmed. Your PNR is ready.");
      stopHoldTimer();
      state.hold = null;
      state.confirmedTicket = ticket;
      if (ticket.coa_telemetry) onTelemetryCb(ticket.coa_telemetry);
      state.step = 4;
      renderStepper();
      renderStep4Ticket();
    } catch (err) {
      finish(false, "Payment or booking could not be completed.");
      btn.disabled = false;
      btn.textContent = `Pay ${money(q?.total_payable)} via ${m} & Issue Ticket`;
      inlineStatus.textContent = err.message;
      inlineStatus.style.display = "block";
      onErrorCb(err.message);
    }
  });
}

/* ---------------- STEP 4: E-TICKET (PNR) ---------------- */
export function buildETicketHtml(ticketData, allowPrint = true) {
  const b = ticketData.booking;
  const pax = ticketData.passengers || [];
  const pays = ticketData.payments || [];
  const statusPill = b.status === "CONFIRMED" ? "pill-hit" : b.status === "PARTIAL_CANCELLED" ? "pill-warn" : "pill-miss";

  return `
    <div class="eticket-card">
      <div style="display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:12px; border-bottom:1px solid rgba(35, 71, 198,0.2); padding-bottom:12px; margin-bottom:14px;">
        <div>
          <div style="font-size:0.74rem; font-weight:800; color:var(--mocha); text-transform:uppercase;">RailMitra E-Ticket / Receipt</div>
          <div style="font-size:.75rem;color:#8E1F19;font-weight:800;">DEMO ONLY · NOT VALID FOR TRAVEL · NO REAL PAYMENT</div>
          <div style="font-size:1.3rem; font-weight:800;" class="mono">PNR: ${b.pnr}</div>
        </div>
        <div style="display:flex; gap:8px; align-items:center;">
          <span class="${statusPill}" style="font-size:0.84rem; padding:5px 12px;">${b.status}</span>
          ${allowPrint ? `<button class="btn-secondary no-print" onclick="window.print()">Print / Save PDF</button>` : ""}
        </div>
      </div>

      <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px; margin-bottom:14px;">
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
          <div class="kpi-label">Amount Paid</div>
          <div><strong class="mono">${money(b.total_paid)}</strong> ${b.refund_amount > 0 ? `<span class="pill-hit">Refund: ${money(b.refund_amount)}</span>` : ""}</div>
          <div class="section-sub mono">${pays[0]?.method || "PAID"} · ${pays[0]?.tx_id || ""}</div>
        </div>
      </div>

      <div class="table-wrap">
        <table class="glass-table">
          <thead><tr><th>#</th><th>Passenger</th><th>Age/Sex</th><th>Coach</th><th>Berth</th><th>Status</th></tr></thead>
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
                <td><span class="${p.booking_status === "CNF" ? "pill-hit" : "pill-miss"}">${p.booking_status}</span></td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

function renderStep4Ticket() {
  const stage = document.getElementById("portal-stage");
  stage.innerHTML = `
    <section class="glass-panel section-card">
      <div role="status" style="padding:18px;margin-bottom:16px;background:#e1f3e8;border:1px solid #4FB394;border-radius:14px;color:#0A6A50;"><strong style="font-size:1.2rem;">✓ Simulated payment successful</strong><div>Your demo booking is confirmed. Your ticket receipt is ready below. No money was transferred.</div></div>
      ${buildETicketHtml(state.confirmedTicket, true)}
      <div style="display:flex; flex-wrap:wrap; justify-content:space-between; gap:10px; margin-top:16px;" class="no-print">
        <button id="btn-book-another" class="btn-primary">Book Another Ticket</button>
        <button id="btn-goto-pnr" class="btn-secondary">View in My Bookings</button>
      </div>
    </section>`;

  document.getElementById("btn-book-another").addEventListener("click", async () => {
    state.step = 1;
    state.selectedSeats = [];
    await loadTrains();
  });

  document.getElementById("btn-goto-pnr").addEventListener("click", () => {
    document.querySelector('nav.nav-tabs .nav-tab[data-tab="bookings"]').click();
    loadPnrDetail(state.confirmedTicket.booking.pnr);
  });
}

/* ---------------- MY BOOKINGS & PNR ---------------- */
export async function loadBookingsList() {
  try {
    const data = await api.listBookings();
    const rows = data.bookings || [];
    const box = document.getElementById("bookings-list-box");
    if (!rows.length) {
      box.innerHTML = `<p class="section-sub">No tickets booked yet. Use "Book Tickets" to book your first journey.</p>`;
      return;
    }
    box.innerHTML = `
      <div class="table-wrap">
        <table class="glass-table">
          <thead><tr><th>PNR</th><th>Train</th><th>Route</th><th>Date</th><th>Class</th><th>Paid</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${rows
              .map(
                (r) => `
              <tr>
                <td class="mono"><strong>${r.pnr}</strong></td>
                <td>${r.train_no} · ${r.train_name}</td>
                <td class="mono">${r.source_code} &rarr; ${r.dest_code}</td>
                <td class="mono">${r.journey_date}</td>
                <td class="mono">${r.class_code}</td>
                <td class="mono">${money(r.total_paid)}</td>
                <td><span class="${r.status === "CONFIRMED" ? "pill-hit" : r.status === "PARTIAL_CANCELLED" ? "pill-warn" : "pill-miss"}">${r.status}</span></td>
                <td><button class="btn-secondary view-pnr-btn" data-pnr="${r.pnr}">View / Cancel</button></td>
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
      <div class="glass-subcard" style="padding:14px; margin-top:14px; display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:10px;">
        <div>
          <strong>Cancel Ticket</strong>
          <div class="section-sub">Frees seats immediately and issues an instant refund</div>
        </div>
        <button id="btn-cancel-full" class="btn-danger-soft" data-pnr="${data.booking.pnr}">Cancel Ticket (${activePax.length} Pax)</button>
      </div>`
      : "";

    document.getElementById("pnr-detail-box").innerHTML = `${buildETicketHtml(data, true)}${cancelPanel}`;

    const cancelBtn = document.getElementById("btn-cancel-full");
    if (cancelBtn) {
      cancelBtn.addEventListener("click", async () => {
        try {
          const res = await api.cancelBooking({ pnr: cancelBtn.dataset.pnr, hours_before_departure: 24 });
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
