"""Density-based graph weight updates."""

from __future__ import annotations

import config


def update_edge_weights(graph, agents) -> None:
    """Increase edge weights according to vehicle density on road segments."""
    counts = {}
    for agent in agents:
        counts[agent.road_id] = counts.get(agent.road_id, 0) + 1
    for road_id, (a, b) in graph.road_edges.items():
        base = graph.edges[a][b]
        penalty = counts.get(road_id, 0) * config.CONGESTION_PENALTY
        graph.edges[a][b] = base + penalty
        graph.edges[b][a] = base + penalty
