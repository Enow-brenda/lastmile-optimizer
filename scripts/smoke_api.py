#!/usr/bin/env python
"""Minimal API smoke check for the demo."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request


def get(base, path):
    with urllib.request.urlopen(base + path, timeout=20) as r:
        return r.status, json.loads(r.read().decode("utf-8"))


def post(base, path, payload):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"detail": body}


def delete(base, path):
    req = urllib.request.Request(base + path, method="DELETE")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read().decode("utf-8")
            return r.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"detail": body}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8000")
    ap.add_argument("--cleanup", action="store_true", help="Delete the assignment created/found by this smoke run")
    args = ap.parse_args()
    base = args.base_url.rstrip("/")

    s, health = get(base, "/health")
    assert s == 200 and health.get("model_loaded") is True
    print(f"[ok] health model_loaded=true score_mode={health.get('score_mode')} osrm={health.get('osrm_enabled')}")

    s, orders = get(base, "/orders?undelivered_only=true&limit=1")
    assert s == 200 and len(orders) > 0
    order = orders[0]
    print(f"[ok] orders undelivered first={order['order_id']}")

    s, score = post(base, "/score", {"order_id": order["order_id"], "agent_id": "AG00075", "weather": "Sunny", "traffic": "Low", "attempt_hour": 10})
    assert s == 200 and "p_fail" in score and "decision" in score
    print(f"[ok] score p_fail={score['p_fail']} decision={score['decision']} mode={score.get('score_mode')}")

    created_here = False
    s, created = post(base, "/assignments", {"order_id": order["order_id"], "agent_id": "AG00075"})
    if s == 409:
        _, listed0 = get(base, "/assignments?agent_id=AG00075")
        match = next((x for x in listed0 if x.get("order_id") == order["order_id"]), None)
        assert match, f"assignment conflict but no existing row found: {created}"
        aid = match["id"]
        print(f"[ok] assignment exists (id={aid})")
    else:
        assert s == 200 and created.get("id"), f"unexpected create response: {s} {created}"
        aid = created["id"]
        created_here = True
        print(f"[ok] assignment created id={aid}")

    s, listed = get(base, "/assignments?agent_id=AG00075")
    assert s == 200 and any(x["id"] == aid for x in listed)
    print(f"[ok] assignments listed count={len(listed)}")

    if args.cleanup and created_here:
        s, body = delete(base, f"/assignments/{aid}")
        if s == 200:
            print(f"[ok] cleaned assignment id={aid}")
        else:
            print(f"[warn] cleanup failed: {s} {body}")
    elif args.cleanup:
        print("[skip] cleanup requested but assignment pre-existed")

    print("SMOKE_OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"SMOKE_FAIL: {e}", file=sys.stderr)
        sys.exit(1)
