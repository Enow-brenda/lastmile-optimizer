export const FEATURE_LABELS = {
  store_drop_distance_km: "Store → drop distance",
  zone_attempt_count: "Zone attempt volume",
  zone_primary_attempts: "Zone primary attempts",
  cell_area_km2: "Zone area",
  zone_attempt_density_per_km2: "Zone attempt density",
  zone_primary_density_per_km2: "Primary attempt density",
  route_stop_count: "Route stop count",
  route_planned_distance_km: "Planned route distance",
  route_planned_duration_min: "Planned route duration",
  is_synthetic: "Synthetic feature flag",
};

export const FEATURE_UNITS = {
  store_drop_distance_km: "km",
  zone_attempt_count: "attempts",
  zone_primary_attempts: "attempts",
  cell_area_km2: "km²",
  zone_attempt_density_per_km2: "/km²",
  zone_primary_density_per_km2: "/km²",
  route_stop_count: "stops",
  route_planned_distance_km: "km",
  route_planned_duration_min: "min",
  is_synthetic: "",
};

export const VEHICLE_LABELS = {
  motorcycle: "Motorcycle",
  scooter: "Scooter",
  van: "Van",
  bicycle: "Bicycle",
};

export const riskMeta = {
  Low: { color: "#1fd1a5", soft: "rgba(31, 209, 165, 0.14)", label: "Low risk" },
  Medium: { color: "#f4a261", soft: "rgba(244, 162, 97, 0.14)", label: "Medium risk" },
  High: { color: "#ef476f", soft: "rgba(239, 71, 111, 0.14)", label: "High risk" },
};

export function riskFor(value) {
  if (value == null) return riskMeta.Low;
  if (value < 0.3) return riskMeta.Low;
  if (value < 0.6) return riskMeta.Medium;
  return riskMeta.High;
}

export function pct(value, digits = 1) {
  if (value == null || Number.isNaN(Number(value))) return "—";
  return `${(Number(value) * 100).toFixed(digits)}%`;
}

export function number(value, digits = 0) {
  if (value == null || Number.isNaN(Number(value))) return "—";
  return Number(value).toLocaleString(undefined, {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  });
}

export function shortTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function dateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function timeAgo(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

export function vehicleLabel(value) {
  return VEHICLE_LABELS[value] || value || "Agent";
}

export function initials(agentId) {
  return (agentId || "AG").slice(-2);
}

export function featureValue(key, value) {
  if (key === "is_synthetic") return Number(value) ? "Yes" : "No";
  const digits =
    key.includes("distance") || key.includes("duration") ? 1 : key.includes("area") ? 1 : 0;
  return `${number(value, digits)} ${FEATURE_UNITS[key] || ""}`.trim();
}

export function vehicleIcon(value) {
  return value === "van" ? "truck" : "bike";
}
