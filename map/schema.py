"""Dataclasses for FlowState maps."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RoadSegment:
    """A driveable road segment."""

    id: str
    start: tuple[float, float]
    end: tuple[float, float]
    direction: str
    lanes: int
    speed_limit: float


@dataclass(frozen=True)
class Intersection:
    """A road intersection."""

    id: str
    position: tuple[float, float]
    connected_roads: list[str]


@dataclass
class TrafficLight:
    """A timed traffic light."""

    id: str
    intersection_id: str
    cycle_duration: float
    offset: float = 0.0
    elapsed: float = 0.0

    @property
    def state(self) -> str:
        """Return the current light state."""
        phase = (self.elapsed + self.offset) % max(self.cycle_duration, 1.0)
        return "GREEN" if phase < self.cycle_duration / 2 else "RED"

    def step(self, dt: float) -> None:
        """Advance the light timer."""
        self.elapsed += dt


@dataclass(frozen=True)
class SpawnPoint:
    """A vehicle spawn point."""

    id: str
    position: tuple[float, float]
    heading: float
    road_id: str


@dataclass
class SimMap:
    """Loaded simulation map."""

    meta: dict
    roads: list[RoadSegment]
    intersections: list[Intersection]
    traffic_lights: list[TrafficLight]
    spawn_points: list[SpawnPoint]

    def road_by_id(self, road_id: str) -> RoadSegment:
        """Return a road by id."""
        for road in self.roads:
            if road.id == road_id:
                return road
        raise KeyError(f"Unknown road id: {road_id}")

    def intersection_by_id(self, intersection_id: str) -> Intersection:
        """Return an intersection by id."""
        for intersection in self.intersections:
            if intersection.id == intersection_id:
                return intersection
        raise KeyError(f"Unknown intersection id: {intersection_id}")
