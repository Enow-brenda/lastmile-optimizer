import { useMemo, useState } from "react";
import { api } from "../api";
import { number, vehicleIcon, vehicleLabel } from "../lib";
import AppChrome from "./AppChrome";
import Icon from "./Icon";
import RouteMap from "./RouteMap";
import SuccessRing from "./SuccessRing";

const OUTCOME_KEY = "lastmile.driver.outcomes.v1";

const readOutcomes = () => {
  try {
    return JSON.parse(localStorage.getItem(OUTCOME_KEY)) || {};
  } catch {
    return {};
  }
};

const VERDICT = {
  Low: {
    tone: "good", icon: "smile", title: "This one should go smoothly",
    sub: "Good chance the customer will be there.",
    tips: ["Follow the route shown on the map", "Greet the customer and hand over the parcel", "Mark it as delivered when done"],
  },
  Medium: {
    tone: "warn", icon: "meh", title: "This one could be tricky",
    sub: "A small heads-up will help a lot.",
    tips: ["Call or message the customer before arriving", "Confirm the exact drop-off spot", "Keep the customer updated on your arrival"],
  },
  High: {
    tone: "bad", icon: "frown", title: "This one is likely to fail",
    sub: "Prepare before you leave.",
    tips: ["Call the customer before you leave the store", "Confirm the address or a nearby landmark", "Leave extra time in case you have to wait"],
  },
};

const attemptNumber = (d) => d.attempt_number ?? d.attempt_no ?? d.features?.attempt_number ?? 1;
const greeting = () => {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
};

export default function DriverDashboard({ data, agentId, loading, error, refresh, onLogout }) {
  const [selectedId, setSelectedId] = useState(null);
  const [scores, setScores] = useState({});
  const [outcomes, setOutcomes] = useState(readOutcomes);
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState(null);

  const agent = (data?.drivers || []).find((d) => d.agent_id === agentId) || null;
  const mine = useMemo(() => (data?.deliveries || []).filter((d) => d.assigned_to === agentId), [data, agentId]);
  const pending = mine.filter((d) => !outcomes[d.delivery_id]);
  const done = mine.filter((d) => outcomes[d.delivery_id]);
  const delivered = done.filter((d) => outcomes[d.delivery_id] === "delivered").length;
  const selected = pending.find((d) => d.delivery_id === selectedId) || pending[0] || null;
  const score = selected ? scores[selected.delivery_id] : null;
  const verdict = score ? VERDICT[score.risk_band] || VERDICT.Low : null;
  const progress = mine.length ? Math.round((done.length / mine.length) * 100) : 0;

  const save = (next) => {
    setOutcomes(next);
    try {
      localStorage.setItem(OUTCOME_KEY, JSON.stringify(next));
    } catch {
      /* keep in memory */
    }
  };
  const mark = (status) => selected && save({ ...outcomes, [selected.delivery_id]: status });
  const undo = (id) => {
    const next = { ...outcomes };
    delete next[id];
    save(next);
  };

  const predict = async () => {
    if (!selected) return;
    setPredicting(true);
    setPredictError(null);
    try {
      const result = await api.predictDelivery(selected.delivery_id, agentId);
      setScores((cur) => ({ ...cur, [selected.delivery_id]: result }));
    } catch (err) {
      setPredictError({ id: selected.delivery_id, message: err.message });
    } finally {
      setPredicting(false);
    }
  };

  return (
    <AppChrome role="driver" subtitle={agentId} onLogout={onLogout} onRefresh={refresh} loading={loading}>
      {!data ? (
        <div className="center-card">
          <div className="loader" />
          <h2>{loading ? "Loading your deliveries…" : "Something went wrong"}</h2>
          {error && <p>{error}</p>}
          {error && <button type="button" className="btn btn-primary" onClick={refresh}>Try again</button>}
        </div>
      ) : (
        <>
          <section className="hero">
            <div className="blob b1" /><div className="blob b2" />
            <div className="hero-main">
              <span className="hero-avatar"><Icon name={vehicleIcon(agent?.vehicle)} size={38} /></span>
              <div>
                <p className="hero-kicker">{greeting()}</p>
                <h1>{agentId}</h1>
                <p className="hero-meta">
                  <span>{agent ? vehicleLabel(agent.vehicle) : "Driver"}</span>
                  {agent?.agent_rating ? <span><Icon name="star" size={14} /> {agent.agent_rating.toFixed(1)}</span> : null}
                  {agent?.experience_years ? <span>{agent.experience_years.toFixed(1)} yrs experience</span> : null}
                </p>
              </div>
            </div>
            <div className="hero-stats">
              <div><strong>{pending.length}</strong><small>To deliver</small></div>
              <div><strong>{delivered}</strong><small>Delivered</small></div>
              <div className="hero-progress">
                <div className="bar"><i style={{ width: `${progress}%` }} /></div>
                <small>{progress}% of today done</small>
              </div>
            </div>
          </section>

          {pending.length === 0 ? (
            <div className="center-card">
              <span className="big-icon"><Icon name={mine.length ? "trophy" : "package"} size={44} /></span>
              <h2>{mine.length ? "All done for now!" : "No deliveries yet"}</h2>
              <p>{mine.length ? "Great work. New deliveries will appear here." : "Deliveries given by operations will appear here."}</p>
              <button type="button" className="btn btn-primary" onClick={refresh}>Check again</button>
            </div>
          ) : (
            <div className="driver-layout">
              <aside className="list-col">
                <h2 className="section-title">Your deliveries <span className="count">{pending.length}</span></h2>
                <div className="delivery-list">
                  {pending.map((d, i) => {
                    const s = scores[d.delivery_id];
                    const v = s ? VERDICT[s.risk_band] || VERDICT.Low : null;
                    return (
                      <button
                        type="button"
                        key={d.delivery_id}
                        style={{ animationDelay: `${i * 60}ms` }}
                        className={`delivery-item rise ${d.delivery_id === selected?.delivery_id ? "active" : ""}`}
                        onClick={() => setSelectedId(d.delivery_id)}
                      >
                        <span className="order-no">{i + 1}</span>
                        <span className="delivery-text">
                          <strong>{d.order_id}</strong>
                          <small><Icon name="pin" size={12} /> {d.zone_id || "Drop-off"}</small>
                          <span className="mini-row">
                            <em>{number(d.distance_km, 1)} km</em>
                            <em>{number(d.planned_duration_min || d.duration_min, 0)} min</em>
                            <em>Attempt #{attemptNumber(d)}</em>
                          </span>
                        </span>
                        {v ? <span className={`face ${v.tone}`}><Icon name={v.icon} size={28} /></span> : <Icon name="chevron" size={18} />}
                      </button>
                    );
                  })}
                </div>

                {done.length > 0 && (
                  <>
                    <h3 className="sub-title">Done today</h3>
                    <div className="delivery-list">
                      {done.map((d) => (
                        <div className="delivery-item done" key={d.delivery_id}>
                          <span className={`order-no ${outcomes[d.delivery_id]}`}>
                            <Icon name={outcomes[d.delivery_id] === "delivered" ? "check" : "close"} size={16} />
                          </span>
                          <span className="delivery-text">
                            <strong>{d.order_id}</strong>
                            <small>{outcomes[d.delivery_id] === "delivered" ? "Delivered" : "Not delivered"}</small>
                          </span>
                          <button type="button" className="link" onClick={() => undo(d.delivery_id)}>Undo</button>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </aside>

              <section className="detail" key={selected.delivery_id}>
                <div className="card map-card rise">
                  <div className="card-head">
                    <div>
                      <h2 className="card-title">{selected.order_id}</h2>
                      <p className="muted">Your route for this delivery</p>
                    </div>
                    <span className="chip">Attempt #{attemptNumber(selected)}</span>
                  </div>
                  <RouteMap delivery={selected} />
                  <div className="trip">
                    <div className="trip-stop">
                      <span className="dot pickup">A</span>
                      <div><small>Pick up</small><strong>Store</strong></div>
                    </div>
                    <div className="trip-line"><span>{number(selected.distance_km, 1)} km</span></div>
                    <div className="trip-stop">
                      <span className="dot drop">B</span>
                      <div><small>Drop off</small><strong>{selected.zone_id || "Customer"}</strong></div>
                    </div>
                  </div>
                </div>

                <div className={`card predict-card rise ${verdict ? verdict.tone : ""}`}>
                  {!score ? (
                    <div className="predict-empty">
                      <span className="predict-emoji"><Icon name="spark" size={42} /></span>
                      <div>
                        <h2>Will this delivery succeed?</h2>
                        <p>We already know the details of this delivery. Tap the button to find out what to expect.</p>
                      </div>
                    </div>
                  ) : (
                    <div className="predict-result">
                      <SuccessRing value={1 - score.probability_failure} tone={verdict.tone} />
                      <div className="predict-info">
                        <span className={`verdict-badge ${verdict.tone}`}><Icon name={verdict.icon} size={15} /> {score.risk_band === "Low" ? "Low risk" : score.risk_band === "Medium" ? "Medium risk" : "High risk"}</span>
                        <h2>{verdict.title}</h2>
                        <p>{verdict.sub}</p>
                        <ul className="tips">
                          {verdict.tips.map((t) => (
                            <li key={t}><span><Icon name="check" size={13} strokeWidth={3} /></span>{t}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}

                  {predictError?.id === selected.delivery_id && (
                    <p className="notice error"><Icon name="alert" size={16} /> {predictError.message}</p>
                  )}

                  <button type="button" className="btn btn-primary big wide" onClick={predict} disabled={predicting}>
                    <Icon name={predicting ? "refresh" : "zap"} size={20} className={predicting ? "spin" : ""} />
                    {predicting ? "Checking…" : score ? "Check again" : "Predict this delivery"}
                  </button>
                </div>

                <div className="outcome-row rise">
                  <button type="button" className="btn btn-green" onClick={() => mark("delivered")}>
                    <Icon name="check" size={18} /> Mark as delivered
                  </button>
                  <button type="button" className="btn btn-red-soft" onClick={() => mark("failed")}>
                    <Icon name="close" size={18} /> Could not deliver
                  </button>
                </div>
              </section>
            </div>
          )}
        </>
      )}
    </AppChrome>
  );
}
