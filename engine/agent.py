"""Vehicle agent implementation and finite-state behavior."""

from __future__ import annotations

import enum
import math
import random
from collections import deque
from dataclasses import dataclass, field
from typing import Deque

import config
from engine.physics import angle_to, clamp, distance, integrate, move_toward_angle


class AgentState(str, enum.Enum):
    """Traffic behavior states."""

    CRUISING = "CRUISING"
    DECELERATING = "DECELERATING"
    STOPPED = "STOPPED"
    YIELDING = "YIELDING"


class AnomalyType(str, enum.Enum):
    """Supported anomaly behaviors."""

    SUDDEN_STOP = "SUDDEN_STOP"
    WRONG_WAY = "WRONG_WAY"
    ERRATIC = "ERRATIC"


@dataclass
class Agent:
    """A simulated vehicle moving through the road network."""

    agent_id: str
    position: tuple[float, float]
    heading: float
    road_id: str
    velocity: float = config.DEFAULT_SPEED
    max_speed: float = config.MAX_SPEED
    state: AgentState = AgentState.CRUISING
    waypoints: list[tuple[float, float]] = field(default_factory=list)
    waypoint_index: int = 0
    prediction: list[tuple[float, float]] = field(default_factory=list)
    anomaly: AnomalyType | None = None
    anomaly_timer: float = 0.0
    route: list[str] = field(default_factory=list)
    last_reroute_at: float = 0.0
    history: Deque[tuple[float, float]] = field(default_factory=lambda: deque(maxlen=config.PREDICTION_HISTORY))

    def apply_controls(self, desired_speed: float, dt: float) -> None:
        """Accelerate or brake toward a target speed."""
        if desired_speed < self.velocity:
            self.velocity = clamp(self.velocity - config.MAX_BRAKE * dt, desired_speed, self.max_speed)
        else:
            self.velocity = clamp(self.velocity + config.MAX_ACCELERATION * dt, 0.0, desired_speed)

    def update_state(self, obstacle_distance: float | None, red_light_distance: float | None, predictive_brake: bool = False) -> None:
        """Update the agent FSM from local traffic observations."""
        blocked = predictive_brake or (
            obstacle_distance is not None and obstacle_distance < config.FOLLOW_DISTANCE
        ) or (
            red_light_distance is not None and red_light_distance < config.LIGHT_STOP_DISTANCE
        )
        if blocked and self.velocity <= 1.0:
            self.state = AgentState.STOPPED
        elif blocked:
            self.state = AgentState.DECELERATING
        elif self.state == AgentState.STOPPED:
            self.state = AgentState.CRUISING
        else:
            self.state = AgentState.CRUISING

    def step(self, dt: float, bounds: tuple[int, int]) -> None:
        """Advance the agent by one simulation step."""
        self.history.append(self.position)
        self._apply_anomaly(dt)
        desired_speed = 0.0 if self.state in {AgentState.STOPPED, AgentState.DECELERATING} else self.max_speed * 0.55
        if self.anomaly == AnomalyType.SUDDEN_STOP:
            desired_speed = 0.0
        self.apply_controls(desired_speed, dt)
        self._steer_toward_waypoint(dt)
        self.position = integrate(self.position, self.heading, self.velocity, dt)
        self._wrap(bounds)

    def inject_anomaly(self, anomaly: AnomalyType | None = None) -> AnomalyType:
        """Mark the agent as anomalous and return the selected behavior."""
        self.anomaly = anomaly or random.choice(list(AnomalyType))
        if self.anomaly == AnomalyType.WRONG_WAY:
            self.heading = (self.heading + math.pi) % (2 * math.pi)
        return self.anomaly

    def _apply_anomaly(self, dt: float) -> None:
        self.anomaly_timer += dt
        if self.anomaly == AnomalyType.ERRATIC and self.anomaly_timer >= 0.5:
            self.heading += random.uniform(-0.9, 0.9)
            self.anomaly_timer = 0.0

    def _steer_toward_waypoint(self, dt: float) -> None:
        if not self.waypoints:
            return
        target = self.waypoints[self.waypoint_index]
        if distance(self.position, target) < 24:
            self.waypoint_index = (self.waypoint_index + 1) % len(self.waypoints)
            target = self.waypoints[self.waypoint_index]
        self.heading = move_toward_angle(self.heading, angle_to(self.position, target), 2.6 * dt)

    def _wrap(self, bounds: tuple[int, int]) -> None:
        width, height = bounds
        x, y = self.position
        margin = config.WRAP_MARGIN
        if x > width + margin:
            x = -margin
        elif x < -margin:
            x = width + margin
        if y > height + margin:
            y = -margin
        elif y < -margin:
            y = height + margin
        self.position = (x, y)
