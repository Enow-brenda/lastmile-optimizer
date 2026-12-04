import { useMemo, useState } from "react";
import { api } from "../api";
import { number, vehicleIcon, vehicleLabel } from "../lib";
import AppChrome from "./AppChrome";
import Icon from "./Icon";
import RouteMap from "./RouteMap";

function Stat({ icon, label, value, tone }) {
  return (
    <div className={`stat ${tone}`}>
      <span className="stat-icon"><Icon name={icon} size={24} /></span>
      <div><strong>{value}</strong><small>{label}</small></div>
    </div>
  );
}

export default function OperationsDashboard({ data, loading, error, refresh, onLogout }) {
  const [tab, setTab] = useState("pending");
  const [selectedId, setSelectedId] = useState(null);
  const [choice, setChoice] = useState({});
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState(null);

  const drivers = data?.drivers || [];
  const deliveries = data?.deliveries || [];
  const pending = deliveries.filter((d) => !d.assigned_to);
  const assigned = deliveries.filter((d) => d.assigned_to);
  const shown = tab === "pending" ? pending : assigned;
  const selected = shown.find((d) => d.delivery_id === selectedId) || shown[0] || null;

  const load = useMemo(() => {
    const m = {};
    assigned.forEach((d) => { m[d.assigned_to] = (m[d.assigned_to] || 0) + 1; });
    return m;
  }, [assigned]);
  const maxLoad = Math.max(1, ...Object.values(load));

  const notify = (tone, message) => {
    setToast({ tone, message });
    setTimeout(() => setToast(null), 3500);
  };

  const run = async (fn, okMessage) => {
    setBusy(true);
    try {
      await fn();
      notify("success", okMessage);
      await refresh();
    } catch (err) {
      notify("error", err.message);
    } finally {
      setBusy(false);
    }
  };

  const assign = (d) => {
    const agentId = choice[d.delivery_id] || drivers[0]?.agent_id;
    if (agentId) run(() => api.assign(d.delivery_id, agentId), `${d.order_id} given to ${agentId}`);
  };
  const release = (d) => run(() => api.release(d.delivery_id), `${d.order_id} is waiting again`);

  return (
    <AppChrome role="operations" subtitle="Dispatch" onLogout={onLogout} onRefresh={refresh} loading={loading}>
      {!data ? (
        <div className="center-card">
          <div className="loader" />
          <h2>{loading ? "Loading…" : "Something went wrong"}</h2>
          {error && <p>{error}</p>}
          {error && <button type="button" className="btn btn-primary" onClick={refresh}>Try again</button>}
        </div>
      ) : (
        <>
          <section className="hero ops">
            <div className="blob b1" /><div className="blob b2" />
            <div className="hero-main">
              <span className="hero-avatar"><Icon name="clipboard" size={38} /></span>
              <div>
                <p className="hero-kicker">Dispatch board</p>
                <h1>Give deliveries to your drivers</h1>
                <p className="hero-meta">Pick a delivery, choose a driver, tap Assign. It's that easy.</p>
              </div>
            </div>
          </section>

          <div className="stats">
            <Stat icon="package" label="Total deliveries" value={deliveries.length} tone="blue" />
            <Stat icon="clock" label="Waiting for a driver" value={pending.length} tone="orange" />
            <Stat icon="route" label="On the road" value={assigned.length} tone="green" />
            <Stat icon="user" label="Drivers" value={drivers.length} tone="pink" />
          </div>

          <div className="ops-layout">
            <aside className="list-col">
              <div className="tabs">
                <button type="button" className={tab === "pending" ? "active" : ""} onClick={() => setTab("pending")}>
                  Waiting <b>{pending.length}</b>
                </button>
                <button type="button" className={tab === "assigned" ? "active" : ""} onClick={() => setTab("assigned")}>
                  With drivers <b>{assigned.length}</b>
                </button>
              </div>

              {shown.length === 0 ? (
                <div className="empty">
                  <span className="empty-icon"><Icon name={tab === "pending" ? "trophy" : "inbox"} size={34} /></span>
                  <p>{tab === "pending" ? "Every delivery has a driver." : "Nothing has been given out yet."}</p>
                </div>
              ) : (
                <div className="delivery-list">
                  {shown.map((d, i) => (
                    <div
                      key={d.delivery_id}
                      style={{ animationDelay: `${i * 50}ms` }}
                      className={`delivery-item stack rise ${d.delivery_id === selected?.delivery_id ? "active" : ""}`}
                      onClick={() => setSelectedId(d.delivery_id)}
                    >
                      <div className="row">
                        <span className="order-no"><Icon name="package" size={16} /></span>
                        <span className="delivery-text">
                          <strong>{d.order_id}</strong>
                          <small><Icon name="pin" size={12} /> {d.zone_id || "Drop-off"}</small>
                          <span className="mini-row">
                            <em>{number(d.distance_km, 1)} km</em>
                            <em>{number(d.planned_duration_min || d.duration_min, 0)} min</em>
                          </span>
                        </span>
                      </div>
                      <div className="assign-row" onClick={(e) => e.stopPropagation()}>
                        {tab === "pending" ? (
                          <>
                            <select
                              value={choice[d.delivery_id] || drivers[0]?.agent_id || ""}
                              onChange={(e) => setChoice((c) => ({ ...c, [d.delivery_id]: e.target.value }))}
                            >
                              {drivers.map((a) => (
                                <option key={a.agent_id} value={a.agent_id}>{a.agent_id} · {vehicleLabel(a.vehicle)}</option>
                              ))}
                            </select>
                            <button type="button" className="btn btn-primary" disabled={busy} onClick={() => assign(d)}>Assign</button>
                          </>
                        ) : (
                          <>
                            <span className="chip"><Icon name="bike" size={14} /> {d.assigned_to}</span>
                            <button type="button" className="btn btn-light" disabled={busy} onClick={() => release(d)}>Take back</button>
                          </>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </aside>

            <section className="detail">
              <div className="card map-card">
                <div className="card-head">
                  <div>
                    <h2 className="card-title">{selected ? selected.order_id : "Map"}</h2>
                    <p className="muted">{selected ? "Route for the selected delivery" : "Select a delivery to see it here"}</p>
                  </div>
                  {selected?.assigned_to && <span className="chip"><Icon name="bike" size={14} /> {selected.assigned_to}</span>}
                </div>
                <RouteMap
                  key={selected?.delivery_id || "none"}
                  delivery={selected}
                  others={shown}
                  onSelect={(d) => setSelectedId(d.delivery_id)}
                  height={420}
                />
              </div>

              <div className="card">
                <h2 className="card-title">Your drivers</h2>
                <div className="roster">
                  {drivers.map((a) => (
                    <div className="roster-item" key={a.agent_id}>
                      <span className="roster-avatar"><Icon name={vehicleIcon(a.vehicle)} size={24} /></span>
                      <div className="roster-text">
                        <strong>{a.agent_id}</strong>
                        <small>{vehicleLabel(a.vehicle)}{a.agent_rating ? <> · <Icon name="star" size={11} /> {a.agent_rating.toFixed(1)}</> : null}</small>
                        <div className="bar"><i style={{ width: `${((load[a.agent_id] || 0) / maxLoad) * 100}%` }} /></div>
                      </div>
                      <span className="load">{load[a.agent_id] || 0}</span>
                    </div>
                  ))}
                </div>
              </div>
            </section>
          </div>
        </>
      )}

      {toast && (
        <div className={`toast ${toast.tone}`}>
          <Icon name={toast.tone === "success" ? "check" : "alert"} size={18} /> {toast.message}
        </div>
      )}
    </AppChrome>
  );
}
