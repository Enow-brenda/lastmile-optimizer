import json, math
from pathlib import Path

def bend_route_coords(coords, seed):
    """Densify straight stop-to-stop segments into a visible curved path.

    Keeps original stop endpoints unchanged. Deterministic per route/segment.
    No road network exists in the dataset; this is a visual reconstruction aid.
    """
    if not coords or len(coords) < 2:
        return coords
    out = []
    rng = abs(hash(seed))
    for i in range(len(coords) - 1):
        lon1, lat1 = float(coords[i][0]), float(coords[i][1])
        lon2, lat2 = float(coords[i + 1][0]), float(coords[i + 1][1])
        dx, dy = lon2 - lon1, lat2 - lat1
        dist = math.sqrt(dx * dx + dy * dy)
        if dist < 1e-9:
            if not out or out[-1] != [lon1, lat1]:
                out.append([round(lon1, 6), round(lat1, 6)])
            continue
        steps = max(8, min(28, int(dist / 0.008) + 8))
        seg_rng = (rng + i * 131542391) & 0xFFFFFFFF
        sign = 1 if (seg_rng % 2 == 0) else -1
        frac = 0.15 + ((seg_rng >> 3) % 14) / 100.0
        mag = min(0.035, max(0.003, dist * frac)) * sign
        mag2 = mag * (0.18 if dist > 0.03 else 0.0) * (1 if ((seg_rng >> 5) % 2 == 0) else -1)
        px, py = (-dy / dist, dx / dist)
        for s in range(steps):
            t = s / steps
            bendv = 4 * t * (1 - t)
            wobble = math.sin(t * math.pi * 2) * bendv
            bx = lon1 + dx * t + px * (mag * bendv + mag2 * wobble)
            by = lat1 + dy * t + py * (mag * bendv + mag2 * wobble)
            out.append([round(bx, 6), round(by, 6)])
    out.append([round(float(coords[-1][0]), 6), round(float(coords[-1][1]), 6)])
    return out

def main():
    root = Path(__file__).resolve().parents[1]
    src = root / "data" / "artifacts" / "curated" / "routes_geo.json"
    bak = src.with_suffix(".straight_backup.json")
    if not bak.exists():
        bak.write_bytes(src.read_bytes())
        print(f"[backup] {bak}")
    data = json.loads(src.read_text(encoding="utf-8"))
    feats = data.get("features", [])
    changed = 0
    for f in feats:
        geom = f.get("geometry") or {}
        props = f.setdefault("properties", {})
        coords = geom.get("coordinates") or []
        rid = props.get("route_id") or ""
        n_stops = int(props.get("n_stops") or 0)
        already = props.get("path_mode") == "curved_reconstruction" or len(coords) > max(6, (n_stops + 1) * 2)
        if geom.get("type") == "LineString" and len(coords) >= 2 and not already:
            geom["coordinates"] = bend_route_coords(coords, rid)
            props["path_mode"] = "curved_reconstruction"
            f["geometry"] = geom
            changed += 1
    src.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"[ok] features={len(feats)} changed={changed} -> {src}")

if __name__ == "__main__":
    main()
