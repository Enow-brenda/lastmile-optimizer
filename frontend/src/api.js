export const API_BASE = import.meta.env.VITE_API_URL || "/api";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      const text = await response.text().catch(() => "");
      if (text) detail = text;
    }
    throw new Error(detail);
  }
  return response.json();
}

export const api = {
  overview: () => request("/demo/overview"),
  assign: (deliveryId, agentId) =>
    request("/demo/assignments", {
      method: "POST",
      body: JSON.stringify({ delivery_id: deliveryId, agent_id: agentId }),
    }),
  release: (deliveryId) =>
    request(`/demo/assignments/${encodeURIComponent(deliveryId)}`, {
      method: "DELETE",
    }),
  predictDelivery: (deliveryId, agentId) => {
    const query = agentId ? `?agent_id=${encodeURIComponent(agentId)}` : "";
    return request(
      `/demo/deliveries/${encodeURIComponent(deliveryId)}/predict${query}`,
      { method: "POST" },
    );
  },
  history: (limit = 10) => request(`/history?limit=${limit}`),
  reset: () => request("/demo/reset?confirm=true", { method: "POST" }),
};
