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
    PARKED = "PARKED"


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
    current_road_id: str = ""
    velocity: float = config.DEFAULT_SPEED
    max_speed: float = config.MAX_SPEED
    state: AgentState = AgentState.CRUISING
    prediction: list[tuple[float, float]] = field(default_factory=list)
    anomaly: AnomalyType | None = None
    anomaly_timer: float = 0.0
    route: list[tuple[str, bool]] = field(default_factory=list)
    current_target: tuple[float, float] | None = None
    destination_poi_id: str | None = None
    destination_name: str | None = None
    destination_type: str | None = None
    destination_road_id: str | None = None
    destination_target: tuple[float, float] | None = None
    parking_target: tuple[float, float] | None = None
    parking_entrance_target: tuple[float, float] | None = None
    parking_phase: str | None = None
    next_destination_poi_id: str | None = None
    parked_timer: float = 0.0
    selected: bool = False
    spawn_point_id: str | None = None
    last_reroute_at: float = 0.0
    route_rebuild_attempts: int = 0
    stop_reason: str | None = None
    light_state: str | None = None
    approach_axis: str | None = None
    blocking_vehicle_id: str | None = None
    blocking_agent_id: str | None = None
    blocking_distance: float | None = None
    blocking_lateral: float | None = None
    blocking_same_road: bool = False
    blocking_heading_alignment: float | None = None
    route_valid: bool = True
    reserved_intersection_id: str | None = None
    inside_intersection_id: str | None = None
    intersection_wait_timer: float = 0.0
    intersection_clear_committed: bool = False
    history: Deque[tuple[float, float]] = field(default_factory=lambda: deque(maxlen=config.PREDICTION_HISTORY))

    @property
    def road_id(self) -> str:
        """Return the current road id for compatibility with logging and metrics."""
        return self.current_road_id

    @road_id.setter
    def road_id(self, value: str) -> None:
        """Set the current road id for compatibility with existing callers."""
        self.current_road_id = value

    def apply_controls(self, desired_speed: float, dt: float) -> None:
        """Accelerate or brake toward a target speed."""
        if desired_speed < self.velocity:
            self.velocity = clamp(self.velocity - config.MAX_BRAKE * dt, desired_speed, self.max_speed)
        else:
            self.velocity = clamp(self.velocity + config.MAX_ACCELERATION * dt, 0.0, desired_speed)

    def update_state(self, obstacle_distance: float | None, red_light_distance: float | None, predictive_brake: bool = False) -> None:
        """Update the agent FSM from local traffic observations."""
        if self.state == AgentState.PARKED:
            self.velocity = 0.0
            self.stop_reason = "parked"
            return
        block_reason = None
        if red_light_distance is not None and red_light_distance < config.LIGHT_STOP_DISTANCE:
            block_reason = "red_light"
        elif obstacle_distance is not None and obstacle_distance < config.FOLLOW_DISTANCE:
            block_reason = self.stop_reason if self.stop_reason in {"intersection_conflict", "intersection_wait"} else "vehicle_ahead"
        elif predictive_brake:
            block_reason = "blocked"

        if block_reason and self.velocity <= config.STOPPED_EPSILON_SPEED:
            self.state = AgentState.STOPPED
            self.stop_reason = block_reason
        elif block_reason:
            self.state = AgentState.DECELERATING
            self.stop_reason = block_reason
        elif self.state == AgentState.STOPPED:
            self.state = AgentState.CRUISING
            if self.stop_reason in {"red_light", "vehicle_ahead", "intersection_conflict", "intersection_wait", "blocked"}:
                self.stop_reason = None
        else:
            self.state = AgentState.CRUISING
            if self.stop_reason in {"red_light", "vehicle_ahead", "intersection_conflict", "intersection_wait", "blocked", "route_rebuild"}:
                self.stop_reason = None

    def step(self, dt: float, bounds: tuple[int, int], road_map: dict) -> None:
        """Advance the agent by one simulation step."""
        self.history.append(self.position)
        if self.state == AgentState.PARKED:
            self.velocity = 0.0
            self.parked_timer = max(0.0, self.parked_timer - dt)
            return
        self._apply_anomaly(dt)
        desired_speed = 0.0 if self.state in {AgentState.STOPPED, AgentState.DECELERATING} else self.max_speed * 0.55
        if self.parking_phase:
            desired_speed = min(desired_speed, config.DEFAULT_SPEED * 0.45)
        if self.anomaly == AnomalyType.SUDDEN_STOP:
            desired_speed = 0.0
        self.apply_controls(desired_speed, dt)
        self.follow_route(road_map, dt)
        if self.state == AgentState.STOPPED and self.current_target is None:
            self.velocity = 0.0
            return
        self.position = integrate(self.position, self.heading, self.velocity, dt)
        self._clamp_to_bounds(bounds)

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

    def follow_route(self, road_map: dict, dt: float) -> None:
        """Steer along the active route using lane-offset road targets."""
        if self.parking_phase and self.current_target is not None:
            self.heading = move_toward_angle(self.heading, angle_to(self.position, self.current_target), 4.0 * dt)
            return
        if self.current_target is None or distance(self.position, self.current_target) < config.ROUTE_TARGET_DISTANCE:
            if not self.route:
                if self._has_destination_target():
                    self.current_target = self.destination_target
                else:
                    self.current_target = None
                    self.velocity = 0.0
                    self.state = AgentState.STOPPED
                    self.stop_reason = "no_target"
                    return
            else:
                road_id, forward = self.route.pop(0)
                if road_id not in road_map:
                    self.current_target = None
                    self.velocity = 0.0
                    self.state = AgentState.STOPPED
                    self.stop_reason = "no_route"
                    return
                self.current_road_id = road_id
                road = road_map[road_id]
                if road_id == self.destination_road_id and self.destination_target is not None:
                    self.current_target = self.destination_target
                else:
                    self.current_target = self._lane_target(road, forward)

        if self.current_target is None:
            self.velocity = 0.0
            self.state = AgentState.STOPPED
            self.stop_reason = "no_target"
            return
        self.heading = move_toward_angle(self.heading, angle_to(self.position, self.current_target), 4.0 * dt)

    def park(self) -> None:
        """Stop at the current destination POI."""
        self.state = AgentState.PARKED
        self.velocity = 0.0
        self.stop_reason = "parked"
        self.parked_timer = config.POI_DWELL_TIME
        self.parking_phase = None
        self.route.clear()
        self.current_target = None

    def clear_destination(self) -> None:
        """Clear the current destination and route."""
        self.destination_poi_id = None
        self.destination_name = None
        self.destination_type = None
        self.destination_road_id = None
        self.destination_target = None
        self.parking_target = None
        self.parking_entrance_target = None
        self.parking_phase = None
        self.next_destination_poi_id = None
        self.route_rebuild_attempts = 0
        self.stop_reason = None
        self.light_state = None
        self.approach_axis = None
        self.blocking_vehicle_id = None
        self.blocking_agent_id = None
        self.blocking_distance = None
        self.blocking_lateral = None
        self.blocking_same_road = False
        self.blocking_heading_alignment = None
        self.route_valid = True
        self.reserved_intersection_id = None
        self.inside_intersection_id = None
        self.intersection_wait_timer = 0.0
        self.intersection_clear_committed = False
        self.route.clear()
        self.current_target = None

    def _has_destination_target(self) -> bool:
        return (
            self.destination_target is not None
            and self.destination_road_id is not None
            and self.current_road_id == self.destination_road_id
            and distance(self.position, self.destination_target) >= config.POI_ARRIVAL_DISTANCE
        )

    def _lane_target(self, road, forward: bool = True) -> tuple[float, float]:
        """Return the right-lane offset endpoint for a road."""
        dx = road.end[0] - road.start[0] if forward else road.start[0] - road.end[0]
        dy = road.end[1] - road.start[1] if forward else road.start[1] - road.end[1]
        length = math.hypot(dx, dy)
        if length <= 0:
            return road.end if forward else road.start
        lane_offset = config.LANE_OFFSET
        dir_x = dx / length
        dir_y = dy / length
        tip = road.end if forward else road.start
        return (tip[0] + dir_y * lane_offset, tip[1] - dir_x * lane_offset)

    def _clamp_to_bounds(self, bounds: tuple[int, int]) -> None:
        width, height = bounds
        x, y = self.position
        self.position = (clamp(x, 0.0, float(width)), clamp(y, 0.0, float(height)))
