"""Dataclasses for FlowState maps."""

from __future__ import annotations

from dataclasses import dataclass, field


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
        phase = (self.elapsed + self.offset * (self.cycle_duration / 4)) % max(self.cycle_duration, 1.0)
        return "GREEN" if phase < self.cycle_duration * 0.7 else "RED"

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


@dataclass(frozen=True)
class ParkingLot:
    """Parking area attached to a POI."""

    position: tuple[float, float]
    entrance: tuple[float, float]
    stalls: list[tuple[float, float]]


@dataclass(frozen=True)
class PointOfInterest:
    """A named city destination attached to a road."""

    id: str
    name: str
    type: str
    position: tuple[float, float]
    road_id: str
    parking_lot: ParkingLot | None = None


@dataclass
class SimMap:
    """Loaded simulation map."""

    meta: dict
    roads: list[RoadSegment]
    intersections: list[Intersection]
    traffic_lights: list[TrafficLight]
    spawn_points: list[SpawnPoint]
    pois: list[PointOfInterest] = field(default_factory=list)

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

    def poi_by_id(self, poi_id: str) -> PointOfInterest:
        """Return a point of interest by id."""
        for poi in self.pois or []:
            if poi.id == poi_id:
                return poi
        raise KeyError(f"Unknown POI id: {poi_id}")
