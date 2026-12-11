import { createContext, useContext, useEffect, useMemo, useState, useCallback } from "react";
import { api } from "./api.js";

const Ctx = createContext(null);
const KEY = "lmo_deliveries_v1";

function load() {
  try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch { return []; }
}
function makeId() { return "D-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 7); }

export function DeliveryProvider({ children }) {
  const [deliveries, setDeliveries] = useState([]);
  const [mode, setMode] = useState("loading"); // api | local

  const refresh = useCallback(async () => {
    try {
      const list = await api.assignments();
      setDeliveries(Array.isArray(list) ? list : []);
      setMode("api");
      return { ok: true, mode: "api" };
    } catch (e) {
      setDeliveries(load());
      setMode("local");
      return { ok: false, mode: "local", error: e.message };
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => { if (mode === "local") localStorage.setItem(KEY, JSON.stringify(deliveries)); }, [deliveries, mode]);

  const addDelivery = async (d) => {
    if (mode === "api") {
      const created = await api.createAssignment({ order_id: d.orderId, agent_id: d.agentId, order: d.order });
      setDeliveries((prev) => [created, ...prev.filter((x) => x.id !== created.id)]);
      return created;
    }
    const item = { id: makeId(), createdAt: new Date().toISOString(), status: "assigned", prediction: null, ...d };
    setDeliveries((prev) => [item, ...prev]);
    return item;
  };

  const updateDelivery = async (id, patch) => {
    if (mode === "api") {
      const updated = await api.updateAssignment(id, patch);
      setDeliveries((prev) => prev.map((d) => (d.id === id ? updated : d)));
      return updated;
    }
    setDeliveries((prev) => prev.map((d) => (d.id === id ? { ...d, ...patch } : d)));
    return { id, ...patch };
  };

  const value = useMemo(() => ({ deliveries, addDelivery, updateDelivery, refresh, mode }), [deliveries, refresh, mode]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useDeliveries() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useDeliveries must be used within DeliveryProvider");
  return v;
}
