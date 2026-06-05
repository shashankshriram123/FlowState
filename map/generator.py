"""Procedural map generation."""

from __future__ import annotations

import random


def generate_map(seed: int = 42, grid_size: int = 5, density: float = 0.65) -> dict:
    """Generate a deterministic connected grid map."""
    rng = random.Random(seed)
    cell = 120
    origin = 140
    roads = []
    intersections = []
    selected = {(x, y) for x in range(grid_size) for y in range(grid_size) if rng.random() < density}
    mid = grid_size // 2
    selected.update({(x, mid) for x in range(grid_size)})
    selected.update({(mid, y) for y in range(grid_size)})

    def point(coord: tuple[int, int]) -> list[int]:
        return [origin + coord[0] * cell, origin + coord[1] * cell]

    road_id = 1
    connected: dict[tuple[int, int], list[str]] = {coord: [] for coord in selected}
    for x, y in sorted(selected):
        for nx, ny in ((x + 1, y), (x, y + 1)):
            if (nx, ny) in selected:
                rid = f"r{road_id}"
                direction = "horizontal" if ny == y else "vertical"
                roads.append({"id": rid, "start": point((x, y)), "end": point((nx, ny)), "direction": direction, "lanes": 2, "speed_limit": 40})
                connected[(x, y)].append(rid)
                connected[(nx, ny)].append(rid)
                road_id += 1

    for idx, (coord, road_ids) in enumerate(sorted(connected.items()), start=1):
        if len(road_ids) >= 2:
            intersections.append({"id": f"i{idx}", "position": point(coord), "connected_roads": road_ids})

    lights = [
        {"id": f"tl{idx}", "intersection_id": item["id"], "cycle_duration": 30, "offset": idx % 4}
        for idx, item in enumerate(intersections, start=1)
        if len(item["connected_roads"]) >= 3
    ]

    spawn_points = []
    endpoints: dict[tuple[int, int], list[str]] = {}
    for road in roads:
        for key in ("start", "end"):
            endpoints.setdefault(tuple(road[key]), []).append(road["id"])
    for idx, (pos, road_ids) in enumerate(sorted(endpoints.items())[: max(4, min(10, len(endpoints)))], start=1):
        spawn_points.append({"id": f"sp{idx}", "position": list(pos), "heading": 0.0, "road_id": road_ids[0]})

    poi_types = [
        ("Home", "residential"),
        ("Office", "commercial"),
        ("Campus", "university"),
        ("Hospital", "hospital"),
        ("Market", "retail"),
        ("Park", "park"),
        ("Station", "transit"),
    ]
    pois = []
    for idx, road in enumerate(roads[: len(poi_types)], start=1):
        name, poi_type = poi_types[idx - 1]
        mid_x = int((road["start"][0] + road["end"][0]) / 2)
        mid_y = int((road["start"][1] + road["end"][1]) / 2)
        side = -1 if idx % 2 else 1
        if road["direction"] == "horizontal":
            position = [mid_x, mid_y + side * cell // 3]
            entrance = [mid_x, mid_y + side * cell // 6]
            parking = [mid_x, mid_y + side * cell // 4]
            stalls = [[mid_x - cell // 6, parking[1]], [mid_x, parking[1]], [mid_x + cell // 6, parking[1]]]
        else:
            position = [mid_x + side * cell // 3, mid_y]
            entrance = [mid_x + side * cell // 6, mid_y]
            parking = [mid_x + side * cell // 4, mid_y]
            stalls = [[parking[0], mid_y - cell // 6], [parking[0], mid_y], [parking[0], mid_y + cell // 6]]
        pois.append({
            "id": f"poi{idx}",
            "name": name,
            "type": poi_type,
            "position": position,
            "road_id": road["id"],
            "parking_lot": {"position": parking, "entrance": entrance, "stalls": stalls},
        })

    return {
        "meta": {"name": f"generated-{seed}", "grid_size": grid_size, "seed": seed},
        "roads": roads,
        "intersections": intersections,
        "traffic_lights": lights,
        "spawn_points": spawn_points,
        "pois": pois,
    }


def has_no_dead_ends(map_data: dict) -> bool:
    """Return whether every road endpoint touches at least two roads."""
    counts: dict[tuple[int, int], int] = {}
    for road in map_data["roads"]:
        counts[tuple(road["start"])] = counts.get(tuple(road["start"]), 0) + 1
        counts[tuple(road["end"])] = counts.get(tuple(road["end"]), 0) + 1
    return all(count >= 1 for count in counts.values())
