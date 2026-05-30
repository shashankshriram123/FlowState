"""Road graph model for dynamic routing."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class RoadGraph:
    """Weighted graph derived from a FlowState map."""

    positions: dict[str, tuple[float, float]]
    edges: dict[str, dict[str, float]] = field(default_factory=dict)
    road_edges: dict[str, tuple[str, str]] = field(default_factory=dict)

    @classmethod
    def from_map(cls, sim_map) -> "RoadGraph":
        """Build a graph from map intersections and road segments."""
        positions = {intersection.id: intersection.position for intersection in sim_map.intersections}
        graph = cls(positions=positions)
        for road in sim_map.roads:
            connected = [i.id for i in sim_map.intersections if road.id in i.connected_roads]
            if len(connected) >= 2:
                a, b = connected[:2]
                weight = math.dist(positions[a], positions[b]) / max(road.speed_limit, 1)
                graph.edges.setdefault(a, {})[b] = weight
                graph.edges.setdefault(b, {})[a] = weight
                graph.road_edges[road.id] = (a, b)
        return graph

    def nearest_node(self, point: tuple[float, float]) -> str:
        """Return the nearest graph node to a point."""
        return min(self.positions, key=lambda node: math.dist(point, self.positions[node]))

    def farthest_node(self, point: tuple[float, float]) -> str:
        """Return the farthest graph node from a point."""
        return max(self.positions, key=lambda node: math.dist(point, self.positions[node]))
