import { useEffect, useMemo, useState } from "react";
import L from "leaflet";
import { CircleMarker, MapContainer, Marker, Polyline, TileLayer, Tooltip, ZoomControl, useMap } from "react-leaflet";
import Icon from "./Icon";
import { number } from "../lib";

const CENTER = [22.62, 88.4];

const pin = (cls, label) =>
  L.divIcon({
    className: "pin-wrap",
    html: `<div class="pin ${cls}"><span>${label}</span></div>`,
    iconSize: [38, 46],
    iconAnchor: [19, 44],
  });
const pickupIcon = pin("pickup", "A");
const dropIcon = pin("drop", "B");

const routeOf = (d) => {
  if (!d) return [];
  if (d.route?.length > 1) return d.route;
  return [
    [d.store.lat, d.store.lon],
    [d.drop.lat, d.drop.lon],
  ];
};

function Fit({ points }) {
  const map = useMap();
  useEffect(() => {
    if (!points.length) return;
    map.fitBounds(points, { padding: [70, 70], maxZoom: 15 });
  }, [points, map]);
  return null;
}

export default function RouteMap({ delivery, others = [], onSelect, height = 440, replay = true }) {
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);

  const route = useMemo(() => routeOf(delivery), [delivery]);
  const hasRealRoute = (delivery?.route?.length || 0) > 1;
  const fitPoints = useMemo(
    () => (delivery ? [...route, [delivery.store.lat, delivery.store.lon], [delivery.drop.lat, delivery.drop.lon]] : []),
    [delivery, route],
  );

  useEffect(() => {
    if (!playing) return undefined;
    const timer = setInterval(() => {
      setProgress((p) => {
        if (p >= 1) {
          setPlaying(false);
          return 1;
        }
        return Math.min(1, p + 0.012);
      });
    }, 40);
    return () => clearInterval(timer);
  }, [playing]);

  const idx = Math.min(route.length - 1, Math.round(progress * (route.length - 1)));
  const traveled = route.slice(0, Math.max(2, idx + 1));
  const here = route[idx];

  const toggle = () => {
    if (progress >= 1) setProgress(0);
    setPlaying((v) => !v);
  };

  return (
    <div className="map-box" style={{ height }}>
      <MapContainer center={CENTER} zoom={11} zoomControl={false} scrollWheelZoom className="map-stage">
        <TileLayer
          attribution="&copy; OpenStreetMap &copy; CARTO"
          url="https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
        />
        <ZoomControl position="bottomright" />
        <Fit points={fitPoints} />

        {others
          .filter((d) => d.delivery_id !== delivery?.delivery_id)
          .map((d) => (
            <Polyline
              key={d.delivery_id}
              positions={routeOf(d)}
              eventHandlers={{ click: () => onSelect?.(d) }}
              pathOptions={{ color: d.assigned_to ? "#10b981" : "#f59e0b", weight: 4, opacity: 0.55 }}
            >
              <Tooltip sticky>{d.order_id}</Tooltip>
            </Polyline>
          ))}

        {delivery && (
          <>
            <Polyline positions={route} pathOptions={{ color: "#2563eb", weight: 14, opacity: 0.12, lineCap: "round", lineJoin: "round" }} />
            <Polyline
              positions={route}
              pathOptions={{ color: "#93b4f5", weight: 5, opacity: 0.95, lineCap: "round", lineJoin: "round", dashArray: hasRealRoute ? undefined : "8 10" }}
            />
            {progress > 0 && (
              <Polyline positions={traveled} pathOptions={{ color: "#2563eb", weight: 6, opacity: 1, lineCap: "round", lineJoin: "round" }} />
            )}
            <Marker position={[delivery.store.lat, delivery.store.lon]} icon={pickupIcon}>
              <Tooltip direction="top" offset={[0, -36]} permanent>Pickup</Tooltip>
            </Marker>
            <Marker position={[delivery.drop.lat, delivery.drop.lon]} icon={dropIcon}>
              <Tooltip direction="top" offset={[0, -36]} permanent>Drop-off</Tooltip>
            </Marker>
            {progress > 0 && here && (
              <CircleMarker center={here} radius={9} pathOptions={{ color: "#fff", weight: 4, fillColor: "#f97316", fillOpacity: 1 }}>
                <Tooltip direction="right" offset={[10, 0]} permanent>You</Tooltip>
              </CircleMarker>
            )}
          </>
        )}
      </MapContainer>

      {delivery && (
        <div className="map-float stats-float">
          <div><small>Distance</small><strong>{number(delivery.path_distance_km || delivery.distance_km, 1)} km</strong></div>
          <div><small>Time</small><strong>{number(delivery.planned_duration_min || delivery.duration_min, 0)} min</strong></div>
          {delivery.route_stop_count != null && (
            <div><small>Stops</small><strong>{number(delivery.route_stop_count)}</strong></div>
          )}
        </div>
      )}

      {replay && delivery && hasRealRoute && (
        <div className="map-float replay">
          <button type="button" className="replay-btn" onClick={toggle} aria-label={playing ? "Pause" : "Play route"}>
            <Icon name={playing ? "pause" : "play"} size={18} />
          </button>
          <div className="replay-body">
            <span>{playing ? "Following the route…" : progress >= 1 ? "You arrived" : "Preview your route"}</span>
            <div className="replay-track"><i style={{ width: `${Math.round(progress * 100)}%` }} /></div>
          </div>
        </div>
      )}
    </div>
  );
}
