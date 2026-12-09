/** API client for the Indian Rail Ticketing Platform & COA Simulator backend. */

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) {
    const msg = data?.message || `HTTP ${response.status}`;
    const code = data?.error || "API_ERROR";
    const err = new Error(`[${code}] ${msg}`);
    err.payload = data;
    throw err;
  }
  return data;
}

export const api = {
  // COA Simulator endpoints
  runSimulation: (payload) =>
    requestJson("/api/simulate", { method: "POST", body: JSON.stringify(payload) }),
  runSweep: (config, sweepAxis) =>
    requestJson("/api/sweep", {
      method: "POST",
      body: JSON.stringify({ config, sweep_axis: sweepAxis }),
    }),
  calcRailFare: (payload) =>
    requestJson("/api/ieee754/fare", { method: "POST", body: JSON.stringify(payload) }),
  runFp32Alu: (payload) =>
    requestJson("/api/ieee754/alu", { method: "POST", body: JSON.stringify(payload) }),
  compareIO: (payload) =>
    requestJson("/api/io/compare", { method: "POST", body: JSON.stringify(payload) }),
  evalTagComparator: (payload) =>
    requestJson("/api/hardware/tag-comparator", { method: "POST", body: JSON.stringify(payload) }),
  getHardwareArtifacts: () => requestJson("/api/hardware/artifacts"),

  // Production Rail Ticketing & Payment Portal endpoints
  getStations: () => requestJson("/api/rail/stations"),
  searchTrains: (params) => {
    const qs = new URLSearchParams();
    if (params.source_code) qs.set("source_code", params.source_code);
    if (params.dest_code) qs.set("dest_code", params.dest_code);
    if (params.journey_date) qs.set("journey_date", params.journey_date);
    if (params.quota) qs.set("quota", params.quota);
    if (params.class_code && params.class_code !== "ALL") qs.set("class_code", params.class_code);
    return requestJson(`/api/rail/trains?${qs.toString()}`);
  },
  getSeatMap: (trainNo, journeyDate, classCode) => {
    const qs = new URLSearchParams({ train_no: trainNo, journey_date: journeyDate, class_code: classCode });
    return requestJson(`/api/rail/seat-map?${qs.toString()}`);
  },
  quoteFare: (payload) =>
    requestJson("/api/rail/quote", { method: "POST", body: JSON.stringify(payload) }),
  holdSeats: (payload) =>
    requestJson("/api/rail/hold", { method: "POST", body: JSON.stringify(payload) }),
  releaseHold: (holdToken) =>
    requestJson("/api/rail/release-hold", { method: "POST", body: JSON.stringify({ hold_token: holdToken }) }),
  bookAndPay: (payload) =>
    requestJson("/api/rail/book-and-pay", { method: "POST", body: JSON.stringify(payload) }),
  listBookings: () => requestJson("/api/rail/bookings"),
  getPnrStatus: (pnr) => requestJson(`/api/rail/pnr/${encodeURIComponent(pnr)}`),
  cancelBooking: (payload) =>
    requestJson("/api/rail/cancel", { method: "POST", body: JSON.stringify(payload) }),
  getLiveTelemetry: () => requestJson("/api/live-telemetry"),
  resetLiveTelemetry: () => requestJson("/api/live-telemetry/reset", { method: "POST" }),
};
