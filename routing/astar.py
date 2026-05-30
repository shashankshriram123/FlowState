"""A* pathfinding."""

from __future__ import annotations

import heapq
import math


def astar(graph, start: str, goal: str) -> list[str]:
    """Return the lowest-cost route from start to goal."""
    frontier = [(0.0, start)]
    came_from = {start: None}
    cost_so_far = {start: 0.0}
    while frontier:
        _, current = heapq.heappop(frontier)
        if current == goal:
            break
        for neighbor, weight in graph.edges.get(current, {}).items():
            new_cost = cost_so_far[current] + weight
            if neighbor not in cost_so_far or new_cost < cost_so_far[neighbor]:
                cost_so_far[neighbor] = new_cost
                heuristic = math.dist(graph.positions[neighbor], graph.positions[goal])
                heapq.heappush(frontier, (new_cost + heuristic, neighbor))
                came_from[neighbor] = current
    if goal not in came_from:
        return []
    path = [goal]
    while path[-1] != start:
        path.append(came_from[path[-1]])
    return list(reversed(path))
