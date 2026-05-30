"""Collision and predictive path helpers."""

from __future__ import annotations

from collections.abc import Sequence

import config
from engine.physics import distance


def paths_intersect(path_a: Sequence[tuple[float, float]], path_b: Sequence[tuple[float, float]], threshold: float | None = None) -> bool:
    """Return whether two predicted paths come within a threshold."""
    limit = threshold or config.PREDICTIVE_COLLISION_DISTANCE
    for point_a in path_a:
        for point_b in path_b:
            if distance(point_a, point_b) <= limit:
                return True
    return False


def overlapping(center_a: tuple[float, float], center_b: tuple[float, float], radius: float) -> bool:
    """Return whether two circular approximations overlap."""
    return distance(center_a, center_b) <= radius * 2
