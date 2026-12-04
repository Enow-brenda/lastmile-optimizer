import { useMemo } from "react";
import { number, pct } from "../lib";
import AppChrome from "./AppChrome";
import Icon from "./Icon";

const pick = (obj, ...keys) => {
  for (const k of keys) if (obj?.[k] != null) return obj[k];
  return null;
};

function Metric({ label, hint, value, tone }) {
  const missing = value == null;
  return (
    <div className={`metric ${tone}`}>
      <small>{label}</small>
      <strong>{missing ? "—" : pct(value, 1)}</strong>
      <span>{missing ? "Not reported by the API" : hint}</span>
      {!missing && <div className="bar"><i style={{ width: `${Math.round(value * 100)}%` }} /></div>}
    </div>
  );
}

function Empty({ icon = "info", title, text }) {
  return (
    <div className="empty-block">
      <span className="empty-icon"><Icon name={icon} size={26} /></span>
      <strong>{title}</strong>
      <p>{text}</p>
    </div>
  );
}

function readMatrix(m) {
  if (!m) return null;
  const c = m.confusion_matrix;
  if (Array.isArray(c) && c.length === 2 && Array.isArray(c[0])) {
    return { tn: c[0][0], fp: c[0][1], fn: c[1][0], tp: c[1][1] };
  }
  if (c && typeof c === "object" && !Array.isArray(c)) {
    const t = { tn: pick(c, "tn", "true_negative"), fp: pick(c, "fp", "false_positive"), fn: pick(c, "fn", "false_negative"), tp: pick(c, "tp", "true_positive") };
    if (Object.values(t).every((v) => v != null)) return t;
  }
  const t = { tn: m.tn, fp: m.fp, fn: m.fn, tp: m.tp };
  return Object.values(t).every((v) => v != null) ? t : null;
}

export default function ModelDashboard({ data, loading, error, refresh, onLogout }) {
  const meta = data?.meta || {};
  const kpis = data?.kpis || {};
  const m = meta.model_metrics || meta.model || null;
  const predictions = useMemo(() => data?.predictions || [], [data]);

  const name = pick(meta, "model_name") || pick(m, "model_name", "name");
  const threshold = pick(m, "threshold", "decision_threshold");
  const matrix = readMatrix(m);
  const matrixTotal = matrix ? matrix.tn + matrix.fp + matrix.fn + matrix.tp : 0;

  const dist = useMemo(() => {
    const d = { Low: 0, Medium: 0, High: 0 };
    predictions.forEach((p) => {
      if (d[p.risk_band] != null) d[p.risk_band] += 1;
    });
    return d;
  }, [predictions]);
  const distMax = Math.max(1, ...Object.values(dist));

  return (
    <AppChrome role="model" subtitle="Model" onLogout={onLogout} onRefresh={refresh} loading={loading}>
      {!data ? (
        <div className="center-card">
          <div className="loader" />
          <h2>{loading ? "Loading model results…" : "Something went wrong"}</h2>
          {error && <p>{error}</p>}
          {error && <button type="button" className="btn btn-primary" onClick={refresh}>Try again</button>}
        </div>
      ) : (
        <>
          <section className="hero violet">
            <div className="blob b1" /><div className="blob b2" />
            <div className="hero-main">
              <span className="hero-avatar"><Icon name="cpu" size={38} /></span>
              <div>
                <p className="hero-kicker">Model performance</p>
                <h1>{name || "Delivery failure model"}</h1>
                <p className="hero-meta">
                  <span>Predicts: a failed delivery attempt</span>
                  {threshold != null && <span>Decision threshold {pct(threshold, 0)}</span>}
                </p>
              </div>
            </div>
          </section>

          <section>
            <h2 className="section-title">How good are the predictions?</h2>
            <p className="muted section-sub">Measured on past deliveries where the real result is known.</p>
            <div className="metrics">
              <Metric label="Precision" hint="Of the deliveries flagged as risky, how many really failed" value={pick(m, "precision")} tone="blue" />
              <Metric label="Recall" hint="Of all the deliveries that failed, how many were caught" value={pick(m, "recall")} tone="orange" />
              <Metric label="F1-score" hint="Balance between precision and recall" value={pick(m, "f1", "f1_score")} tone="green" />
              <Metric label="ROC-AUC" hint="Ability to rank risky above safe deliveries" value={pick(m, "roc_auc")} tone="pink" />
              <Metric label="PR-AUC" hint="Quality on the rare failed deliveries" value={pick(m, "pr_auc") ?? kpis.pr_auc ?? null} tone="violet" />
            </div>
          </section>

          <div className="model-grid">
            <div className="card">
              <h2 className="card-title">Confusion matrix</h2>
              <p className="muted">What the model said versus what really happened.</p>
              {matrix ? (
                <div className="matrix">
                  <span className="axis top1">Predicted: OK</span>
                  <span className="axis top2">Predicted: Failed</span>
                  <span className="axis side1">Actual: OK</span>
                  <span className="axis side2">Actual: Failed</span>
                  {[
                    ["tn", "Correct", "good", matrix.tn],
                    ["fp", "False alarm", "warn", matrix.fp],
                    ["fn", "Missed failure", "bad", matrix.fn],
                    ["tp", "Caught failure", "good", matrix.tp],
                  ].map(([k, label, tone, v]) => (
                    <div key={k} className={`cell ${tone}`}>
                      <strong>{number(v)}</strong>
                      <small>{label}</small>
                      <em>{matrixTotal ? pct(v / matrixTotal, 1) : ""}</em>
                    </div>
                  ))}
                </div>
              ) : (
                <Empty icon="grid" title="Confusion matrix not available" text="The API did not return confusion matrix counts. Add them to the model metrics to show this chart." />
              )}
            </div>

            <div className="card">
              <h2 className="card-title">Prediction distribution</h2>
              <p className="muted">How the scored deliveries were rated.</p>
              {predictions.length === 0 ? (
                <Empty icon="chart" title="No predictions yet" text="Scores appear here once drivers start predicting their deliveries." />
              ) : (
                <div className="dist">
                  {[["Low", "good", "Low risk"], ["Medium", "warn", "Medium risk"], ["High", "bad", "High risk"]].map(([k, tone, label]) => (
                    <div className="dist-row" key={k}>
                      <span className={`dist-label ${tone}`}><Icon name={k === "Low" ? "smile" : k === "Medium" ? "meh" : "frown"} size={16} /> {label}</span>
                      <div className="dist-bar"><i className={tone} style={{ width: `${(dist[k] / distMax) * 100}%` }} /></div>
                      <b>{dist[k]}</b>
                    </div>
                  ))}
                  <p className="muted">{predictions.length} predictions recorded</p>
                </div>
              )}
            </div>
          </div>

          <div className="model-grid">
            <div className="card">
              <h2 className="card-title">Actual versus predicted</h2>
              <p className="muted">Comparing each prediction with the real delivery result.</p>
              <Empty icon="history" title="Waiting for recorded outcomes" text="This needs the backend to store the result drivers report for each delivery, next to the original prediction." />
            </div>

            <div className="card note-card">
              <span className="note-icon"><Icon name="info" size={22} /></span>
              <h2 className="card-title">Two different numbers</h2>
              <p>
                The <strong>delivery success rate</strong> tells you how operations are doing. The <strong>model metrics</strong> above tell you how well the predictions work. A high success rate does not mean the model is accurate.
              </p>
              {kpis.primary_failure_rate != null && (
                <div className="note-stat">
                  <small>Historical failure rate (operations)</small>
                  <strong>{pct(kpis.primary_failure_rate)}</strong>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </AppChrome>
  );
}
