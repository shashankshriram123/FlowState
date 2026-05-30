"""Physics helpers for FlowState agents."""

from __future__ import annotations

import math
from typing import Tuple

Vector = Tuple[float, float]


def clamp(value: float, lower: float, upper: float) -> float:
    """Clamp a value into an inclusive range."""
    return max(lower, min(upper, value))


def heading_vector(heading: float) -> Vector:
    """Return a unit vector for a heading in radians."""
    return (math.cos(heading), math.sin(heading))


def distance(a: Vector, b: Vector) -> float:
    """Return Euclidean distance between two points."""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def integrate(position: Vector, heading: float, velocity: float, dt: float) -> Vector:
    """Integrate a point forward with constant velocity."""
    dx, dy = heading_vector(heading)
    return (position[0] + dx * velocity * dt, position[1] + dy * velocity * dt)


def angle_to(a: Vector, b: Vector) -> float:
    """Return heading angle from point a to point b."""
    return math.atan2(b[1] - a[1], b[0] - a[0])


def move_toward_angle(current: float, target: float, max_delta: float) -> float:
    """Move one angle toward another by at most max_delta radians."""
    delta = (target - current + math.pi) % (2 * math.pi) - math.pi
    return current + clamp(delta, -max_delta, max_delta)
