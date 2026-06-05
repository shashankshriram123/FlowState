"""World orchestration for FlowState."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import config
from analysis.metrics import MetricsTracker
from engine.agent import Agent, AgentState
from engine.collision import paths_intersect
from engine.physics import angle_to, distance
from prediction.inference import Predictor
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
    road_map: dict = field(default_factory=dict)
    poi_map: dict = field(default_factory=dict)
    intersection_reservations: dict[str, str] = field(default_factory=dict)
    intersection_reserved_at: dict[str, float] = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Spawn agents and initialize optional routing."""
        self.road_map = {road.id: road for road in self.sim_map.roads}
        self.poi_map = {poi.id: poi for poi in getattr(self.sim_map, "pois", [])}
        self.spawn_agents(self.agent_count)
        if self.optimize:
            self.graph = RoadGraph.from_map(self.sim_map)

    def spawn_agents(self, count: int) -> None:
        """Spawn agents from map spawn points."""
        spawns = self.sim_map.spawn_points
        for idx in range(count):
            spawn = spawns[idx % len(spawns)]
            road = self.sim_map.road_by_id(spawn.road_id)
            position = self._compute_lane_point(spawn.road_id, True, spawn.position)
            destination = self._choose_destination(spawn.road_id)
            destination_road_id = destination.road_id if destination else None
            initial_forward, route = self._build_route_to_road(spawn.road_id, destination_road_id, position)
            initial_target = self._compute_lane_target(spawn.road_id, forward=initial_forward)
            initial_heading = angle_to(position, initial_target)
            agent = Agent(
                agent_id=f"a{idx + 1}",
                position=position,
                heading=initial_heading,
                current_road_id=spawn.road_id,
                max_speed=min(config.MAX_SPEED, road.speed_limit * 1.5),
                route=route,
                current_target=initial_target,
                spawn_point_id=spawn.id,
            )
            if destination:
                self._assign_destination(agent, destination)
            self.agents.append(agent)

    def _build_route(self, start_road_id: str, length: int) -> list[tuple[str, bool]]:
        """Build a directed random-walk route as road ids."""
        current_road_id = start_road_id
        current_road = self.sim_map.road_by_id(current_road_id)
        forward = True
        route = []

        for _ in range(length):
            current_road = self.sim_map.road_by_id(current_road_id)
            tip = current_road.end if forward else current_road.start
            intersection = self._intersection_at_point(current_road_id, tip)
            candidates = self._route_candidates(current_road_id, intersection) if intersection else []
            if not candidates:
                tip = current_road.start if forward else current_road.end
                intersection = self._intersection_at_point(current_road_id, tip)
                candidates = self._route_candidates(current_road_id, intersection) if intersection else []

            if not candidates:
                break

            current_road_id, forward = random.choice(candidates)
            route.append((current_road_id, forward))

        return route

    def _compute_lane_target(self, road_id: str, forward: bool = True) -> tuple[float, float]:
        """Return the right-lane offset endpoint for a road."""
        road = self.road_map[road_id]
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

    def _compute_lane_point(self, road_id: str, forward: bool, point: tuple[float, float]) -> tuple[float, float]:
        """Project a map point onto the lane offset for a directed road."""
        road = self.road_map[road_id]
        dx = road.end[0] - road.start[0]
        dy = road.end[1] - road.start[1]
        length_sq = dx * dx + dy * dy
        if length_sq <= 0:
            return road.start
        t = ((point[0] - road.start[0]) * dx + (point[1] - road.start[1]) * dy) / length_sq
        t = max(0.0, min(1.0, t))
        center = (road.start[0] + dx * t, road.start[1] + dy * t)
        if not forward:
            dx = -dx
            dy = -dy
        length = math.hypot(dx, dy)
        dir_x = dx / length
        dir_y = dy / length
        return (center[0] + dir_y * config.LANE_OFFSET, center[1] - dir_x * config.LANE_OFFSET)

    def _choose_destination(self, avoid_road_id: str | None = None, avoid_poi_id: str | None = None):
        """Choose a POI, avoiding the current road or same POI when possible."""
        pois = list(getattr(self.sim_map, "pois", []))
        if not pois:
            return None
        candidates = [poi for poi in pois if poi.id != avoid_poi_id and poi.road_id != avoid_road_id]
        if not candidates:
            candidates = [poi for poi in pois if poi.id != avoid_poi_id]
        return random.choice(candidates or pois)

    def _assign_destination(self, agent: Agent, poi) -> None:
        """Assign a POI destination and build a road route to its lane target."""
        parking_lot = getattr(poi, "parking_lot", None)
        if parking_lot is None:
            agent.clear_destination()
            agent.velocity = 0.0
            agent.state = AgentState.STOPPED
            agent.stop_reason = "no_target"
            return
        parking_target = self._available_parking_stall(poi, agent)
        if parking_target is None:
            replacement = self._choose_destination(agent.current_road_id, poi.id)
            if replacement and replacement.id != poi.id:
                self._assign_destination(agent, replacement)
            else:
                agent.clear_destination()
                agent.velocity = 0.0
                agent.state = AgentState.STOPPED
                agent.stop_reason = "parking_full"
            return
        initial_forward, route = self._build_route_to_road(agent.current_road_id, poi.road_id, agent.position)
        final_forward = route[-1][1] if route else initial_forward
        agent.destination_poi_id = poi.id
        agent.destination_name = poi.name
        agent.destination_type = poi.type
        agent.destination_road_id = poi.road_id
        agent.destination_target = self._compute_lane_point(poi.road_id, final_forward, parking_lot.entrance)
        agent.parking_entrance_target = parking_lot.entrance
        agent.parking_target = parking_target
        agent.parking_phase = None
        agent.next_destination_poi_id = None
        agent.route_rebuild_attempts = 0
        agent.stop_reason = None
        agent.route = route
        if agent.current_road_id == poi.road_id:
            agent.current_target = agent.destination_target
        else:
            agent.current_target = self._compute_lane_target(agent.current_road_id, initial_forward)
        agent.state = AgentState.CRUISING

    def _available_parking_stall(self, poi, agent: Agent) -> tuple[float, float] | None:
        """Return an unreserved stall for a POI."""
        parking_lot = getattr(poi, "parking_lot", None)
        if parking_lot is None:
            return None
        reserved = {
            other.parking_target
            for other in self.agents
            if other.agent_id != agent.agent_id and other.destination_poi_id == poi.id and other.parking_target is not None
        }
        for stall in parking_lot.stalls:
            if stall not in reserved:
                return stall
        return None

    def _build_route_to_road(
        self,
        start_road_id: str,
        destination_road_id: str | None,
        start_position: tuple[float, float],
    ) -> tuple[bool, list[tuple[str, bool]]]:
        """Return initial direction plus directed roads from current road to destination road."""
        if destination_road_id is None or start_road_id == destination_road_id:
            return True, []

        initial_states = [(start_road_id, True), (start_road_id, False)]
        initial_states.sort(key=lambda item: distance(start_position, self._compute_lane_target(*item)))
        queue = [(state, [state]) for state in initial_states]
        visited = set(initial_states)

        while queue:
            (road_id, forward), path = queue.pop(0)
            road = self.road_map[road_id]
            tip = road.end if forward else road.start
            intersection = self._intersection_at_point(road_id, tip)
            if intersection is None:
                continue
            for candidate in self._route_candidates(road_id, intersection):
                if candidate in visited:
                    continue
                candidate_path = path + [candidate]
                if candidate[0] == destination_road_id:
                    return path[0][1], candidate_path[1:]
                visited.add(candidate)
                queue.append((candidate, candidate_path))

        return True, []

    def _intersection_at_point(self, road_id: str, point: tuple[float, float]):
        """Return an intersection on a road near a point."""
        for intersection in self.sim_map.intersections:
            if road_id in intersection.connected_roads and distance(intersection.position, point) <= config.ROAD_WIDTH:
                return intersection
        return None

    def _route_candidates(self, current_road_id: str, intersection) -> list[tuple[str, bool]]:
        """Return forward-driveable roads from an intersection."""
        candidates = []
        for road_id in intersection.connected_roads:
            if road_id == current_road_id:
                continue
            road = self.sim_map.road_by_id(road_id)
            start_here = distance(road.start, intersection.position) <= config.ROAD_WIDTH * 1.5
            end_here = distance(road.end, intersection.position) <= config.ROAD_WIDTH * 1.5
            if start_here or end_here:
                candidates.append((road_id, start_here))
        return candidates

    def step(self, dt: float) -> None:
        """Advance the world by one fixed timestep."""
        self.time += dt
        for light in self.sim_map.traffic_lights:
            light.step(dt)
        self._release_stale_intersection_reservations()

        self._update_routing()
        self._update_predictions()
        for agent in self.agents:
            if agent.state == AgentState.PARKED:
                agent.step(dt, (config.SCREEN_WIDTH, config.SCREEN_HEIGHT), self.road_map)
                if agent.parked_timer <= 0.0:
                    destination = self._choose_destination(agent.current_road_id, agent.destination_poi_id)
                    if destination:
                        agent.next_destination_poi_id = destination.id
                        agent.state = AgentState.CRUISING
                        agent.stop_reason = None
                        agent.parking_phase = "EXITING"
                        agent.current_target = agent.parking_entrance_target
                    else:
                        agent.velocity = 0.0
                        agent.state = AgentState.PARKED
                if self.logger:
                    self.logger.log(self.time, agent)
                continue

            self._reset_agent_debug(agent)
            self._update_intersection_status(agent)
            red_light = self._nearest_red_light(agent)
            intersection_wait = None if red_light is not None else self._intersection_wait_distance(agent, dt)
            obstacle, blocking_vehicle_id, blocking_reason = self._nearest_vehicle_ahead(agent)
            if intersection_wait is not None and (obstacle is None or intersection_wait < obstacle):
                obstacle = intersection_wait
                blocking_vehicle_id = self.intersection_reservations.get(agent.reserved_intersection_id or "")
                blocking_reason = "intersection_wait"
            if blocking_vehicle_id and obstacle is not None:
                agent.blocking_vehicle_id = blocking_vehicle_id
                agent.blocking_agent_id = blocking_vehicle_id
                agent.stop_reason = blocking_reason
            predictive = False if agent.inside_intersection_id else self._has_predictive_conflict(agent)
            agent.update_state(obstacle, red_light, predictive)
            if agent.state != AgentState.STOPPED or agent.stop_reason not in {"red_light", "vehicle_ahead", "intersection_conflict", "intersection_wait", "blocked"}:
                self._ensure_movement_target(agent)
            agent.step(dt, (config.SCREEN_WIDTH, config.SCREEN_HEIGHT), self.road_map)
            self._update_parking_phase(agent)
            if self._has_arrived_at_destination(agent):
                self._begin_parking(agent)
            elif agent.state == AgentState.STOPPED and agent.destination_poi_id and not agent.route:
                destination = self.poi_map.get(agent.destination_poi_id)
                if destination:
                    self._assign_destination(agent, destination)
            self._finalize_agent_debug(agent)
            if self.logger:
                self.logger.log(self.time, agent)
        self.metrics = self.metrics_tracker.update(self.time, self.agents)

    def _reset_agent_debug(self, agent: Agent) -> None:
        """Clear per-frame movement debug fields before sensing."""
        agent.light_state = None
        agent.approach_axis = None
        agent.blocking_vehicle_id = None
        agent.blocking_agent_id = None
        agent.blocking_distance = None
        agent.blocking_lateral = None
        agent.blocking_same_road = False
        agent.blocking_heading_alignment = None
        agent.route_valid = bool(agent.current_target or agent.route or agent.parking_phase or agent.state == AgentState.PARKED)

    def _finalize_agent_debug(self, agent: Agent) -> None:
        """Make hidden stalls obvious in the selected-agent panel."""
        agent.route_valid = bool(agent.current_target or agent.route or agent.parking_phase or agent.state == AgentState.PARKED)
        if agent.state == AgentState.STOPPED and agent.stop_reason is None:
            agent.stop_reason = "unknown_stall"

    def _release_stale_intersection_reservations(self) -> None:
        """Release reservations whose owner has left or timed out."""
        agents_by_id = {agent.agent_id: agent for agent in self.agents}
        for intersection_id, owner_id in list(self.intersection_reservations.items()):
            owner = agents_by_id.get(owner_id)
            intersection = self.sim_map.intersection_by_id(intersection_id)
            reserved_at = self.intersection_reserved_at.get(intersection_id, self.time)
            stale = self.time - reserved_at >= config.INTERSECTION_RESERVATION_TIMEOUT
            if owner is None:
                self._release_intersection(intersection_id)
                continue
            if distance(owner.position, intersection.position) > config.INTERSECTION_CLEAR_RADIUS:
                self._release_intersection(intersection_id)
                if owner.reserved_intersection_id == intersection_id:
                    owner.reserved_intersection_id = None
                    owner.intersection_clear_committed = False
                    if owner.stop_reason == "clearing_intersection":
                        owner.stop_reason = None
                continue
            if stale and owner.velocity <= config.STUCK_SPEED_EPSILON:
                self._release_intersection(intersection_id)
                owner.reserved_intersection_id = None
                owner.intersection_clear_committed = False

    def _release_intersection(self, intersection_id: str) -> None:
        self.intersection_reservations.pop(intersection_id, None)
        self.intersection_reserved_at.pop(intersection_id, None)

    def _update_intersection_status(self, agent: Agent) -> None:
        """Track whether an agent is inside an intersection and should commit to clearing."""
        previous_inside = agent.inside_intersection_id
        agent.inside_intersection_id = None
        for intersection in self.sim_map.intersections:
            if agent.current_road_id not in intersection.connected_roads:
                continue
            if distance(agent.position, intersection.position) <= config.INTERSECTION_CONFLICT_RADIUS:
                agent.inside_intersection_id = intersection.id
                agent.intersection_clear_committed = True
                if self._reserve_intersection(intersection.id, agent.agent_id):
                    agent.reserved_intersection_id = intersection.id
                agent.stop_reason = "clearing_intersection"
                return

        if previous_inside and agent.reserved_intersection_id == previous_inside:
            intersection = self.sim_map.intersection_by_id(previous_inside)
            if distance(agent.position, intersection.position) > config.INTERSECTION_CLEAR_RADIUS:
                self._release_intersection(previous_inside)
                agent.reserved_intersection_id = None
                agent.intersection_clear_committed = False
                if agent.stop_reason == "clearing_intersection":
                    agent.stop_reason = None

    def _reserve_intersection(self, intersection_id: str, agent_id: str) -> bool:
        owner_id = self.intersection_reservations.get(intersection_id)
        if owner_id in {None, agent_id}:
            self.intersection_reservations[intersection_id] = agent_id
            self.intersection_reserved_at.setdefault(intersection_id, self.time)
            return True
        return False

    def _intersection_wait_distance(self, agent: Agent, dt: float) -> float | None:
        """Return a stop distance if another agent owns the next intersection."""
        if agent.inside_intersection_id:
            agent.intersection_wait_timer = 0.0
            return None
        intersection = self._next_intersection_ahead(agent)
        if intersection is None:
            agent.intersection_wait_timer = 0.0
            if agent.reserved_intersection_id and self.intersection_reservations.get(agent.reserved_intersection_id) != agent.agent_id:
                agent.reserved_intersection_id = None
            return None
        dist_to_intersection = distance(agent.position, intersection.position)
        stop_distance = max(0.0, dist_to_intersection - config.INTERSECTION_STOP_BUFFER)
        if stop_distance > config.INTERSECTION_APPROACH_RADIUS:
            agent.intersection_wait_timer = 0.0
            if self.intersection_reservations.get(intersection.id) != agent.agent_id:
                agent.reserved_intersection_id = None
            return None
        if self._reserve_intersection(intersection.id, agent.agent_id):
            agent.reserved_intersection_id = intersection.id
            agent.intersection_wait_timer = 0.0
            if agent.stop_reason == "intersection_wait":
                agent.stop_reason = None
            return None

        agent.reserved_intersection_id = intersection.id
        agent.intersection_wait_timer += dt
        agent.stop_reason = "intersection_wait"
        if agent.intersection_wait_timer >= config.INTERSECTION_WAIT_TIMEOUT:
            self._release_stale_owner_for_wait(agent, intersection.id)
        return stop_distance

    def _release_stale_owner_for_wait(self, agent: Agent, intersection_id: str) -> None:
        owner_id = self.intersection_reservations.get(intersection_id)
        if owner_id is None or owner_id == agent.agent_id:
            return
        owner = next((candidate for candidate in self.agents if candidate.agent_id == owner_id), None)
        intersection = self.sim_map.intersection_by_id(intersection_id)
        if owner is None or distance(owner.position, intersection.position) > config.INTERSECTION_CLEAR_RADIUS:
            self._release_intersection(intersection_id)

    def _next_intersection_ahead(self, agent: Agent):
        """Return the connected intersection in front of an agent within approach distance."""
        heading = (math.cos(agent.heading), math.sin(agent.heading))
        nearest = None
        nearest_forward = None
        for intersection in self.sim_map.intersections:
            if agent.current_road_id not in intersection.connected_roads:
                continue
            delta = (intersection.position[0] - agent.position[0], intersection.position[1] - agent.position[1])
            forward = delta[0] * heading[0] + delta[1] * heading[1]
            if forward <= 0 or forward > config.INTERSECTION_APPROACH_RADIUS:
                continue
            if nearest_forward is None or forward < nearest_forward:
                nearest = intersection
                nearest_forward = forward
        return nearest

    def handle_click(self, mouse_pos: tuple[int, int]) -> None:
        """Select the nearest clicked agent."""
        selected = None
        nearest = config.AGENT_CLICK_RADIUS
        for agent in self.agents:
            agent.selected = False
            dist = distance(agent.position, mouse_pos)
            if dist <= nearest:
                nearest = dist
                selected = agent
        if selected:
            selected.selected = True

    def _has_arrived_at_destination(self, agent: Agent) -> bool:
        return (
            agent.destination_target is not None
            and agent.current_road_id == agent.destination_road_id
            and agent.parking_phase is None
            and distance(agent.position, agent.destination_target) <= config.POI_ARRIVAL_DISTANCE
        )

    def _ensure_movement_target(self, agent: Agent) -> None:
        """Keep a non-parked agent moving toward a valid route or parking target."""
        if agent.parking_phase:
            if agent.current_target is None:
                if agent.parking_phase == "ENTERING":
                    agent.current_target = agent.parking_entrance_target
                elif agent.parking_phase == "STALLING":
                    agent.current_target = agent.parking_target
                elif agent.parking_phase == "EXITING":
                    agent.current_target = agent.parking_entrance_target
                elif agent.parking_phase == "RETURNING":
                    agent.current_target = agent.destination_target
            if agent.current_target is not None:
                agent.state = AgentState.CRUISING
                agent.stop_reason = None
            return

        if agent.destination_poi_id is None:
            destination = self._choose_destination(agent.current_road_id)
            if destination:
                self._assign_destination(agent, destination)
            else:
                agent.velocity = 0.0
                agent.state = AgentState.STOPPED
                agent.stop_reason = "no_target"
            return

        if self._has_arrived_at_destination(agent):
            self._begin_parking(agent)
            return

        if agent.current_target is not None:
            if agent.stop_reason in {"no_route", "no_target", "route_rebuild"}:
                agent.stop_reason = None
                agent.state = AgentState.CRUISING
            return

        if agent.current_road_id == agent.destination_road_id and agent.destination_target is not None:
            agent.current_target = agent.destination_target
            agent.state = AgentState.CRUISING
            agent.stop_reason = None
            return

        if agent.route:
            agent.state = AgentState.CRUISING
            agent.stop_reason = None
            return

        self._recover_route(agent)

    def _recover_route(self, agent: Agent) -> None:
        """Try route rebuild or destination replacement before stopping permanently."""
        if self.time - agent.last_reroute_at < config.ROUTE_REBUILD_COOLDOWN:
            agent.state = AgentState.STOPPED
            agent.velocity = 0.0
            agent.stop_reason = "route_rebuild"
            return

        destination = self.poi_map.get(agent.destination_poi_id or "")
        if destination is not None and agent.route_rebuild_attempts < config.MAX_ROUTE_REBUILD_ATTEMPTS:
            agent.route_rebuild_attempts += 1
            agent.last_reroute_at = self.time
            self._assign_destination(agent, destination)
            agent.stop_reason = "route_rebuild"
            return

        replacement = self._choose_destination(agent.current_road_id, agent.destination_poi_id)
        if replacement is not None:
            self._assign_destination(agent, replacement)
            agent.stop_reason = None
            return

        agent.velocity = 0.0
        agent.state = AgentState.STOPPED
        agent.stop_reason = "no_route"

    def _begin_parking(self, agent: Agent) -> None:
        """Move an agent from the lane access point into a POI parking lot."""
        if agent.parking_entrance_target is None or agent.parking_target is None:
            agent.velocity = 0.0
            agent.state = AgentState.STOPPED
            agent.stop_reason = "no_target"
            return
        if distance(agent.position, agent.parking_entrance_target) > config.PARKING_APPROACH_DISTANCE:
            agent.current_target = agent.parking_entrance_target
            agent.state = AgentState.CRUISING
            agent.stop_reason = None
            return
        agent.parking_phase = "ENTERING"
        agent.current_target = agent.parking_entrance_target
        agent.state = AgentState.CRUISING
        agent.stop_reason = None
        agent.route.clear()

    def _update_parking_phase(self, agent: Agent) -> None:
        """Advance short off-road parking and exit transitions."""
        if agent.parking_phase == "ENTERING" and agent.parking_entrance_target is not None:
            if distance(agent.position, agent.parking_entrance_target) <= config.PARKING_ENTRANCE_DISTANCE:
                agent.parking_phase = "STALLING"
                agent.current_target = agent.parking_target
        elif agent.parking_phase == "STALLING" and agent.parking_target is not None:
            if distance(agent.position, agent.parking_target) <= config.PARKING_TARGET_REACHED_DISTANCE:
                agent.position = agent.parking_target
                agent.park()
        elif agent.parking_phase == "EXITING" and agent.parking_entrance_target is not None:
            if distance(agent.position, agent.parking_entrance_target) <= config.PARKING_EXIT_DISTANCE:
                agent.parking_phase = "RETURNING"
                agent.current_target = agent.destination_target
        elif agent.parking_phase == "RETURNING" and agent.destination_target is not None:
            if distance(agent.position, agent.destination_target) <= config.PARKING_EXIT_DISTANCE:
                next_poi = self.poi_map.get(agent.next_destination_poi_id or "")
                if next_poi:
                    self._assign_destination(agent, next_poi)
                else:
                    agent.parking_phase = None
                    agent.velocity = 0.0
                    agent.state = AgentState.STOPPED
                    agent.stop_reason = "no_target"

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
                if agent.destination_poi_id and agent.state != AgentState.PARKED:
                    destination = self.poi_map.get(agent.destination_poi_id)
                    if destination:
                        self._assign_destination(agent, destination)
                agent.last_reroute_at = self.time

    def _nearest_vehicle_ahead(self, agent: Agent) -> tuple[float | None, str | None, str | None]:
        if agent.inside_intersection_id:
            return None, None, None
        heading = (math.cos(agent.heading), math.sin(agent.heading))
        right = (-heading[1], heading[0])
        nearest = None
        nearest_id = None
        nearest_reason = None
        for other in self.agents:
            if other.agent_id == agent.agent_id:
                continue
            delta = (other.position[0] - agent.position[0], other.position[1] - agent.position[1])
            forward_dist = delta[0] * heading[0] + delta[1] * heading[1]
            lateral_dist = abs(delta[0] * right[0] + delta[1] * right[1])
            other_heading = (math.cos(other.heading), math.sin(other.heading))
            heading_alignment = heading[0] * other_heading[0] + heading[1] * other_heading[1]
            same_road = agent.current_road_id == other.current_road_id

            if self._is_same_lane_blocker(forward_dist, lateral_dist, heading_alignment, same_road):
                if nearest is None or forward_dist < nearest:
                    nearest = forward_dist
                    nearest_id = other.agent_id
                    nearest_reason = "vehicle_ahead"
                    self._set_blocking_debug(agent, other, forward_dist, lateral_dist, heading_alignment, same_road)
                continue

            conflict_distance = self._intersection_conflict_distance(agent, other)
            if conflict_distance is not None and (nearest is None or conflict_distance < nearest):
                nearest = conflict_distance
                nearest_id = other.agent_id
                nearest_reason = "intersection_conflict"
                agent.blocking_distance = conflict_distance
                agent.blocking_lateral = lateral_dist
                agent.blocking_same_road = same_road
                agent.blocking_heading_alignment = heading_alignment

        return nearest, nearest_id, nearest_reason

    def _is_same_lane_blocker(
        self,
        forward_dist: float,
        lateral_dist: float,
        heading_alignment: float,
        same_road: bool,
    ) -> bool:
        """Return whether another vehicle is truly ahead in the same travel lane."""
        return (
            forward_dist > 0
            and forward_dist < config.VEHICLE_AHEAD_MAX_DISTANCE
            and lateral_dist < config.SAME_LANE_LATERAL_TOLERANCE
            and heading_alignment > config.VEHICLE_HEADING_ALIGNMENT_MIN
            and (same_road or heading_alignment > config.VEHICLE_HEADING_ALIGNMENT_MIN)
        )

    def _set_blocking_debug(
        self,
        agent: Agent,
        other: Agent,
        forward_dist: float,
        lateral_dist: float,
        heading_alignment: float,
        same_road: bool,
    ) -> None:
        """Store blocker geometry for the selected-agent debug panel."""
        agent.blocking_agent_id = other.agent_id
        agent.blocking_vehicle_id = other.agent_id
        agent.blocking_distance = forward_dist
        agent.blocking_lateral = lateral_dist
        agent.blocking_same_road = same_road
        agent.blocking_heading_alignment = heading_alignment

    def _intersection_conflict_distance(self, agent: Agent, other: Agent) -> float | None:
        """Return conflict distance when a crossing vehicle is in the same intersection zone."""
        if not agent.inside_intersection_id:
            return None
        if agent.current_road_id == other.current_road_id:
            return None
        nearest_conflict = None
        for intersection in self.sim_map.intersections:
            if agent.current_road_id not in intersection.connected_roads:
                continue
            if other.current_road_id not in intersection.connected_roads:
                continue
            ego_dist = distance(agent.position, intersection.position)
            other_dist = distance(other.position, intersection.position)
            if ego_dist > config.INTERSECTION_APPROACH_RADIUS:
                continue
            if other_dist > config.INTERSECTION_APPROACH_RADIUS:
                continue
            other_inside = other_dist <= config.INTERSECTION_CONFLICT_RADIUS
            if not other_inside:
                continue
            if nearest_conflict is None or ego_dist < nearest_conflict:
                nearest_conflict = ego_dist
        return nearest_conflict

    def _nearest_red_light(self, agent: Agent) -> float | None:
        if agent.parking_phase or agent.inside_intersection_id:
            return None
        heading = (math.cos(agent.heading), math.sin(agent.heading))
        nearest = None
        max_detect = config.LIGHT_STOP_DISTANCE * 2.5
        nearest_state = None
        nearest_axis = None
        for light in self.sim_map.traffic_lights:
            intersection = self.sim_map.intersection_by_id(light.intersection_id)
            if agent.current_road_id not in intersection.connected_roads:
                continue
            delta = (intersection.position[0] - agent.position[0], intersection.position[1] - agent.position[1])
            forward = delta[0] * heading[0] + delta[1] * heading[1]
            if forward <= 0 or forward > max_detect:
                continue
            axis = self._approach_axis(agent.current_road_id, intersection)
            state = self._signal_state(light, axis)
            dist = distance(agent.position, intersection.position)
            if nearest is None or dist < nearest:
                nearest = dist
                nearest_state = state
                nearest_axis = axis
        agent.light_state = nearest_state
        agent.approach_axis = nearest_axis
        return nearest if nearest_state == "RED" else None

    def _approach_axis(self, road_id: str, intersection) -> str:
        """Classify an approach as NS or EW based on road direction into an intersection."""
        road = self.road_map[road_id]
        approach_point = road.end if distance(road.start, intersection.position) <= config.ROAD_WIDTH else road.start
        dx = intersection.position[0] - approach_point[0]
        dy = intersection.position[1] - approach_point[1]
        return "NS" if abs(dy) >= abs(dx) else "EW"

    def _signal_state(self, light, approach_axis: str | None) -> str:
        """Return RED/GREEN for an approach under the two-phase controller."""
        if approach_axis is None:
            return "RED"
        active_phase = self._signal_phase(light)
        if active_phase is None:
            return "RED"
        if approach_axis == "NS":
            return "GREEN" if active_phase == config.SIGNAL_NS_PHASE else "RED"
        return "GREEN" if active_phase == config.SIGNAL_EW_PHASE else "RED"

    def _signal_phase(self, light) -> int | None:
        """Return the active phase, or None during all-red clearance."""
        phase_window = config.SIGNAL_PHASE_DURATION + config.SIGNAL_ALL_RED_DURATION
        cycle = phase_window * config.SIGNAL_PHASE_COUNT
        phase_time = (light.elapsed + light.offset * phase_window) % cycle
        if phase_time < config.SIGNAL_PHASE_DURATION:
            return config.SIGNAL_NS_PHASE
        if phase_time < phase_window:
            return None
        if phase_time < phase_window + config.SIGNAL_PHASE_DURATION:
            return config.SIGNAL_EW_PHASE
        return None

    def _has_predictive_conflict(self, agent: Agent) -> bool:
        horizon_points = int(config.PREDICTIVE_COLLISION_SECONDS * config.FPS)
        own_path = agent.prediction[:horizon_points]
        for other in self.agents:
            if other.agent_id != agent.agent_id and other.anomaly and paths_intersect(own_path, other.prediction):
                return True
        return False
