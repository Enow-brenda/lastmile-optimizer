import { useEffect, useMemo, useState } from "react";
import { useParams, Link } from "react-router-dom";
import Layout from "../components/Layout.jsx";
import PredictResult from "../components/PredictResult.jsx";
import { api } from "../api.js";
import { useDeliveries } from "../store.jsx";
import { DEMO_AGENTS } from "../demoAgents.js";

function Stat({ label, value, tone = "text-slate-900" }) {
  return (
    <div className="rounded-2xl bg-slate-50 border border-slate-200 px-4 py-3">
      <div className={`text-2xl font-extrabold ${tone}`}>{value}</div>
      <div className="mt-0.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</div>
    </div>
  );
}

export default function Driver() {
  const { agentId } = useParams();
  const { deliveries, updateDelivery } = useDeliveries();
  const demo = DEMO_AGENTS.find((a) => a.agent_id === agentId) || null;
  const [agent, setAgent] = useState(demo);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [ctxById, setCtxById] = useState({});

  useEffect(() => {
    api.agents(agentId).then((list) => {
      const found = list.find((a) => a.agent_id === agentId) || list[0] || demo || null;
      setAgent(found);
    }).catch(() => setAgent(demo));
  }, [agentId]);

  const mine = useMemo(() => deliveries.filter((d) => (d.agentId || d.agent_id) === agentId), [deliveries, agentId]);
  const active = mine.filter((d) => d.status !== "handled").length;
  const scored = mine.filter((d) => d.prediction).length;

  function getCtx(id) {
    const now = new Date();
    return ctxById[id] || { weather: "Sunny", traffic: "Low", attempt_hour: now.getHours() };
  }
  function setCtx(id, patch) {
    setCtxById((p) => ({ ...p, [id]: { ...getCtx(id), ...patch } }));
  }

  async function predict(d) {
    setBusy(d.id); setErr("");
    try {
      const ctx = getCtx(d.id);
      const now = new Date();
      const payload = {
        order_id: d.orderId || d.order_id,
        agent_id: agentId,
        weather: ctx.weather,
        traffic: ctx.traffic,
        attempt_hour: Number(ctx.attempt_hour),
        attempt_dayofweek: now.getDay() === 0 ? 6 : now.getDay() - 1,
        attempt_is_weekend: now.getDay() === 0 || now.getDay() === 6 ? 1 : 0,
        attempt_month: now.getMonth() + 1,
        mins_since_route_start: Math.max(0, Number(ctx.attempt_hour) * 60 - 9 * 60),
        route_start_hour: 9,
        n_stops: 12,
        stop_seq: 3,
      };
      const res = await api.score(payload);
      await updateDelivery(d.id, { prediction: res, status: "scored", context: payload });
    } catch (e) { setErr(e.message || String(e)); }
    finally { setBusy(""); }
  }

  async function markHandled(d) {
    try { await updateDelivery(d.id, { status: "handled" }); } catch (e) { setErr(e.message || String(e)); }
  }

  return (
    <Layout
      title={`Driver workspace`}
      subtitle="Review assigned orders, set current delivery conditions, and get a failure-risk score before attempting delivery."
      right={<Link to="/ops" className="btn-secondary">Open Operations</Link>}
    >
      {err && (
        <div className="mb-5 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 animate-fade-in">
          <span className="font-semibold">Error:</span> {err}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="card p-6 lg:col-span-2">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-center gap-4">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-500 to-brand-700 text-lg font-extrabold text-white shadow-lg shadow-brand-600/20">
                {(agentId || "A").slice(-2)}
              </div>
              <div>
                <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Signed in as demo driver</div>
                <div className="text-2xl font-extrabold tracking-tight text-slate-900">{agentId}</div>
                <div className="mt-1 text-sm text-slate-600">
                  {agent ? <span>{agent.base_city} · {agent.primary_vehicle} · age {agent.age} · rating {agent.rating_mean}</span> : "Loading profile..."}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-200">
              <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse-soft" /> Active session
            </div>
          </div>

          <div className="mt-6 grid grid-cols-3 gap-3">
            <Stat label="Assigned" value={mine.length} />
            <Stat label="Active" value={active} tone="text-brand-700" />
            <Stat label="Scored" value={scored} tone="text-amber-600" />
          </div>
        </div>

        <div className="card p-6 bg-gradient-to-br from-slate-900 to-slate-800 text-white border-slate-800">
          <div className="text-sm font-bold">Before you attempt delivery</div>
          <ol className="mt-4 space-y-3 text-sm text-slate-200">
            {[
              "Confirm the assigned order details.",
              "Set current weather and traffic conditions.",
              "Run risk prediction (pickup time = now).",
              "If risk is high, confirm address / contact recipient / reschedule.",
            ].map((t, i) => (
              <li key={i} className="flex gap-3">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white/10 text-xs font-bold text-brand-200">{i + 1}</span>
                <span>{t}</span>
              </li>
            ))}
          </ol>
          <div className="mt-5 rounded-xl bg-white/5 p-3 text-[11px] text-slate-300 ring-1 ring-white/10">
            Model note: score blends the trained ML model with operational signals for a more actionable demo output.
          </div>
        </div>
      </div>

      <div className="mt-6 card p-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">My assigned deliveries</h2>
            <p className="mt-1 text-sm text-slate-500">Orders assigned by Operations. Set conditions and predict risk before each attempt.</p>
          </div>
          <div className="text-xs text-slate-500">{mine.length} order(s)</div>
        </div>

        {mine.length === 0 && (
          <div className="mt-6 rounded-2xl border-2 border-dashed border-slate-200 bg-slate-50/70 p-10 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-slate-400 shadow-sm ring-1 ring-slate-200">
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M9 17H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h9l4 4v6a2 2 0 0 1-2 2h-1"/><circle cx="9" cy="17" r="2"/><circle cx="16" cy="17" r="2"/></svg>
            </div>
            <div className="mt-4 text-base font-semibold text-slate-800">No deliveries assigned yet</div>
            <p className="mt-1 text-sm text-slate-500">Ask Operations to assign an undelivered order to <span className="font-semibold text-slate-700">{agentId}</span>.</p>
            <Link to="/ops" className="btn-primary mt-5">Go to Operations</Link>
          </div>
        )}

        <div className="mt-5 space-y-4">
          {mine.map((d, idx) => {
            const ctx = getCtx(d.id);
            const high = d.prediction?.decision === "prevent";
            const orderId = d.orderId || d.order_id;
            return (
              <div key={d.id} className={`rounded-2xl border p-5 transition-all duration-300 hover:shadow-md animate-fade-up ${high ? "border-amber-200 bg-amber-50/30" : "border-slate-200 bg-white"}`} style={{ animationDelay: `${idx * 40}ms` }}>
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-lg font-bold text-slate-900">{orderId}</span>
                      <span className={`pill ${d.status==='handled'?'bg-slate-100 text-slate-600': d.status==='scored'?'bg-amber-100 text-amber-800':'bg-brand-100 text-brand-700'}`}>{d.status}</span>
                      {d.order?.final_status === 'failed_final' && <span className="pill bg-red-100 text-red-700">previously failed</span>}
                    </div>
                    <div className="mt-2 text-sm text-slate-700">{d.order?.city} / {d.order?.area} · <span className="font-medium">{d.order?.category}</span></div>
                    <div className="mt-2 flex flex-wrap gap-2 text-xs">
                      <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-600"><span className="text-slate-400">Address</span> {d.order?.address_id}</span>
                      <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-600"><span className="text-slate-400">Attempts so far</span> {d.order?.n_attempts}</span>
                      <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-600"><span className="text-slate-400">Order status</span> {d.order?.final_status}</span>
                    </div>
                  </div>
                  <div className="text-xs text-slate-400">Assigned {d.created_at ? new Date(d.created_at).toLocaleString() : (d.createdAt ? new Date(d.createdAt).toLocaleString() : "")}</div>
                </div>

                <div className="mt-5 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <div className="text-sm font-semibold text-slate-800">Delivery conditions</div>
                    <div className="text-[11px] text-slate-500">Pickup time = prediction time</div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-3">
                    <label className="block"><span className="label">Weather (now)</span>
                      <select value={ctx.weather} onChange={(e)=>setCtx(d.id,{weather:e.target.value})} className="input">
                        {["Sunny","Cloudy","Windy","Fog","Stormy","Sandstorms"].map(v=><option key={v}>{v}</option>)}
                      </select></label>
                    <label className="block"><span className="label">Traffic (now)</span>
                      <select value={ctx.traffic} onChange={(e)=>setCtx(d.id,{traffic:e.target.value})} className="input">
                        {["Low","Medium","High","Jam"].map(v=><option key={v}>{v}</option>)}
                      </select></label>
                    <label className="block"><span className="label">Pickup / attempt hour</span>
                      <input type="number" min="0" max="23" value={ctx.attempt_hour} onChange={(e)=>setCtx(d.id,{attempt_hour:e.target.value})} className="input" /></label>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <button onClick={() => predict(d)} disabled={busy===d.id} className="btn-primary">
                      {busy===d.id ? (
                        <><span className="mr-2 inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />Scoring...</>
                      ) : "Predict failure risk"}
                    </button>
                    {d.status !== "handled" && <button onClick={() => markHandled(d)} className="btn-secondary">Mark handled</button>}
                  </div>
                </div>

                {d.prediction && (
                  <div className="mt-4 animate-fade-in">
                    <PredictResult result={d.prediction} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </Layout>
  );
}
