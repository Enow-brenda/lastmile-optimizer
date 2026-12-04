import Icon from "./Icon";
import { pct, riskMeta, shortTime, timeAgo } from "../lib";

export default function HistoryPanel({ items = [], compact = false }) {
  return (
    <section className={`panel history-panel ${compact ? "compact" : ""}`}>
      <div className="panel-heading">
        <div>
          <span className="eyebrow">
            <Icon name="history" size={14} /> Prediction ledger
          </span>
          <h2>Recent model scores</h2>
        </div>
        <span className="panel-chip">{items.length} logged</span>
      </div>
      {items.length === 0 ? (
        <div className="empty-state small">
          <Icon name="spark" size={22} />
          <p>Run a delivery risk score and the audit trail will appear here.</p>
        </div>
      ) : (
        <div className="history-list">
          {items.map((item, index) => {
            const meta = riskMeta[item.risk_band] || riskMeta.Low;
            return (
              <article className="history-row" key={`${item.delivery_id || "score"}-${index}`}>
                <span
                  className="history-risk"
                  style={{ color: meta.color, background: meta.soft }}
                >
                  {item.risk_band || "Low"}
                </span>
                <div className="history-main">
                  <strong>{item.order_id || item.delivery_id || "Manual score"}</strong>
                  <span>
                    {item.agent_id || "Unassigned"} · {timeAgo(item.created_at)}
                  </span>
                </div>
                <div className="history-score">
                  <strong style={{ color: meta.color }}>{pct(item.probability_failure)}</strong>
                  <span>{shortTime(item.created_at)}</span>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
