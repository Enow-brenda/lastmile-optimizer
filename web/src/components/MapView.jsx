import { useEffect, useMemo } from "react";
import { MapContainer, TileLayer, CircleMarker, Popup, Polyline, Marker, Tooltip, Rectangle, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

function FitBounds({ points }) {
  const map = useMap();
  useEffect(() => {
    if (!points.length) return;
    const b = points.reduce(
      (acc, p) => {
        acc[0][0] = Math.min(acc[0][0], p[0]); acc[0][1] = Math.min(acc[0][1], p[1]);
        acc[1][0] = Math.max(acc[1][0], p[0]); acc[1][1] = Math.max(acc[1][1], p[1]);
        return acc;
      },
      [[90, 180], [-90, -180]]
    );
    if (b[0][0] <= b[1][0]) map.fitBounds(b, { padding: [28, 28], maxZoom: 14 });
  }, [points, map]);
  return null;
}

function colorFor(rate) {
  if (rate == null) return "#94a3b8";
  if (rate >= 0.2) return "#dc2626";
  if (rate >= 0.12) return "#f97316";
  if (rate >= 0.08) return "#eab308";
  return "#16a34a";
}

function numberIcon(n, kind = "stop", failed = false) {
  const bg = kind === "depot" ? "#0f766e" : failed ? "#dc2626" : "#1d4ed8";
  const size = kind === "depot" ? 28 : 24;
  const label = kind === "depot" ? "D" : String(n);
  return L.divIcon({
    className: "",
    html: `<div style="background:${bg};color:white;width:${size}px;height:${size}px;border-radius:999px;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;border:2px solid white;box-shadow:0 1px 4px rgba(0,0,0,.35)">${label}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

export default function MapView({ zones = [], routes = [], selectedRouteId = null, selectedRouteDetail = null, height = 420, showZones = true }) {
  const selected = selectedRouteDetail || routes.find((r) => r.properties?.route_id === selectedRouteId) || (routes.length === 1 ? routes[0] : null);
  const stops = (selectedRouteDetail?.stops || []).filter((s) => s.drop_lat != null && s.drop_lon != null);

  const points = useMemo(() => {
    const pts = [];
    if (showZones) zones.forEach((z) => { if (z.zone_lat && z.zone_lon) pts.push([Number(z.zone_lat), Number(z.zone_lon)]); });
    const routeSource = selected ? [selected] : routes;
    routeSource.forEach((r) => (r.geometry?.coordinates || []).forEach((c) => pts.push([c[1], c[0]])));
    stops.forEach((s) => pts.push([Number(s.drop_lat), Number(s.drop_lon)]));
    return pts;
  }, [zones, routes, selected, stops, showZones]);

  const center = points.length ? points[Math.floor(points.length / 2)] : [12.97, 77.59];
  const routeCoords = (selected?.geometry?.coordinates || []).map((c) => [c[1], c[0]]);

  return (
    <div style={{ height }} className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <MapContainer center={center} zoom={6} scrollWheelZoom={true}>
        <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <FitBounds points={points} />

        {showZones && zones.map((z, i) => {
          const lat = Number(z.zone_lat); const lon = Number(z.zone_lon);
          const half = 0.005; // ~0.01 deg grid cell
          const bounds = [[lat - half, lon - half], [lat + half, lon + half]];
          const c = colorFor(z.fail_rate);
          return (
            <Rectangle key={z.zone_id || i} bounds={bounds} pathOptions={{ color: c, weight: 1, fillColor: c, fillOpacity: 0.45 }}>
              <Popup>
                <div className="text-xs">
                  <div className="font-semibold">Risk zone (grid cell)</div>
                  <div>Fail rate: {(Number(z.fail_rate) * 100).toFixed(1)}%</div>
                  <div>Attempts: {z.n_attempts} (failed {z.n_failed})</div>
                  <div className="text-slate-500">Cell center: {lat.toFixed(3)}, {lon.toFixed(3)}</div>
                </div>
              </Popup>
            </Rectangle>
          );
        })}

        {!selected && routes.map((r, i) => {
          const coords = (r.geometry?.coordinates || []).map((c) => [c[1], c[0]]);
          if (coords.length < 2) return null;
          return (
            <Polyline key={r.properties?.route_id || i} positions={coords}
              pathOptions={{ color: "#2563eb", weight: 3, opacity: 0.45 }}>
              <Popup>
                <div className="text-xs">
                  <div className="font-semibold">Route {r.properties?.route_id}</div>
                  <div>Agent: {r.properties?.agent_id} · {r.properties?.city}</div>
                  <div>Date: {r.properties?.route_date} · Stops: {r.properties?.n_stops}</div>
                </div>
              </Popup>
            </Polyline>
          );
        })}

        {selected && routeCoords.length >= 2 && (
          <Polyline positions={routeCoords} pathOptions={{ color: "#ea580c", weight: 4, opacity: 0.9 }}>
            <Popup>
              <div className="text-xs">
                <div className="font-semibold">Reconstructed route {selected.properties?.route_id}</div>
                <div>Agent {selected.properties?.agent_id} · {selected.properties?.city}</div>
                <div>Date: {selected.properties?.route_date}</div>
                <div>Stops: {selected.properties?.n_stops} · {selected.properties?.weather}/{selected.properties?.traffic}</div>
                <div className="text-slate-500 mt-1">Line = stop sequence (depot → stop 1..N). Road path unavailable in dataset.</div>
              </div>
            </Popup>
          </Polyline>
        )}

        {selected && routeCoords[0] && (
          <Marker position={routeCoords[0]} icon={numberIcon("D", "depot")}>
            <Popup>
              <div className="text-xs">
                <div className="font-semibold">Depot / route start</div>
                <div>Route {selected.properties?.route_id}</div>
                <div>Agent {selected.properties?.agent_id}</div>
                <div>Date: {selected.properties?.route_date}</div>
              </div>
            </Popup>
            <Tooltip direction="top" offset={[0, -10]} opacity={0.9}>Depot</Tooltip>
          </Marker>
        )}

        {stops.map((s) => {
          const pos = [Number(s.drop_lat), Number(s.drop_lon)];
          const failed = Number(s.failed) === 1;
          return (
            <Marker key={`${s.order_id}-${s.stop_seq}-${s.attempt_number}`} position={pos} icon={numberIcon(s.stop_seq, "stop", failed)}>
              <Popup>
                <div className="text-xs min-w-[190px]">
                  <div className="font-semibold">Stop {s.stop_seq} {failed ? "· FAILED" : "· delivered"}</div>
                  <div>Order: {s.order_id}</div>
                  <div>Category: {s.category || "-"}</div>
                  <div>Address: {s.address_id || "-"}</div>
                  <div>Attempt: {s.attempt_number} · Final: {s.final_status || "-"}</div>
                  <div>Time: {s.attempt_ts || "-"}</div>
                  <div className="text-slate-500">{Number(s.drop_lat).toFixed(5)}, {Number(s.drop_lon).toFixed(5)}</div>
                </div>
              </Popup>
              <Tooltip direction="top" offset={[0, -10]} opacity={0.9}>Stop {s.stop_seq}</Tooltip>
            </Marker>
          );
        })}
      </MapContainer>
    </div>
  );
}
