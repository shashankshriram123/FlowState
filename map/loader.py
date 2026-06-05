"""JSON map loading and validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from map.schema import Intersection, ParkingLot, PointOfInterest, RoadSegment, SimMap, SpawnPoint, TrafficLight


class MapValidationError(ValueError):
    """Raised when a map file is structurally invalid."""


def load_map(path: Path) -> SimMap:
    """Load and validate a FlowState JSON map."""
    with path.open("r", encoding="utf-8") as handle:
        return parse_map(json.load(handle))


def parse_map(data: dict[str, Any]) -> SimMap:
    """Parse a FlowState map from a dictionary."""
    for key in ("meta", "roads", "intersections", "traffic_lights", "spawn_points"):
        if key not in data:
            raise MapValidationError(f"Map is missing required key: {key}")

    roads = [
        RoadSegment(
            id=str(item["id"]),
            start=_point(item["start"]),
            end=_point(item["end"]),
            direction=str(item.get("direction", "bidirectional")),
            lanes=int(item.get("lanes", 1)),
            speed_limit=float(item.get("speed_limit", 40)),
        )
        for item in data["roads"]
    ]
    road_ids = {road.id for road in roads}
    if len(road_ids) != len(roads):
        raise MapValidationError("Road ids must be unique")

    intersections = [
        Intersection(
            id=str(item["id"]),
            position=_point(item["position"]),
            connected_roads=[str(road_id) for road_id in item.get("connected_roads", [])],
        )
        for item in data["intersections"]
    ]
    intersection_ids = {intersection.id for intersection in intersections}

    for intersection in intersections:
        missing = set(intersection.connected_roads) - road_ids
        if missing:
            raise MapValidationError(f"Intersection {intersection.id} references unknown roads: {sorted(missing)}")

    lights = [
        TrafficLight(
            id=str(item["id"]),
            intersection_id=str(item["intersection_id"]),
            cycle_duration=float(item.get("cycle_duration", 30)),
            offset=float(item.get("offset", 0)),
        )
        for item in data["traffic_lights"]
    ]
    for light in lights:
        if light.intersection_id not in intersection_ids:
            raise MapValidationError(f"Light {light.id} references unknown intersection {light.intersection_id}")

    spawns = [
        SpawnPoint(
            id=str(item["id"]),
            position=_point(item["position"]),
            heading=float(item["heading"]),
            road_id=str(item["road_id"]),
        )
        for item in data["spawn_points"]
    ]
    for spawn in spawns:
        if spawn.road_id not in road_ids:
            raise MapValidationError(f"Spawn {spawn.id} references unknown road {spawn.road_id}")

    pois = [
        PointOfInterest(
            id=str(item["id"]),
            name=str(item["name"]),
            type=str(item["type"]),
            position=_point(item["position"]),
            road_id=str(item["road_id"]),
            parking_lot=_parking_lot(item.get("parking_lot")),
        )
        for item in data.get("pois", [])
    ]
    poi_ids = {poi.id for poi in pois}
    if len(poi_ids) != len(pois):
        raise MapValidationError("POI ids must be unique")
    for poi in pois:
        if poi.road_id not in road_ids:
            raise MapValidationError(f"POI {poi.id} references unknown road {poi.road_id}")

    return SimMap(data["meta"], roads, intersections, lights, spawns, pois)


def _point(value: Any) -> tuple[float, float]:
    if not isinstance(value, list | tuple) or len(value) != 2:
        raise MapValidationError(f"Expected two-number point, got {value!r}")
    return (float(value[0]), float(value[1]))


def _parking_lot(value: Any) -> ParkingLot | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise MapValidationError(f"Expected parking_lot object, got {value!r}")
    for key in ("position", "entrance", "stalls"):
        if key not in value:
            raise MapValidationError(f"Parking lot is missing required key: {key}")
    stalls = [_point(stall) for stall in value["stalls"]]
    if not stalls:
        raise MapValidationError("Parking lot must have at least one stall")
    return ParkingLot(
        position=_point(value["position"]),
        entrance=_point(value["entrance"]),
        stalls=stalls,
    )
