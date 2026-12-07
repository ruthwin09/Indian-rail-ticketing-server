/** API client for the Indian Rail Ticketing COA Simulator backend. */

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
};
