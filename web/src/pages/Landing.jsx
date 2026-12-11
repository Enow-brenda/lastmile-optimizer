import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import Layout from "../components/Layout.jsx";
import { api } from "../api.js";
import { DEMO_AGENTS } from "../demoAgents.js";

function Stat({ label, value, tone = "text-slate-900" }) {
  return (
    <div className="rounded-2xl border border-white/70 bg-white/70 px-4 py-3 backdrop-blur">
      <div className={`text-xl font-extrabold ${tone}`}>{value}</div>
      <div className="mt-0.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</div>
    </div>
  );
}

export default function Landing() {
  const nav = useNavigate();
  const [health, setHealth] = useState(null);
  const [selected, setSelected] = useState(DEMO_AGENTS[0].agent_id);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.health()
      .then((h) => setHealth(h))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);
  const selectedAgent = useMemo(() => DEMO_AGENTS.find((a) => a.agent_id === selected), [selected]);

  return (
    <Layout>
      <div className="mx-auto max-w-6xl">
        <div className="grid gap-8 lg:grid-cols-2 lg:items-center">
          <div className="animate-fade-up">
            <div className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white/80 px-3 py-1.5 text-xs font-semibold text-brand-700 shadow-sm">
              <span className={`h-2 w-2 rounded-full ${health ? "bg-emerald-500 animate-pulse-soft" : loading ? "bg-amber-400" : "bg-red-400"}`} />
              Groupe 7 · INF5049 · LastMile Optimizer
            </div>
            <h1 className="mt-5 text-4xl font-extrabold leading-[1.1] tracking-tight text-slate-900 sm:text-5xl">
              Predict delivery failures
              <span className="block bg-gradient-to-r from-brand-600 to-emerald-500 bg-clip-text text-transparent">before the attempt.</span>
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-slate-600">
              Assign orders, score failure risk in real time, and help drivers act before a failed delivery happens. Built on Spark/Sedona features, a calibrated ML model, and a live FastAPI service.
            </p>

            <div className="mt-6 flex flex-wrap gap-2">
              {["Spark + Sedona geo features", "Calibrated ML risk model", "FastAPI scoring", "React operations UI"].map((t) => (
                <span key={t} className="rounded-full border border-slate-200 bg-white/80 px-3 py-1.5 text-xs font-medium text-slate-600 shadow-sm">{t}</span>
              ))}
            </div>

            <div className="mt-7 grid grid-cols-3 gap-3 max-w-md">
              <Stat label="Demo drivers" value="5" tone="text-brand-700" />
              <Stat label="Risk zones" value="Live map" tone="text-slate-900" />
              <Stat label="API status" value={health ? "Online" : loading ? "..." : "Offline"} tone={health ? "text-emerald-600" : "text-amber-600"} />
            </div>

            {health && (
              <div className="mt-4 inline-flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800 ring-1 ring-emerald-200">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                API online · model {health.model} · decision threshold {health.tau}
              </div>
            )}
            {error && (
              <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                API not reachable: {error}. Start it with <code className="rounded bg-red-100 px-1">uvicorn api.main:app --reload --port 8000</code>.
              </div>
            )}
          </div>

          <div className="relative animate-fade-up delay-2">
            <div className="absolute -inset-4 rounded-[2rem] bg-gradient-to-br from-brand-100/70 via-white to-emerald-100/60 blur-2xl" />
            <div className="relative card p-6">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-sm font-bold text-slate-900">Get started</div>
                  <div className="text-xs text-slate-500">Choose a workspace for the demo</div>
                </div>
                <div className="rounded-xl bg-brand-50 px-3 py-2 text-[11px] font-semibold text-brand-700">Live demo</div>
              </div>

              <div className="mt-5 space-y-4">
                <div className="group rounded-2xl border border-slate-200 bg-gradient-to-br from-white to-brand-50/40 p-5 transition-all duration-300 hover:-translate-y-1 hover:border-brand-200 hover:shadow-lg">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <div className="pill bg-brand-100 text-brand-700">Operations</div>
                      <h2 className="mt-3 text-lg font-bold text-slate-900">Operations dashboard</h2>
                      <p className="mt-1 text-sm leading-relaxed text-slate-600">See undelivered orders, assign them to a driver, and inspect risk zones and reconstructed routes.</p>
                    </div>
                    <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-brand-600 text-white shadow-lg shadow-brand-600/20">
                      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/></svg>
                    </div>
                  </div>
                  <button onClick={() => nav("/ops")} className="btn-primary mt-4 w-full">
                    Open Operations
                    <svg className="ml-2" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
                  </button>
                </div>

                <div className="group rounded-2xl border border-slate-200 bg-gradient-to-br from-white to-slate-50 p-5 transition-all duration-300 hover:-translate-y-1 hover:border-slate-300 hover:shadow-lg">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <div className="pill bg-slate-100 text-slate-700">Driver demo</div>
                      <h2 className="mt-3 text-lg font-bold text-slate-900">Driver interface</h2>
                      <p className="mt-1 text-sm leading-relaxed text-slate-600">Pick a demo driver, view assigned orders, enter conditions, and predict failure risk before attempting delivery.</p>
                    </div>
                    <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-slate-900 text-white shadow-lg shadow-slate-900/20">
                      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/></svg>
                    </div>
                  </div>

                  <label className="label mt-4">Demo driver account</label>
                  <select value={selected} onChange={(e) => setSelected(e.target.value)} className="input">
                    {DEMO_AGENTS.map((a) => (
                      <option key={a.agent_id} value={a.agent_id}>{a.agent_id} — {a.base_city} — {a.primary_vehicle} (rating {a.rating_mean})</option>
                    ))}
                  </select>

                  {selectedAgent && (
                    <div className="mt-3 flex flex-wrap gap-2 text-xs">
                      <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-700"><span className="text-slate-400">City</span> {selectedAgent.base_city}</span>
                      <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-700"><span className="text-slate-400">Vehicle</span> {selectedAgent.primary_vehicle}</span>
                      <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 text-slate-700"><span className="text-slate-400">Rating</span> {selectedAgent.rating_mean}</span>
                    </div>
                  )}

                  <button onClick={() => nav(`/driver/${selected}`)} className="btn-secondary mt-4 w-full">
                    Continue as {selected}
                    <svg className="ml-2" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {[
            { n: "01", title: "Assign", desc: "Operations selects an undelivered order and assigns it to a demo driver.", color: "from-brand-500 to-brand-700" },
            { n: "02", title: "Predict", desc: "Driver enters weather/traffic conditions and gets a failure-risk score before the attempt.", color: "from-amber-500 to-orange-600" },
            { n: "03", title: "Act", desc: "High risk triggers preventive action: confirm address, contact recipient, or reschedule.", color: "from-emerald-500 to-teal-600" },
          ].map((s, i) => (
            <div key={s.n} className={`card p-5 animate-fade-up delay-${i + 2}`}>
              <div className="flex items-center gap-3">
                <div className={`flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br ${s.color} text-sm font-bold text-white shadow-md`}>{s.n}</div>
                <div className="text-base font-bold text-slate-900">{s.title}</div>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-slate-600">{s.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </Layout>
  );
}
