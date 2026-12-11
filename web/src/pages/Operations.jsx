import { useEffect, useMemo, useState } from "react";
import Layout from "../components/Layout.jsx";
import MapView from "../components/MapView.jsx";
import { api } from "../api.js";
import { useDeliveries } from "../store.jsx";
import { DEMO_AGENTS } from "../demoAgents.js";

function Stat({ label, value, tone = "text-slate-900", sub }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
      <div className={`text-2xl font-extrabold ${tone}`}>{value}</div>
      <div className="mt-0.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</div>
      {sub && <div className="mt-1 text-[11px] text-slate-400">{sub}</div>}
    </div>
  );
}

export default function Operations() {
  const { deliveries, addDelivery, updateDelivery, refresh, mode } = useDeliveries();
  const [orders, setOrders] = useState([]);
  const [orderQuery, setOrderQuery] = useState("");
  const [orderCity, setOrderCity] = useState("");
  const [meta, setMeta] = useState(null);
  const [zones, setZones] = useState([]);
  const [agentRoutes, setAgentRoutes] = useState([]);
  const [selectedRouteId, setSelectedRouteId] = useState(null);
  const [routeDetail, setRouteDetail] = useState(null);

  const [selectedOrderId, setSelectedOrderId] = useState("");
  const [agentId, setAgentId] = useState(DEMO_AGENTS[0].agent_id);
  const [routeAgentId, setRouteAgentId] = useState(DEMO_AGENTS[0].agent_id);

  const [routeBusy, setRouteBusy] = useState(false);
  const [detailBusy, setDetailBusy] = useState(false);
  const [assignBusy, setAssignBusy] = useState(false);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    api.metadata().then(setMeta).catch(() => {});
    api.zones(2500).then(setZones).catch((e) => setErr((p) => p || e.message));
  }, []);

  async function loadOrders() {
    setErr("");
    try {
      const list = await api.orders({ limit: 200, city: orderCity, q: orderQuery, undeliveredOnly: true });
      setOrders(list);
      if (list.length && !list.find((o) => o.order_id === selectedOrderId)) setSelectedOrderId(list[0].order_id);
      if (!list.length) setSelectedOrderId("");
    } catch (e) { setErr(e.message || String(e)); }
  }
  useEffect(() => { loadOrders(); }, [orderCity]);

  const selectedAgent = useMemo(() => DEMO_AGENTS.find((a) => a.agent_id === agentId) || DEMO_AGENTS[0], [agentId]);
  const selectedOrder = useMemo(() => orders.find((o) => o.order_id === selectedOrderId) || null, [orders, selectedOrderId]);
  const stops = routeDetail?.stops || [];
  const selectedRoute = agentRoutes.find((r) => r.properties?.route_id === selectedRouteId) || null;
  const assignedOrderIds = useMemo(() => new Set(deliveries.map((d) => d.orderId || d.order_id).filter(Boolean)), [deliveries]);

  async function assignOnly() {
    setErr(""); setNotice("");
    if (!selectedOrderId) { setErr("Select an order to assign."); return; }
    if (!agentId) { setErr("Select an agent."); return; }
    const existing = deliveries.find((d) => (d.orderId || d.order_id) === selectedOrderId && d.status !== "handled");
    if (existing) { setErr(`Order ${selectedOrderId} is already assigned to ${existing.agentId || existing.agent_id}.`); return; }
    setAssignBusy(true);
    try {
      await addDelivery({ agentId, orderId: selectedOrderId, order: selectedOrder, agentSnapshot: selectedAgent, status: "assigned" });
      setNotice(`Order ${selectedOrderId} assigned to ${agentId}. It now appears in the driver interface.`);
      await refresh();
    } catch (e) {
      setErr(e.message || String(e));
    } finally {
      setAssignBusy(false);
    }
  }

  async function loadRoutesForAgent(aid) {
    setRouteBusy(true); setErr("");
    try {
      const res = await api.routes(60, { agentId: aid });
      const feats = res.features || [];
      setAgentRoutes(feats);
      setSelectedRouteId(feats[0]?.properties?.route_id || null);
      setRouteDetail(null);
      if (!feats.length) setNotice(`No reconstructed routes found for ${aid}.`);
    } catch (e) { setErr(e.message || String(e)); }
    finally { setRouteBusy(false); }
  }
  useEffect(() => { loadRoutesForAgent(routeAgentId); }, []);

  useEffect(() => {
    if (!selectedRouteId) { setRouteDetail(null); return; }
    let on = true;
    setDetailBusy(true);
    api.routeDetail(selectedRouteId).then((d) => { if (on) setRouteDetail(d); }).catch((e) => { if (on) setErr(e.message); }).finally(() => { if (on) setDetailBusy(false); });
    return () => { on = false; };
  }, [selectedRouteId]);

  return (
    <Layout title="Operations Dashboard" subtitle="Select an undelivered order, assign it to a driver, and monitor risk zones and reconstructed routes.">
      {(err || notice) && (
        <div className="mb-5 space-y-3 animate-fade-in">
          {err && <div className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"><span className="font-semibold">Error:</span> {err}</div>}
          {notice && <div className="rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"><span className="font-semibold">Done:</span> {notice}</div>}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-4">
        <Stat label="Undelivered orders" value={orders.length} tone="text-brand-700" sub="From dataset" />
        <Stat label="Assignments" value={deliveries.length} tone="text-slate-900" sub={mode === 'api' ? 'Stored in API/SQLite' : 'Local fallback'} />
        <Stat label="Risk zones" value={zones.length} tone="text-amber-600" sub="Grid cells on map" />
        <Stat label="Demo agents" value={DEMO_AGENTS.length} tone="text-emerald-700" sub="Available for assignment" />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-5">
        <div className="xl:col-span-2 space-y-6">
          <div className="card p-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 text-xs font-bold text-white">1</span>
                  <h2 className="text-base font-bold text-slate-900">Select undelivered order</h2>
                </div>
                <p className="mt-2 text-xs text-slate-500">Orders not yet delivered. Pick one, then assign it to a driver.</p>
              </div>
              <button type="button" onClick={loadOrders} className="btn-secondary !px-3 !py-2 text-xs">Refresh</button>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2">
              <input value={orderQuery} onChange={(e)=>setOrderQuery(e.target.value)} placeholder="Search order or address..." className="input" />
              <select value={orderCity} onChange={(e)=>setOrderCity(e.target.value)} className="input">
                <option value="">All cities</option>
                {(meta?.cities||[]).map(c=><option key={c} value={c}>{c}</option>)}
              </select>
            </div>

            <div className="mt-3 overflow-hidden rounded-2xl border border-slate-200">
              <div className="max-h-[280px] overflow-auto">
                <table className="min-w-full text-left text-xs">
                  <thead className="sticky top-0 bg-slate-50/95 backdrop-blur text-slate-500">
                    <tr><th className="px-3 py-2.5 font-semibold">Order</th><th className="px-3 py-2.5 font-semibold">City</th><th className="px-3 py-2.5 font-semibold">Category</th><th className="px-3 py-2.5 font-semibold">Attempts</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {orders.map((o)=> {
                      const sel = selectedOrderId===o.order_id;
                      const assigned = assignedOrderIds.has(o.order_id);
                      return (
                        <tr key={o.order_id} onClick={()=>setSelectedOrderId(o.order_id)} className={`cursor-pointer transition-colors ${sel?"bg-brand-50":"hover:bg-slate-50"}`}>
                          <td className="px-3 py-2.5">
                            <div className="font-semibold text-slate-800">{o.order_id}</div>
                            {assigned && <span className="mt-1 inline-flex rounded-full bg-blue-100 px-1.5 py-0.5 text-[10px] font-medium text-blue-700">assigned</span>}
                          </td>
                          <td className="px-3 py-2.5 text-slate-600">{o.city}</td>
                          <td className="px-3 py-2.5 text-slate-600">{o.category}</td>
                          <td className="px-3 py-2.5"><span className="rounded-md bg-amber-50 px-2 py-1 font-medium text-amber-700 ring-1 ring-amber-200">{o.n_attempts}</span></td>
                        </tr>
                      );
                    })}
                    {orders.length===0 && <tr><td className="px-3 py-10 text-center text-slate-500" colSpan={4}>No undelivered orders found.</td></tr>}
                  </tbody>
                </table>
              </div>
            </div>

            {selectedOrder ? (
              <div className="mt-4 rounded-2xl border border-brand-100 bg-gradient-to-br from-brand-50/60 to-white p-4 animate-fade-in">
                <div className="flex items-center justify-between gap-2">
                  <div className="text-sm font-bold text-slate-900">Selected order</div>
                  <span className="pill bg-amber-100 text-amber-800">Not delivered</span>
                </div>
                <div className="mt-1 font-semibold text-brand-800">{selectedOrder.order_id}</div>
                <div className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
                  <div><span className="text-slate-400">City / Area</span><div className="font-medium text-slate-700">{selectedOrder.city} / {selectedOrder.area}</div></div>
                  <div><span className="text-slate-400">Category</span><div className="font-medium text-slate-700">{selectedOrder.category}</div></div>
                  <div><span className="text-slate-400">Address</span><div className="font-medium text-slate-700">{selectedOrder.address_id}</div></div>
                  <div><span className="text-slate-400">Attempts so far</span><div className="font-medium text-slate-700">{selectedOrder.n_attempts}</div></div>
                </div>
                <div className="mt-3 rounded-xl bg-white/80 p-2.5 text-[11px] text-slate-500 ring-1 ring-slate-200">
                  <span className="font-medium text-slate-600">Drop:</span> {Number(selectedOrder.drop_lat).toFixed(4)}, {Number(selectedOrder.drop_lon).toFixed(4)}
                  <span className="mx-2 text-slate-300">|</span>
                  <span className="font-medium text-slate-600">Store:</span> {Number(selectedOrder.store_lat).toFixed(4)}, {Number(selectedOrder.store_lon).toFixed(4)}
                </div>
              </div>
            ) : (
              <div className="mt-4 rounded-2xl border border-dashed border-slate-300 p-5 text-center text-sm text-slate-500">Select an order from the list.</div>
            )}
          </div>

          <div className="card p-5">
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 text-xs font-bold text-white">2</span>
              <h2 className="text-base font-bold text-slate-900">Assign to agent</h2>
            </div>
            <p className="mt-2 text-xs text-slate-500">Ops assigns the order. The driver enters weather/traffic and predicts risk before the attempt.</p>

            <label className="mt-4 block"><span className="label">Agent</span>
              <select value={agentId} onChange={(e)=>setAgentId(e.target.value)} className="input">
                {DEMO_AGENTS.map((a)=><option key={a.agent_id} value={a.agent_id}>{a.agent_id} — {a.base_city} — {a.primary_vehicle} (rating {a.rating_mean})</option>)}
              </select>
            </label>

            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-700"><span className="text-slate-400">City</span> {selectedAgent.base_city}</span>
              <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-700"><span className="text-slate-400">Vehicle</span> {selectedAgent.primary_vehicle}</span>
              <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-700"><span className="text-slate-400">Rating</span> {selectedAgent.rating_mean}</span>
            </div>

            <button type="button" onClick={assignOnly} disabled={!selectedOrderId || assignBusy} className="btn-primary mt-5 w-full !py-3 disabled:cursor-not-allowed">
              {assignBusy ? "Assigning..." : "Assign order to agent"}
              {!assignBusy && <svg className="ml-2" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>}
            </button>
            <p className="mt-2 text-[11px] text-slate-500">Assignment is stored via API (SQLite) when available; falls back to local browser storage if API is offline.</p>
          </div>

          <div className="card p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-slate-900">Assigned deliveries</h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">{deliveries.length}</span>
            </div>
            <p className="mt-1 text-xs text-slate-500">Visible to drivers. Storage: {mode === 'api' ? 'API/SQLite' : 'local fallback'}.</p>
            {deliveries.length === 0 ? (
              <div className="mt-4 rounded-2xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">No deliveries assigned yet.</div>
            ) : (
              <div className="mt-4 space-y-3 max-h-[320px] overflow-auto pr-1">
                {deliveries.map((d) => {
                  const oid = d.orderId || d.order_id;
                  const aid = d.agentId || d.agent_id;
                  return (
                  <div key={d.id} className="rounded-2xl border border-slate-200 bg-slate-50/50 p-3.5 transition-all hover:bg-white hover:shadow-sm">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-slate-900">{oid}</span>
                          <span className="text-slate-400">→</span>
                          <span className="rounded-md bg-brand-50 px-2 py-0.5 text-xs font-semibold text-brand-700">{aid}</span>
                          <span className={`pill ${d.status==='handled'?'bg-slate-100 text-slate-600': d.status==='scored'?'bg-amber-100 text-amber-800':'bg-blue-100 text-blue-700'}`}>{d.status}</span>
                        </div>
                        <div className="mt-1.5 text-xs text-slate-600">{d.order?.city} / {d.order?.area} · {d.order?.category} · attempts {d.order?.n_attempts}</div>
                        {d.prediction && <div className={`mt-1.5 text-xs font-semibold ${d.prediction.decision==='prevent'?'text-amber-700':'text-emerald-700'}`}>Risk {(Number(d.prediction.p_fail)*100).toFixed(2)}% — {d.prediction.decision}</div>}
                      </div>
                      <button type="button" onClick={()=>updateDelivery(d.id,{status:"handled"})} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-[11px] font-medium text-slate-600 hover:bg-slate-50">Handled</button>
                    </div>
                  </div>
                );})}
              </div>
            )}
          </div>
        </div>

        <div className="xl:col-span-3 space-y-6">
          <div className="card p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-slate-900">Risk zones (area heatmap)</h2>
                <p className="mt-1 text-xs text-slate-500">Grid-cell risk areas from Spark/Sedona. Color indicates historical failure rate.</p>
              </div>
              <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500">
                <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded bg-green-600"></span>low</span>
                <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded bg-yellow-500"></span>medium</span>
                <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded bg-orange-500"></span>high</span>
                <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded bg-red-600"></span>very high</span>
                <span className="rounded-full bg-slate-100 px-2 py-1 font-medium">{zones.length} zones</span>
              </div>
            </div>
            <div className="mt-4 overflow-hidden rounded-2xl ring-1 ring-slate-200">
              <MapView zones={zones} routes={[]} height={360} showZones={true} />
            </div>
          </div>

          <div className="card p-5">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-slate-900">Route reconstruction (per agent / day)</h2>
                <p className="mt-1 text-xs text-slate-500">Load routes for an agent and inspect the reconstructed stop sequence for a selected day/tour.</p>
              </div>
              <div className="flex items-center gap-2">
                <select value={routeAgentId} onChange={(e)=>setRouteAgentId(e.target.value)} className="input !w-auto">
                  {DEMO_AGENTS.map((a)=><option key={a.agent_id} value={a.agent_id}>{a.agent_id} ({a.base_city})</option>)}
                </select>
                <button type="button" onClick={()=>loadRoutesForAgent(routeAgentId)} disabled={routeBusy} className="btn-primary !py-2.5">
                  {routeBusy ? "Loading..." : "Load routes"}
                </button>
              </div>
            </div>

            <div className="mt-5 grid gap-4 lg:grid-cols-5">
              <div className="lg:col-span-2">
                <div className="mb-2 flex items-center justify-between">
                  <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Routes for {routeAgentId}</div>
                  <span className="text-xs text-slate-400">{agentRoutes.length} found</span>
                </div>
                <div className="max-h-[320px] space-y-2 overflow-auto pr-1">
                  {agentRoutes.length === 0 && <div className="rounded-2xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">No routes loaded.</div>}
                  {agentRoutes.map((r) => {
                    const p = r.properties || {}; const sel = p.route_id === selectedRouteId;
                    return (
                      <button key={p.route_id} type="button" onClick={()=>setSelectedRouteId(p.route_id)}
                        className={`w-full rounded-2xl border p-3.5 text-left transition-all duration-200 ${sel ? "border-brand-300 bg-brand-50 shadow-sm" : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"}`}>
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-900">{p.route_id}</span>
                          <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${sel ? "bg-brand-100 text-brand-700" : "bg-slate-100 text-slate-500"}`}>{p.route_date}</span>
                        </div>
                        <div className="mt-1.5 text-xs text-slate-600">{p.n_stops} stops · {p.weather}/{p.traffic}</div>
                        <div className="mt-1 text-[11px] text-slate-400">{p.est_distance_km} km est.</div>
                      </button>
                    );
                  })}
                </div>
              </div>
              <div className="lg:col-span-3">
                <div className="overflow-hidden rounded-2xl ring-1 ring-slate-200">
                  <MapView zones={[]} routes={selectedRoute ? [selectedRoute] : []} selectedRouteId={selectedRouteId} selectedRouteDetail={routeDetail} height={380} showZones={false} />
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                  <span>{detailBusy ? "Loading stop details..." : selectedRoute ? `Route ${selectedRoute.properties.route_id} (${selectedRoute.properties.route_date}) — ${stops.length} stop(s)` : "Select a route to view reconstructed stops."}</span>
                  <span className="text-slate-400">Reconstructed route path (smoothed for readability; no road graph in dataset)</span>
                </div>
              </div>
            </div>

            {selectedRoute && (
              <div className="mt-5 animate-fade-in">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-slate-900">Stops — {selectedRoute.properties.route_id}</h3>
                  <div className="text-xs text-slate-500">{selectedRoute.properties.agent_id} · {selectedRoute.properties.city} · {selectedRoute.properties.weather}/{selectedRoute.properties.traffic}</div>
                </div>
                <div className="overflow-x-auto rounded-2xl border border-slate-200">
                  <table className="min-w-full text-left text-xs">
                    <thead className="bg-slate-50 text-slate-500"><tr><th className="px-3 py-2.5 font-semibold">Seq</th><th className="px-3 py-2.5 font-semibold">Order</th><th className="px-3 py-2.5 font-semibold">Category</th><th className="px-3 py-2.5 font-semibold">Address</th><th className="px-3 py-2.5 font-semibold">Attempt</th><th className="px-3 py-2.5 font-semibold">Result</th><th className="px-3 py-2.5 font-semibold">Time</th></tr></thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {stops.map((s) => (
                        <tr key={`${s.order_id}-${s.stop_seq}-${s.attempt_number}`} className="hover:bg-slate-50/80 transition-colors">
                          <td className="px-3 py-2.5"><span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-slate-900 text-[10px] font-bold text-white">{s.stop_seq}</span></td>
                          <td className="px-3 py-2.5 font-medium text-slate-800">{s.order_id}</td>
                          <td className="px-3 py-2.5 text-slate-600">{s.category || "-"}</td>
                          <td className="px-3 py-2.5 text-slate-600">{s.address_id || "-"}</td>
                          <td className="px-3 py-2.5 text-slate-600">{s.attempt_number}</td>
                          <td className="px-3 py-2.5">{Number(s.failed)===1 ? <span className="pill bg-red-100 text-red-700">failed</span> : <span className="pill bg-emerald-100 text-emerald-700">delivered</span>}</td>
                          <td className="px-3 py-2.5 text-slate-500">{s.attempt_ts ? String(s.attempt_ts).replace("T"," ").slice(0,16) : "-"}</td>
                        </tr>
                      ))}
                      {stops.length===0 && !detailBusy && <tr><td className="px-3 py-8 text-center text-slate-500" colSpan={7}>No stop details found.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </Layout>
  );
}
