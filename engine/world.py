"""World orchestration for FlowState."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import config
from analysis.metrics import MetricsTracker
from engine.agent import Agent
from engine.collision import paths_intersect
from engine.physics import distance
from prediction.inference import Predictor
from routing.astar import astar
from routing.density import update_edge_weights
from routing.graph import RoadGraph


@dataclass
class World:
    """The main simulation state and timestep manager."""

    sim_map: object
    agent_count: int = 8
    optimize: bool = False
    logger: object | None = None
    time: float = 0.0
    agents: list[Agent] = field(default_factory=list)
    metrics_tracker: MetricsTracker = field(default_factory=MetricsTracker)
    predictor: Predictor = field(default_factory=Predictor)
    graph: RoadGraph | None = None
    metrics: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Spawn agents and initialize optional routing."""
        self.spawn_agents(self.agent_count)
        if self.optimize:
            self.graph = RoadGraph.from_map(self.sim_map)

    def spawn_agents(self, count: int) -> None:
        """Spawn agents from map spawn points."""
        spawns = self.sim_map.spawn_points
        for idx in range(count):
            spawn = spawns[idx % len(spawns)]
            road = self.sim_map.road_by_id(spawn.road_id)
            waypoints = self._build_waypoints(spawn.road_id)
            self.agents.append(
                Agent(
                    agent_id=f"a{idx + 1}",
                    position=(spawn.position[0] + idx * 8, spawn.position[1] + idx * 4),
                    heading=spawn.heading,
                    road_id=spawn.road_id,
                    max_speed=min(config.MAX_SPEED, road.speed_limit * 1.5),
                    waypoints=waypoints,
                )
            )

    def _build_waypoints(self, start_road_id: str) -> list[tuple[float, float]]:
        """Build a looping random-walk waypoint route through connected roads."""
        current_road_id = start_road_id
        previous_road_id = None
        start_road = self.sim_map.road_by_id(start_road_id)
        start_position = start_road.start
        waypoints = []

        for _ in range(random.randint(6, 10)):
            current_road = self.sim_map.road_by_id(current_road_id)
            waypoints.append(current_road.end)

            intersections = [
                intersection
                for intersection in self.sim_map.intersections
                if current_road_id in intersection.connected_roads
            ]
            if not intersections:
                waypoints.append(current_road.start)
                continue

            intersection = random.choice(intersections)
            candidates = [
                road_id
                for road_id in intersection.connected_roads
                if road_id != previous_road_id and road_id != current_road_id
            ]
            if not candidates:
                waypoints.append(current_road.start)
                previous_road_id = current_road_id
                continue

            previous_road_id = current_road_id
            current_road_id = random.choice(candidates)

        waypoints.append(start_position)
        return waypoints

    def step(self, dt: float) -> None:
        """Advance the world by one fixed timestep."""
        self.time += dt
        for light in self.sim_map.traffic_lights:
            light.step(dt)

        self._update_routing()
        self._update_predictions()
        for agent in self.agents:
            obstacle = self._nearest_vehicle_ahead(agent)
            red_light = self._nearest_red_light(agent)
            predictive = self._has_predictive_conflict(agent)
            agent.update_state(obstacle, red_light, predictive)
            agent.step(dt, (config.SCREEN_WIDTH, config.SCREEN_HEIGHT))
            if self.logger:
                self.logger.log(self.time, agent)
        self.metrics = self.metrics_tracker.update(self.time, self.agents)

    def inject_random_anomaly(self) -> None:
        """Inject an anomaly into a random agent."""
        if not self.agents:
            return
        agent = random.choice(self.agents)
        anomaly = agent.inject_anomaly()
        self.metrics_tracker.record_injection(self.time, agent.agent_id, anomaly.value)

    def _update_predictions(self) -> None:
        for agent in self.agents:
            agent.prediction = self.predictor.predict(list(agent.history), agent.position, agent.heading, agent.velocity)

    def _update_routing(self) -> None:
        if not self.graph:
            return
        if int(self.time) != int(max(0, self.time - config.DT)) and int(self.time) % int(config.ROUTING_DENSITY_INTERVAL) == 0:
            update_edge_weights(self.graph, self.agents)
        for agent in self.agents:
            if self.time - agent.last_reroute_at >= config.ROUTING_REROUTE_INTERVAL:
                start = self.graph.nearest_node(agent.position)
                goal = self.graph.farthest_node(agent.position)
                agent.route = astar(self.graph, start, goal)
                agent.last_reroute_at = self.time

    def _nearest_vehicle_ahead(self, agent: Agent) -> float | None:
        heading = (math.cos(agent.heading), math.sin(agent.heading))
        nearest = None
        for other in self.agents:
            if other.agent_id == agent.agent_id:
                continue
            delta = (other.position[0] - agent.position[0], other.position[1] - agent.position[1])
            forward_dist = delta[0] * heading[0] + delta[1] * heading[1]
            if forward_dist <= 0 or forward_dist > config.FOLLOW_DISTANCE * 2:
                continue
            perp = abs(delta[0] * (-heading[1]) + delta[1] * heading[0])
            if perp > config.VEHICLE_WIDTH * 2:
                continue
            dist = distance(agent.position, other.position)
            if nearest is None or dist < nearest:
                nearest = dist
        return nearest

    def _nearest_red_light(self, agent: Agent) -> float | None:
        heading = (math.cos(agent.heading), math.sin(agent.heading))
        nearest = None
        for light in self.sim_map.traffic_lights:
            if light.state != "RED":
                continue
            intersection = self.sim_map.intersection_by_id(light.intersection_id)
            if agent.road_id not in intersection.connected_roads:
                continue
            delta = (intersection.position[0] - agent.position[0], intersection.position[1] - agent.position[1])
            if delta[0] * heading[0] + delta[1] * heading[1] <= 0:
                continue
            dist = distance(agent.position, intersection.position)
            if nearest is None or dist < nearest:
                nearest = dist
        return nearest

    def _has_predictive_conflict(self, agent: Agent) -> bool:
        horizon_points = int(config.PREDICTIVE_COLLISION_SECONDS * config.FPS)
        own_path = agent.prediction[:horizon_points]
        for other in self.agents:
            if other.agent_id != agent.agent_id and paths_intersect(own_path, other.prediction):
                return True
        return False
