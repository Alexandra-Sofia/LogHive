const API_BASE = import.meta.env.VITE_API_URL || "/api";
const INJECTOR_BASE = import.meta.env.VITE_INJECTOR_URL || "/inject";


/**
 * Perform a JSON fetch against the Loghive API.
 *
 * @param {string} path - Path relative to API_BASE.
 * @param {RequestInit} [options] - Fetch options.
 * @returns {Promise<any>}
 */
async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}


/**
 * Perform a JSON fetch against the Loghive fault injector.
 *
 * @param {string} path - Path relative to INJECTOR_BASE.
 * @param {object} body - Request body.
 * @returns {Promise<any>}
 */
async function injectorPost(path, body) {
  const res = await fetch(`${INJECTOR_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}


export const api = {
  health: () => apiFetch("/health"),
  debugCount: () => apiFetch("/debug/count"),
  insertLog: (payload) => apiFetch("/insert-logs", { method: "POST", body: JSON.stringify(payload) }),
  logsPerType: (params) => apiFetch(`/analytics/logs-per-type?${new URLSearchParams(params)}`),
  requestsPerDay: (params) => apiFetch(`/analytics/requests-per-day?${new URLSearchParams(params)}`),
  topUpvotedLogs: (params) => apiFetch(`/analytics/top-upvoted-logs?${new URLSearchParams(params)}`),
};


export const injector = {
  health: () => fetch(`${INJECTOR_BASE}/health`).then((r) => r.json()),
  killPod: (body) => injectorPost("/fault/kill-pod", body),
  networkDelay: (body) => injectorPost("/fault/network-delay", body),
  dropRequests: (body) => injectorPost("/fault/drop-requests", body),
  scenario: (body) => injectorPost("/fault/scenario", body),
};

