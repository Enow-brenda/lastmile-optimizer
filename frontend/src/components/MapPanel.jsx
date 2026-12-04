import { useEffect, useMemo, useState } from "react";
import {
  CircleMarker,
  MapContainer,
  Polyline,
  Rectangle,
  ScaleControl,
  TileLayer,
  Tooltip,
  ZoomControl,
  useMap,
} from "react-leaflet";
import Icon from "./Icon";
import { number } from "../lib";

const DEFAULT_CENTER = [22.62, 88.4];

function FitBounds({ activeDelivery, deliveries }) {
  const map = useMap();
  const fitKey = activeDelivery?.delivery_id || deliveries.map((item) => item.delivery_id).join(",");

  useEffect(() => {
    const route = activeDelivery?.route?.length
      ? activeDelivery.route
      : deliveries.flatMap((item) => item.route || []);
    if (!route.length) return;
    if (route.length === 1) {
      map.setView(route[0], 12);
      return;
    }
    map.fitBounds(route, { padding: [46, 46], maxZoom: 13, animate: true });
  }, [activeDelivery, deliveries, fitKey, map]);

  return null;
}

function RouteLayer({ delivery, active, highlighted, onSelect }) {
  const positions = delivery.route || [];
  if (positions.length < 2) return null;
  const activeColor = active ? "#f4a261" : highlighted ? "#00b4d8" : "#54718f";
  return (
    <>
      {active && (
        <Polyline
          positions={positions}
          pathOptions={{
            color: "#f4a261",
            weight: 12,
            opacity: 0.12,
            lineCap: "round",
            lineJoin: "round",
          }}
        />
      )}
      <Polyline
        positions={positions}
        eventHandlers={{ click: () => onSelect?.(delivery) }}
        pathOptions={{
          color: activeColor,
          weight: active ? 4.2 : highlighted ? 2.8 : 1.4,
          opacity: active ? 0.98 : highlighted ? 0.7 : 0.28,
          lineCap: "round",
          lineJoin: "round",
          dashArray: active ? undefined : highlighted ? undefined : "2 7",
        }}
      >
        <Tooltip sticky>
          <strong>{delivery.order_id}</strong>
          <br />
          {number(delivery.route_stop_count)} stops · {number(delivery.distance_km, 1)} km
        </Tooltip>
      </Polyline>
    </>
  );
}

export default function MapPanel({
  deliveries = [],
  hotspots = [],
  activeDelivery,
  highlightIds = [],
  onSelectDelivery,
  mode = "operations",
}) {
  const [showHotspots, setShowHotspots] = useState(true);
  const [showRoutes, setShowRoutes] = useState(true);
  const [tilesFailed, setTilesFailed] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);

  const activeRoute = activeDelivery?.route || [];
  const replayPoint = useMemo(() => {
    if (activeRoute.length < 2) return activeRoute[0] || null;
    const index = Math.min(
      activeRoute.length - 1,
      Math.max(0, Math.round(progress * (activeRoute.length - 1))),
    );
    return activeRoute[index];
  }, [activeRoute, progress]);

  useEffect(() => {
    setPlaying(false);
    setProgress(0);
  }, [activeDelivery?.delivery_id]);

  useEffect(() => {
    if (!playing) return undefined;
    const timer = setInterval(() => {
      setProgress((current) => {
        if (current >= 1) {
          setPlaying(false);
          return 1;
        }
        return Math.min(1, current + 0.018);
      });
    }, 45);
    return () => clearInterval(timer);
  }, [playing]);

  return (
    <div className="map-panel">
      <MapContainer
        center={DEFAULT_CENTER}
        zoom={11}
        zoomControl={false}
        scrollWheelZoom
        preferCanvas
        className="leaflet-stage"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          eventHandlers={{ tileerror: () => setTilesFailed(true) }}
        />
        <ZoomControl position="bottomright" />
        <ScaleControl position="bottomleft" imperial={false} />
        <FitBounds activeDelivery={activeDelivery} deliveries={deliveries} />

        {showHotspots &&
          hotspots.map((hotspot) => (
            <Rectangle
              key={`${hotspot.zone_id}-${hotspot.rank}`}
              bounds={hotspot.bounds}
              pathOptions={{
                color: hotspot.tier === "Critical" ? "#ef476f" : "#f4a261",
                weight: 1,
                opacity: 0.42,
                fillColor: hotspot.tier === "Critical" ? "#ef476f" : "#f4a261",
                fillOpacity: hotspot.tier === "Critical" ? 0.11 : 0.06,
              }}
            >
              <Tooltip sticky>
                <strong>
                  {hotspot.tier} hotspot · rank #{hotspot.rank}
                </strong>
                <br />
                {number(hotspot.primary_failure_rate * 100, 1)}% failure rate ·{" "}
                {number(hotspot.primary_failures)} failures
                <br />
                {number(hotspot.failure_lift, 2)}× baseline lift
              </Tooltip>
            </Rectangle>
          ))}

        {showRoutes &&
          deliveries.map((delivery) => (
            <RouteLayer
              key={delivery.delivery_id}
              delivery={delivery}
              active={delivery.delivery_id === activeDelivery?.delivery_id}
              highlighted={highlightIds.includes(delivery.delivery_id)}
              onSelect={onSelectDelivery}
            />
          ))}

        {activeDelivery && (
          <>
            <CircleMarker
              center={[activeDelivery.store.lat, activeDelivery.store.lon]}
              radius={8}
              pathOptions={{
                color: "#00b4d8",
                weight: 2.5,
                fillColor: "#00b4d8",
                fillOpacity: 0.9,
              }}
            >
              <Tooltip permanent direction="top" offset={[0, -8]}>
                Store pickup
              </Tooltip>
            </CircleMarker>
            <CircleMarker
              center={[activeDelivery.drop.lat, activeDelivery.drop.lon]}
              radius={9}
              pathOptions={{
                color: "#ef476f",
                weight: 3,
                fillColor: "#ef476f",
                fillOpacity: 0.88,
              }}
            >
              <Tooltip permanent direction="top" offset={[0, -8]}>
                Drop · {activeDelivery.order_id}
              </Tooltip>
            </CircleMarker>
            {replayPoint && (
              <CircleMarker
                center={replayPoint}
                radius={6}
                pathOptions={{
                  color: "#081625",
                  weight: 2,
                  fillColor: "#f8fafc",
                  fillOpacity: 1,
                }}
              >
                <Tooltip permanent direction="right" offset={[6, 0]}>
                  GPS replay
                </Tooltip>
              </CircleMarker>
            )}
          </>
        )}
      </MapContainer>

      <div className="map-topbar">
        <div className="map-live">
          <span className="live-dot" />
          {mode === "driver" ? "Route telemetry replay" : "Live operations grid"}
        </div>
        <div className="map-layer-toggles">
          <button
            type="button"
            className={showRoutes ? "active" : ""}
            onClick={() => setShowRoutes((value) => !value)}
          >
            <Icon name="route" size={14} /> Routes
          </button>
          <button
            type="button"
            className={showHotspots ? "active" : ""}
            onClick={() => setShowHotspots((value) => !value)}
          >
            <Icon name="target" size={14} /> Hotspots
          </button>
        </div>
      </div>

      <div className="map-legend">
        <span>
          <i className="legend-line route" /> Route
        </span>
        <span>
          <i className="legend-line active" /> Selected
        </span>
        <span>
          <i className="legend-dot critical" /> Critical zone
        </span>
        <span>
          <i className="legend-dot high" /> High zone
        </span>
      </div>

      {tilesFailed && (
        <div className="map-offline-note">
          Street tiles unavailable. Route, hotspot and replay layers remain active.
        </div>
      )}

      {activeDelivery && activeRoute.length > 1 && (
        <div className="replay-control">
          <button
            type="button"
            className="replay-button"
            onClick={() => setPlaying((value) => !value)}
            aria-label={playing ? "Pause route replay" : "Play route replay"}
          >
            <Icon name={playing ? "pause" : "play"} size={16} />
          </button>
          <div className="replay-copy">
            <span>GPS route replay</span>
            <small>
              {activeRoute.length} points · {number(activeDelivery.path_distance_km, 1)} km
            </small>
            <div className="replay-track">
              <i style={{ width: `${Math.round(progress * 100)}%` }} />
            </div>
          </div>
          <button type="button" className="replay-reset" onClick={() => setProgress(0)}>
            Reset
          </button>
        </div>
      )}
    </div>
  );
}
