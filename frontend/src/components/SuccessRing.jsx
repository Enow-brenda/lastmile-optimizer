import { pct } from "../lib";

const COLORS = { good: "#16a34a", warn: "#f97316", bad: "#e11d48" };

export default function SuccessRing({ value, tone = "good", size = 168 }) {
  const r = 70;
  const c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(1, value ?? 0));
  return (
    <div className="ring" style={{ width: size, height: size }}>
      <svg viewBox="0 0 180 180" width={size} height={size}>
        <circle cx="90" cy="90" r={r} className="ring-track" />
        <circle
          cx="90" cy="90" r={r}
          className="ring-bar"
          stroke={COLORS[tone]}
          strokeDasharray={c}
          strokeDashoffset={c * (1 - v)}
          style={{ "--c": c }}
          transform="rotate(-90 90 90)"
        />
      </svg>
      <div className="ring-center">
        <strong style={{ color: COLORS[tone] }}>{pct(v, 0)}</strong>
        <small>chance of success</small>
      </div>
    </div>
  );
}
