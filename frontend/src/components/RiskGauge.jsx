import { pct, riskFor } from "../lib";

export default function RiskGauge({ probability, band, size = 210 }) {
  const value = probability == null ? 0 : Math.max(0, Math.min(1, probability));
  const radius = 82;
  const circumference = 2 * Math.PI * radius;
  const meta = riskFor(value);

  return (
    <div className={`risk-gauge ${band ? `risk-${band.toLowerCase()}` : ""}`} style={{ width: size }}>
      <svg viewBox="0 0 200 200" width={size} height={size}>
        <defs>
          <linearGradient id="gauge-glow" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor={meta.color} stopOpacity="0.95" />
            <stop offset="100%" stopColor={meta.color} stopOpacity="0.45" />
          </linearGradient>
          <filter id="gauge-blur">
            <feGaussianBlur stdDeviation="5" />
          </filter>
        </defs>
        <circle cx="100" cy="100" r={radius} className="gauge-track" />
        <circle
          cx="100"
          cy="100"
          r={radius}
          className="gauge-progress"
          stroke="url(#gauge-glow)"
          strokeDasharray={`${circumference * value} ${circumference}`}
          style={{ filter: `drop-shadow(0 0 8px ${meta.color}66)` }}
        />
        <circle
          cx="100"
          cy="100"
          r="61"
          fill={meta.soft}
          stroke={meta.color}
          strokeOpacity="0.2"
          filter="url(#gauge-blur)"
        />
      </svg>
      <div className="gauge-center">
        <span className="gauge-kicker">Failure risk</span>
        <strong style={{ color: meta.color }}>{pct(value)}</strong>
        <span className="gauge-band" style={{ color: meta.color }}>
          {band || meta.label}
        </span>
      </div>
      <span className="gauge-min">0%</span>
      <span className="gauge-max">100%</span>
    </div>
  );
}
