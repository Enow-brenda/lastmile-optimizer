"""Interactive demo data, assignment, and prediction endpoints."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

SEED_PATH = Path(__file__).with_name("demo_seed.json")
router = APIRouter(prefix="/demo", tags=["demo"])


class AssignmentInput(BaseModel):
    delivery_id: str
    agent_id: str


def _load_seed() -> dict:
    return json.loads(SEED_PATH.read_text(encoding="utf-8"))


def _db_or_503():
    from app.predict import get_mongo_db

    database = get_mongo_db()
    if database is None:
        raise HTTPException(status_code=503, detail="MongoDB is unavailable")
    return database


def _iso(value) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value) if value is not None else None


def _ensure_seeded(database) -> dict:
    seed = _load_seed()
    drivers = database["demo_drivers"]
    deliveries = database["demo_deliveries"]
    assignments = database["demo_assignments"]

    if drivers.count_documents({}) == 0 or deliveries.count_documents({}) == 0:
        drivers.delete_many({})
        deliveries.delete_many({})
        assignments.delete_many({})
        drivers.insert_many([dict(item) for item in seed["drivers"]])
        deliveries.insert_many([dict(item) for item in seed["deliveries"]])
        now = datetime.now(timezone.utc)
        first_by_agent: dict[str, int] = {}
        baseline = []
        for delivery in seed["deliveries"]:
            agent_id = delivery["source_agent_id"]
            count = first_by_agent.get(agent_id, 0)
            if count < 2:
                baseline.append(
                    {
                        "delivery_id": delivery["delivery_id"],
                        "agent_id": agent_id,
                        "assigned_at": now,
                        "assigned_by": "seed",
                    }
                )
            first_by_agent[agent_id] = count + 1
        if baseline:
            assignments.insert_many(baseline)

    assignments.create_index("delivery_id", unique=True)
    assignments.create_index("agent_id")
    deliveries.create_index("delivery_id", unique=True)
    drivers.create_index("agent_id", unique=True)
    return seed


def _assignments_by_delivery(database) -> dict:
    return {
        document["delivery_id"]: document
        for document in database["demo_assignments"].find({})
    }


def _decorate_deliveries(seed: dict, assignments: dict) -> list[dict]:
    items = []
    for delivery in seed["deliveries"]:
        item = dict(delivery)
        assignment = assignments.get(delivery["delivery_id"])
        item["status"] = "Assigned" if assignment else "Pending"
        item["assigned_to"] = assignment.get("agent_id") if assignment else None
        item["assigned_at"] = _iso(assignment.get("assigned_at")) if assignment else None
        items.append(item)
    return items


def _recent_predictions(limit: int = 8) -> list[dict]:
    from app.predict import get_mongo_collection

    collection = get_mongo_collection()
    if collection is None:
        return []
    items = []
    for document in collection.find().sort("created_at", -1).limit(limit):
        items.append(
            {
                "probability_failure": document.get("probability_failure"),
                "risk_band": document.get("risk_band"),
                "agent_id": document.get("agent_id"),
                "delivery_id": document.get("delivery_id"),
                "order_id": document.get("order_id"),
                "zone_id": document.get("zone_id"),
                "created_at": _iso(document.get("created_at")),
            }
        )
    return items


@router.get("/overview")
def overview() -> dict:
    database = _db_or_503()
    seed = _ensure_seeded(database)
    assignment_map = _assignments_by_delivery(database)
    deliveries = _decorate_deliveries(seed, assignment_map)
    assigned_counts: dict[str, int] = {}
    for assignment in assignment_map.values():
        assigned_counts[assignment["agent_id"]] = (
            assigned_counts.get(assignment["agent_id"], 0) + 1
        )
    drivers = []
    for driver in seed["drivers"]:
        item = dict(driver)
        item["assigned_count"] = assigned_counts.get(driver["agent_id"], 0)
        drivers.append(item)
    assignments = [
        {
            "delivery_id": delivery_id,
            "agent_id": assignment["agent_id"],
            "assigned_at": _iso(assignment.get("assigned_at")),
            "assigned_by": assignment.get("assigned_by", "operations"),
        }
        for delivery_id, assignment in assignment_map.items()
    ]
    high = sum(1 for hotspot in seed["hotspots"] if hotspot["tier"] == "High")
    critical = sum(1 for hotspot in seed["hotspots"] if hotspot["tier"] == "Critical")
    assigned = len(assignments)
    return {
        "meta": seed["meta"],
        "drivers": drivers,
        "deliveries": deliveries,
        "assignments": assignments,
        "hotspots": seed["hotspots"],
        "predictions": _recent_predictions(),
        "kpis": {
            "drivers": len(drivers),
            "deliveries": len(deliveries),
            "assigned": assigned,
            "pending": max(0, len(deliveries) - assigned),
            "hotspots": len(seed["hotspots"]),
            "high_hotspots": high,
            "critical_hotspots": critical,
            "primary_failure_rate": seed["meta"]["primary_failure_rate"],
            "pr_auc": seed["meta"]["model_metrics"]["pr_auc"],
        },
    }


@router.get("/drivers")
def drivers() -> dict:
    return {"items": overview()["drivers"]}


def _filtered_deliveries(
    agent_id: str | None = None,
    status: str | None = None,
    limit: int = 100,
) -> dict:
    data = overview()
    items = data["deliveries"]
    if agent_id:
        items = [item for item in items if item.get("assigned_to") == agent_id]
    if status:
        items = [item for item in items if item["status"] == status]
    return {"items": items[:limit], "total": len(items)}


@router.get("/deliveries")
def deliveries(
    agent_id: str | None = Query(None),
    status: str | None = Query(None, pattern="^(Assigned|Pending)$"),
    limit: int = Query(100, ge=1, le=200),
) -> dict:
    return _filtered_deliveries(agent_id=agent_id, status=status, limit=limit)


@router.get("/drivers/{agent_id}/deliveries")
def driver_deliveries(agent_id: str) -> dict:
    overview_data = overview()
    drivers_index = {driver["agent_id"]: driver for driver in overview_data["drivers"]}
    if agent_id not in drivers_index:
        raise HTTPException(status_code=404, detail="Unknown agent_id")
    items = [
        item for item in overview_data["deliveries"] if item.get("assigned_to") == agent_id
    ]
    return {"agent": drivers_index[agent_id], "items": items, "total": len(items)}


@router.get("/drivers/{agent_id}/routes")
def driver_routes(agent_id: str) -> dict:
    payload = driver_deliveries(agent_id)
    routes = [
        {
            "delivery_id": item["delivery_id"],
            "order_id": item["order_id"],
            "route_id": item["route_id"],
            "zone_id": item["zone_id"],
            "status": item["status"],
            "route": item["route"],
            "store": item["store"],
            "drop": item["drop"],
            "distance_km": item["distance_km"],
            "duration_min": item["duration_min"],
            "route_stop_count": item["route_stop_count"],
        }
        for item in payload["items"]
    ]
    return {"agent": payload["agent"], "routes": routes, "total": len(routes)}


@router.get("/assignments")
def assignments() -> dict:
    return {"items": overview()["assignments"]}


@router.post("/assignments")
def create_assignment(payload: AssignmentInput) -> dict:
    database = _db_or_503()
    seed = _ensure_seeded(database)
    delivery_ids = {item["delivery_id"] for item in seed["deliveries"]}
    agent_ids = {item["agent_id"] for item in seed["drivers"]}
    if payload.delivery_id not in delivery_ids:
        raise HTTPException(status_code=404, detail="Unknown delivery_id")
    if payload.agent_id not in agent_ids:
        raise HTTPException(status_code=404, detail="Unknown agent_id")
    now = datetime.now(timezone.utc)
    database["demo_assignments"].update_one(
        {"delivery_id": payload.delivery_id},
        {
            "$set": {
                "delivery_id": payload.delivery_id,
                "agent_id": payload.agent_id,
                "assigned_at": now,
                "assigned_by": "operations",
            }
        },
        upsert=True,
    )
    delivery = next(
        item for item in seed["deliveries"] if item["delivery_id"] == payload.delivery_id
    )
    return {
        "delivery_id": payload.delivery_id,
        "agent_id": payload.agent_id,
        "assigned_at": now.isoformat(),
        "delivery": {
            "order_id": delivery["order_id"],
            "zone_id": delivery["zone_id"],
            "distance_km": delivery["distance_km"],
            "route_stop_count": delivery["route_stop_count"],
        },
    }


@router.delete("/assignments/{delivery_id}")
def delete_assignment(delivery_id: str) -> dict:
    database = _db_or_503()
    result = database["demo_assignments"].delete_one({"delivery_id": delivery_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return {"delivery_id": delivery_id, "released": True}


@router.post("/deliveries/{delivery_id}/predict")
def predict_delivery(
    delivery_id: str, agent_id: str | None = Query(None)
) -> dict:
    database = _db_or_503()
    seed = _ensure_seeded(database)
    delivery = next(
        (item for item in seed["deliveries"] if item["delivery_id"] == delivery_id),
        None,
    )
    if delivery is None:
        raise HTTPException(status_code=404, detail="Unknown delivery_id")
    from app.predict import score_features

    context = {
        "delivery_id": delivery["delivery_id"],
        "order_id": delivery["order_id"],
        "route_id": delivery["route_id"],
        "zone_id": delivery["zone_id"],
        "agent_id": agent_id or delivery.get("source_agent_id"),
    }
    result = score_features(delivery["features"], context)
    return {
        **result,
        "delivery_id": delivery["delivery_id"],
        "order_id": delivery["order_id"],
        "agent_id": context["agent_id"],
        "zone_id": delivery["zone_id"],
        "risk_thresholds": {"low_max": 0.30, "medium_max": 0.60},
    }


@router.post("/reset")
def reset(confirm: bool = Query(False)) -> dict:
    if not confirm:
        raise HTTPException(status_code=400, detail="Pass confirm=true to reset")
    database = _db_or_503()
    for name in ("demo_drivers", "demo_deliveries", "demo_assignments"):
        database[name].delete_many({})
    _ensure_seeded(database)
    return {"reset": True}
