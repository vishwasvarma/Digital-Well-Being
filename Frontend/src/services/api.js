const BASE = import.meta.env.VITE_API_BASE || "";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `${res.status} ${res.statusText}`);
  }
  if (res.status === 204) return null;
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res.text();
}

export const api = {
  health: () => request("/health"),
  overview: () => request("/api/analytics/overview"),
  daily: (days = 7) => request(`/api/analytics/daily?days=${days}`),
  weekly: () => request("/api/analytics/weekly"),
  sessions: (limit = 200) => request(`/api/sessions?limit=${limit}`),
  games: () => request("/api/games"),
  processes: (limit = 100) => request(`/api/processes?limit=${limit}`),
  stressHistory: (limit = 100) => request(`/api/stress/history?limit=${limit}`),
  stressCurrent: () => request("/api/stress/current"),
  stressEstimate: () => request("/api/stress/estimate", { method: "POST" }),
  modelStatus: () => request("/api/stress/model-status"),
  trainModel: () => request("/api/stress/train", { method: "POST" }),
  physiology: (limit = 100) => request(`/api/physiology/records?limit=${limit}`),
  syncPhysiology: (payload) => request("/api/physiology/sync", { method: "POST", body: JSON.stringify(payload) }),
  reports: () => request("/api/reports"),
  generateReport: (payload) => request("/api/reports/generate", { method: "POST", body: JSON.stringify(payload || {}) }),
  settings: () => request("/api/settings"),
  saveSettings: (payload) => request("/api/settings", { method: "PUT", body: JSON.stringify(payload) }),
};
