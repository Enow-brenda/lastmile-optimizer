const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function req(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (!res.ok) {
    let text = "";
    try { text = await res.text(); } catch {}
    let msg = text || `HTTP ${res.status}`;
    try { const j = JSON.parse(text); msg = j.detail || j.message || msg; } catch {}
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  health: () => req("/health"),
  agents: (q = "", city = "", limit = 500) => {
    const p = new URLSearchParams();
    if (q) p.set("q", q);
    if (city) p.set("city", city);
    p.set("limit", String(limit));
    return req(`/agents?${p.toString()}`);
  },
  metadata: () => req("/metadata"),
  zones: (limit = 3000) => req(`/zones?limit=${limit}`),
  routes: (limit = 150, { city = "", agentId = "" } = {}) => {
    const p = new URLSearchParams({ limit: String(limit) });
    if (city) p.set("city", city);
    if (agentId) p.set("agent_id", agentId);
    return req(`/routes?${p.toString()}`);
  },
  routeDetail: (routeId) => req(`/routes/${encodeURIComponent(routeId)}`),
  orders: ({ limit = 200, city = "", status = "", q = "", undeliveredOnly = false } = {}) => {
    const p = new URLSearchParams({ limit: String(limit) });
    if (city) p.set("city", city);
    if (status) p.set("status", status);
    if (q) p.set("q", q);
    if (undeliveredOnly) p.set("undelivered_only", "true");
    return req(`/orders?${p.toString()}`);
  },
  predict: (payload) => req("/predict", { method: "POST", body: JSON.stringify(payload) }),
  score: (payload) => req("/score", { method: "POST", body: JSON.stringify(payload) }),
  assignments: ({ agentId = "", status = "" } = {}) => {
    const p = new URLSearchParams();
    if (agentId) p.set("agent_id", agentId);
    if (status) p.set("status", status);
    const qs = p.toString();
    return req(`/assignments${qs ? `?${qs}` : ""}`);
  },
  createAssignment: (payload) => req("/assignments", { method: "POST", body: JSON.stringify(payload) }),
  updateAssignment: (id, payload) => req(`/assignments/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
};
