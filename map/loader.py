"""JSON map loading and validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from map.schema import Intersection, RoadSegment, SimMap, SpawnPoint, TrafficLight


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

    return SimMap(data["meta"], roads, intersections, lights, spawns)


def _point(value: Any) -> tuple[float, float]:
    if not isinstance(value, list | tuple) or len(value) != 2:
        raise MapValidationError(f"Expected two-number point, got {value!r}")
    return (float(value[0]), float(value[1]))
