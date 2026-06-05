"""Pygame rendering for FlowState."""

from __future__ import annotations

import math

import config


class Renderer:
    """Owns all Pygame drawing calls for the simulator."""

    def __init__(self, width: int, height: int) -> None:
        """Create a renderer."""
        import pygame

        pygame.init()
        self.pygame = pygame
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height))
        pygame.display.set_caption("FlowState")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Menlo", config.FONT_MONO_SIZE) or pygame.font.SysFont("monospace", config.FONT_MONO_SIZE)
        self.font_badge = pygame.font.SysFont("Menlo", config.FONT_BADGE_SIZE) or pygame.font.SysFont("monospace", config.FONT_BADGE_SIZE)

    def run(self, world) -> None:
        """Run the visual simulation loop."""
        running = True
        while running:
            for event in self.pygame.event.get():
                if event.type == self.pygame.QUIT:
                    running = False
                elif event.type == self.pygame.KEYDOWN and event.key == self.pygame.K_a:
                    world.inject_random_anomaly()
                elif event.type == self.pygame.KEYDOWN and event.key == self.pygame.K_r:
                    if hasattr(world, "randomize_map"):
                        world.randomize_map()
                elif event.type == self.pygame.KEYDOWN and event.key == self.pygame.K_m:
                    if hasattr(world, "open_editor"):
                        world.open_editor()
                elif event.type == self.pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if hasattr(world, "handle_click"):
                        world.handle_click(event.pos)
            world.step(config.DT)
            self.draw(world)
            self.pygame.display.flip()
            self.clock.tick(config.FPS)
        self.pygame.quit()

    def draw(self, world) -> None:
        """Draw a complete frame."""
        self.screen.fill(config.COLORS["background"])
        self.draw_map(world.sim_map)
        self.draw_selected_planned_route(world)
        self.draw_selected_destination(world)
        for agent in world.agents:
            self.draw_prediction_trail(agent)
            self.draw_agent(agent)
        self.draw_overlay(world)

    def draw_map(self, sim_map) -> None:
        """Draw roads, intersections, and traffic lights."""
        pygame = self.pygame
        for road in sim_map.roads:
            pygame.draw.line(self.screen, config.COLORS["road"], road.start, road.end, config.ROAD_WIDTH)
            self._draw_dashed_line(self.screen, config.COLORS["road_line"], road.start, road.end, 1, 24, 14)

        for intersection in sim_map.intersections:
            rect = pygame.Rect(0, 0, config.ROAD_WIDTH, config.ROAD_WIDTH)
            rect.center = intersection.position
            pygame.draw.rect(self.screen, config.COLORS["intersection"], rect)

        for light in sim_map.traffic_lights:
            intersection = sim_map.intersection_by_id(light.intersection_id)
            self._draw_signal_heads(sim_map, intersection, light)

        for poi in getattr(sim_map, "pois", []):
            self.draw_poi(poi)

    def draw_poi(self, poi) -> None:
        """Draw one point of interest."""
        pygame = self.pygame
        color = self._poi_color(poi.type)
        parking_lot = getattr(poi, "parking_lot", None)
        if parking_lot:
            self._draw_parking_lot(parking_lot)
        lot_rect = pygame.Rect(0, 0, config.PARKING_LOT_WIDTH // 2, config.PARKING_LOT_HEIGHT // 2)
        lot_rect.center = poi.position
        pygame.draw.rect(self.screen, config.COLORS["poi_building"], lot_rect, border_radius=2)
        pygame.draw.circle(self.screen, color, poi.position, config.POI_MARKER_RADIUS)
        pygame.draw.circle(self.screen, config.COLORS["text"], poi.position, config.POI_MARKER_RADIUS, 1)
        label = poi.name[: config.POI_LABEL_CHARS]
        self._text(label, int(poi.position[0] + config.POI_LABEL_OFFSET), int(poi.position[1] - config.POI_LABEL_OFFSET), config.COLORS["text"])

    def _draw_parking_lot(self, parking_lot) -> None:
        """Draw a POI parking lot and stalls."""
        pygame = self.pygame
        rect = pygame.Rect(0, 0, config.PARKING_LOT_WIDTH, config.PARKING_LOT_HEIGHT)
        rect.center = parking_lot.position
        pygame.draw.rect(self.screen, config.COLORS["parking_lot"], rect, border_radius=2)
        pygame.draw.rect(self.screen, config.COLORS["overlay_border"], rect, 1, border_radius=2)
        for stall in parking_lot.stalls:
            pygame.draw.circle(self.screen, config.COLORS["parking_stall"], stall, config.PARKING_STALL_RADIUS, 1)
        pygame.draw.circle(self.screen, config.COLORS["destination_line"], parking_lot.entrance, config.PARKING_STALL_RADIUS // 2)

    def _draw_signal_heads(self, sim_map, intersection, light) -> None:
        """Draw one signal head per road approach at an intersection."""
        pygame = self.pygame
        for road_id in intersection.connected_roads:
            road = sim_map.road_by_id(road_id)
            other = road.end if self._near(road.start, intersection.position) else road.start
            dx = other[0] - intersection.position[0]
            dy = other[1] - intersection.position[1]
            length = math.hypot(dx, dy)
            if length <= 0:
                continue
            away_x = dx / length
            away_y = dy / length
            side_x = -away_y
            side_y = away_x
            center = (
                intersection.position[0] + away_x * config.SIGNAL_HEAD_APPROACH_OFFSET + side_x * config.SIGNAL_HEAD_SIDE_OFFSET,
                intersection.position[1] + away_y * config.SIGNAL_HEAD_APPROACH_OFFSET + side_y * config.SIGNAL_HEAD_SIDE_OFFSET,
            )
            rect = pygame.Rect(0, 0, config.LIGHT_RECT_W, config.LIGHT_RECT_H)
            rect.center = center
            pygame.draw.rect(self.screen, config.COLORS["overlay_bg"], rect, border_radius=2)
            axis = self._approach_axis(road, intersection)
            state = self._signal_state(light, axis)
            red_color = config.COLORS["red"] if state == "RED" else config.COLORS["light_off"]
            green_color = config.COLORS["green"] if state == "GREEN" else config.COLORS["light_off"]
            pygame.draw.circle(self.screen, red_color, (rect.centerx, rect.centery - config.SIGNAL_HEAD_SPACING // 2), config.LIGHT_RADIUS)
            pygame.draw.circle(self.screen, green_color, (rect.centerx, rect.centery + config.SIGNAL_HEAD_SPACING // 2), config.LIGHT_RADIUS)

    def draw_selected_destination(self, world) -> None:
        """Draw a selected agent's destination guide."""
        selected = self._selected_agent(world)
        if not selected:
            return
        target = selected.parking_target or selected.parking_entrance_target or selected.destination_target
        if target is None:
            return
        self._draw_dashed_line(
            self.screen,
            config.COLORS["destination_line"],
            selected.position,
            target,
            config.DESTINATION_LINE_WIDTH,
            config.DESTINATION_DASH_STEP,
            config.DESTINATION_DASH_LENGTH,
        )
        self.pygame.draw.circle(self.screen, config.COLORS["destination_line"], target, config.POI_MARKER_RADIUS + 3, 2)

    def draw_selected_planned_route(self, world) -> None:
        """Draw the selected agent's planned lane-offset road route."""
        selected = self._selected_agent(world)
        if not selected:
            return
        points = [selected.position]
        if selected.current_target is not None:
            points.append(selected.current_target)
        for road_id, forward in selected.route:
            road = world.sim_map.road_by_id(road_id)
            points.append(self._lane_target(road, forward))
        if selected.destination_target is not None and selected.destination_target not in points:
            points.append(selected.destination_target)
        if len(points) < 2:
            return
        self.pygame.draw.lines(self.screen, config.COLORS["planned_route"], False, points, config.DESTINATION_LINE_WIDTH)
        for point in points[1:]:
            self.pygame.draw.circle(self.screen, config.COLORS["planned_route"], point, config.POI_MARKER_RADIUS // 2)

    def draw_agent(self, agent) -> None:
        """Draw one vehicle."""
        pygame = self.pygame
        body_color, windshield_color = self._agent_colors(agent)

        vehicle = pygame.Surface((config.VEHICLE_LENGTH, config.VEHICLE_WIDTH), pygame.SRCALPHA)
        vehicle.fill(body_color)
        windshield_w = int(config.VEHICLE_LENGTH * config.WINDSHIELD_RATIO)
        windshield_h = int(config.VEHICLE_WIDTH * config.WINDSHIELD_HEIGHT_RATIO)
        windshield = pygame.Rect(
            config.VEHICLE_LENGTH - windshield_w - 3,
            (config.VEHICLE_WIDTH - windshield_h) // 2,
            windshield_w,
            windshield_h,
        )
        pygame.draw.rect(vehicle, windshield_color, windshield, border_radius=2)
        rotated = pygame.transform.rotate(vehicle, -math.degrees(agent.heading))
        rect = rotated.get_rect(center=agent.position)
        self.screen.blit(rotated, rect)

        if agent.selected:
            radius = max(config.VEHICLE_LENGTH, config.VEHICLE_WIDTH)
            pygame.draw.circle(self.screen, config.COLORS["selected"], agent.position, radius, config.SELECTED_AGENT_OUTLINE_WIDTH)

        tip = (
            agent.position[0] + math.cos(agent.heading) * config.ARROW_LENGTH,
            agent.position[1] + math.sin(agent.heading) * config.ARROW_LENGTH,
        )
        pygame.draw.line(self.screen, windshield_color, agent.position, tip, 2)
        self._draw_arrow_tip(tip, agent.heading, windshield_color)

        if agent.anomaly:
            self._draw_pulse_rings(agent.position)
        self._draw_state_badge(agent, body_color, windshield_color)

    def draw_prediction_trail(self, agent) -> None:
        """Draw a dashed, translucent prediction trail."""
        if not agent.prediction:
            return
        body_color, _ = self._agent_colors(agent)
        overlay = self.pygame.Surface((self.width, self.height), self.pygame.SRCALPHA)
        color = (*body_color, 150)
        for start, end in zip(agent.prediction, agent.prediction[1:]):
            self._draw_dashed_line(overlay, color, start, end, 2, 7, 4)
        self.screen.blit(overlay, (0, 0))

    def draw_overlay(self, world) -> None:
        """Draw metrics, legend, and controls panels."""
        self._draw_metrics_panel(world)
        self._draw_legend_panel()
        self._draw_controls_panel()
        self._draw_agent_info_panel(world)

    def _agent_colors(self, agent) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
        """Return body and windshield colors for an agent."""
        if agent.anomaly:
            return config.COLORS["vehicle_anomaly"], config.COLORS["windshield_anomaly"]

        state = getattr(agent.state, "value", str(agent.state))
        if state == "DECELERATING":
            return config.COLORS["vehicle_decel"], config.COLORS["windshield_decel"]
        if state == "STOPPED":
            return config.COLORS["vehicle_stopped"], config.COLORS["windshield_stopped"]
        if state == "YIELDING":
            return config.COLORS["vehicle_yielding"], config.COLORS["windshield_yielding"]
        if state == "PARKED":
            return config.COLORS["vehicle_parked"], config.COLORS["windshield_parked"]
        return config.COLORS["vehicle_cruising"], config.COLORS["windshield_cruising"]

    def _poi_color(self, poi_type: str) -> tuple[int, int, int]:
        colors = {
            "residential": config.COLORS["poi_residential"],
            "commercial": config.COLORS["poi_commercial"],
            "office": config.COLORS["poi_commercial"],
            "school": config.COLORS["poi_education"],
            "campus": config.COLORS["poi_education"],
            "university": config.COLORS["poi_education"],
            "hospital": config.COLORS["poi_healthcare"],
            "healthcare": config.COLORS["poi_healthcare"],
            "market": config.COLORS["poi_retail"],
            "retail": config.COLORS["poi_retail"],
            "park": config.COLORS["poi_recreation"],
            "recreation": config.COLORS["poi_recreation"],
            "station": config.COLORS["poi_transit"],
            "transit": config.COLORS["poi_transit"],
        }
        return colors.get(poi_type, config.COLORS["poi_default"])

    def _selected_agent(self, world):
        for agent in world.agents:
            if getattr(agent, "selected", False):
                return agent
        return None

    def _near(self, a, b) -> bool:
        return math.hypot(a[0] - b[0], a[1] - b[1]) <= config.ROAD_WIDTH

    def _approach_axis(self, road, intersection) -> str:
        approach_point = road.end if self._near(road.start, intersection.position) else road.start
        dx = intersection.position[0] - approach_point[0]
        dy = intersection.position[1] - approach_point[1]
        return "NS" if abs(dy) >= abs(dx) else "EW"

    def _signal_state(self, light, approach_axis: str | None) -> str:
        if approach_axis is None:
            return "RED"
        active_phase = self._signal_phase(light)
        if active_phase is None:
            return "RED"
        if approach_axis == "NS":
            return "GREEN" if active_phase == config.SIGNAL_NS_PHASE else "RED"
        return "GREEN" if active_phase == config.SIGNAL_EW_PHASE else "RED"

    def _signal_phase(self, light) -> int | None:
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

    def _lane_target(self, road, forward: bool = True) -> tuple[float, float]:
        dx = road.end[0] - road.start[0] if forward else road.start[0] - road.end[0]
        dy = road.end[1] - road.start[1] if forward else road.start[1] - road.end[1]
        length = math.hypot(dx, dy)
        if length <= 0:
            return road.end if forward else road.start
        dir_x = dx / length
        dir_y = dy / length
        tip = road.end if forward else road.start
        return (tip[0] + dir_y * config.LANE_OFFSET, tip[1] - dir_x * config.LANE_OFFSET)

    def _draw_dashed_line(self, surface, color, start, end, width: int, step: int, dash: int) -> None:
        pygame = self.pygame
        sx, sy = start
        ex, ey = end
        dx = ex - sx
        dy = ey - sy
        length = math.hypot(dx, dy)
        if length <= 0:
            return
        ux = dx / length
        uy = dy / length
        offset = 0.0
        while offset < length:
            segment_end = min(offset + dash, length)
            a = (sx + ux * offset, sy + uy * offset)
            b = (sx + ux * segment_end, sy + uy * segment_end)
            pygame.draw.line(surface, color, a, b, width)
            offset += step

    def _draw_arrow_tip(self, tip, heading: float, color: tuple[int, int, int]) -> None:
        pygame = self.pygame
        back = 5
        spread = 0.55
        points = [
            tip,
            (tip[0] - math.cos(heading - spread) * back, tip[1] - math.sin(heading - spread) * back),
            (tip[0] - math.cos(heading + spread) * back, tip[1] - math.sin(heading + spread) * back),
        ]
        pygame.draw.polygon(self.screen, color, points)

    def _draw_pulse_rings(self, center) -> None:
        pygame = self.pygame
        pulse = config.COLORS["anomaly_pulse"]
        for radius, alpha in zip(config.PULSE_RING_RADII, config.PULSE_RING_ALPHAS):
            size = radius * 2 + 4
            surface = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(surface, (*pulse, alpha), (size // 2, size // 2), radius, 2)
            self.screen.blit(surface, (center[0] - size // 2, center[1] - size // 2))

    def _draw_state_badge(self, agent, body_color, windshield_color) -> None:
        pygame = self.pygame
        label = "ANOMALY" if agent.anomaly else getattr(agent.state, "value", str(agent.state))
        text = self.font_badge.render(label, True, windshield_color)
        width = text.get_width() + config.STATE_BADGE_PADDING * 2
        height = config.STATE_BADGE_H
        rect = pygame.Rect(0, 0, width, height)
        rect.center = (agent.position[0], agent.position[1] - config.VEHICLE_WIDTH - 10)
        badge = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.rect(badge, (*self._darken(body_color, 0.55), 230), badge.get_rect(), border_radius=height // 2)
        badge.blit(text, (config.STATE_BADGE_PADDING, (height - text.get_height()) // 2))
        self.screen.blit(badge, rect)

    def _draw_metrics_panel(self, world) -> None:
        x = config.OVERLAY_PANEL_X
        y = config.OVERLAY_PANEL_Y
        self._panel(x, y, config.OVERLAY_PANEL_W, config.OVERLAY_PANEL_H)
        self._text("FLOWSTATE V1", x + 10, y + 8, config.COLORS["text_muted"])
        self.pygame.draw.line(self.screen, config.COLORS["overlay_border"], (x + 10, y + 27), (x + config.OVERLAY_PANEL_W - 10, y + 27), 1)

        reaction = world.metrics.get("reaction_ms", 0)
        rows = [
            ("ADE", f"{world.metrics.get('ade', 0):.2f}", config.COLORS["text"]),
            ("FDE", f"{world.metrics.get('fde', 0):.2f}", config.COLORS["text"]),
            ("AGENTS", str(len(world.agents)), config.COLORS["text"]),
            ("SIM HZ", f"{world.metrics.get('hz', config.FPS):.1f}", config.COLORS["text"]),
            ("ANOMALY RT", f"{reaction:.0f} ms", config.COLORS["red"] if reaction > 0 else config.COLORS["text_muted"]),
        ]
        for idx, (label, value, value_color) in enumerate(rows):
            row_y = y + 38 + idx * 16
            self._text(label, x + 10, row_y, config.COLORS["text_muted"])
            value_surface = self.font.render(value, True, value_color)
            self.screen.blit(value_surface, (x + config.OVERLAY_PANEL_W - value_surface.get_width() - 10, row_y))

    def _draw_legend_panel(self) -> None:
        x = 12
        y = config.SCREEN_HEIGHT - config.LEGEND_PANEL_H - 12
        self._panel(x, y, config.LEGEND_PANEL_W, config.LEGEND_PANEL_H)
        self._text("LEGEND", x + 10, y + 8, config.COLORS["text_muted"])

        items = [
            ("Cruising", config.COLORS["vehicle_cruising"]),
            ("Decelerating", config.COLORS["vehicle_decel"]),
            ("Stopped", config.COLORS["vehicle_stopped"]),
            ("Yielding", config.COLORS["vehicle_yielding"]),
            ("Parked", config.COLORS["vehicle_parked"]),
        ]
        cursor_x = x + 10
        for label, color in items:
            self.pygame.draw.rect(self.screen, color, (cursor_x, y + 29, 10, 8))
            self._text(label, cursor_x + 14, y + 25, config.COLORS["text"])
            cursor_x += 66 if label not in {"Decelerating", "Yielding"} else 94

        sample_y = y + 54
        self._draw_dashed_line(self.screen, config.COLORS["vehicle_cruising"], (x + 10, sample_y), (x + 42, sample_y), 2, 7, 4)
        self._text("Prediction trail", x + 48, sample_y - 6, config.COLORS["text"])
        self.pygame.draw.circle(self.screen, config.COLORS["anomaly_pulse"], (x + 178, sample_y), 6, 1)
        self._text("Anomaly pulse", x + 190, sample_y - 6, config.COLORS["text"])

    def _draw_controls_panel(self) -> None:
        x = config.SCREEN_WIDTH - config.CONTROLS_PANEL_W - 12
        y = config.SCREEN_HEIGHT - config.CONTROLS_PANEL_H - 12
        self._panel(x, y, config.CONTROLS_PANEL_W, config.CONTROLS_PANEL_H)
        self._text("CONTROLS", x + 10, y + 8, config.COLORS["text_muted"])
        self._text("[A]  inject anomaly", x + 10, y + 27, config.COLORS["text"])
        self._text("[R]  random map", x + 10, y + 43, config.COLORS["text"])
        self._text("[M]  map editor", x + 10, y + 59, config.COLORS["text"])

    def _draw_agent_info_panel(self, world) -> None:
        agent = self._selected_agent(world)
        if not agent:
            return
        x = config.SCREEN_WIDTH - config.INFO_PANEL_WIDTH - 12
        y = 12
        width = config.INFO_PANEL_WIDTH
        height = config.INFO_PANEL_HEIGHT
        self._panel(x, y, width, height)
        self._text("AGENT", x + 10, y + 8, config.COLORS["text_muted"])
        self.pygame.draw.line(self.screen, config.COLORS["overlay_border"], (x + 10, y + 27), (x + width - 10, y + 27), 1)
        state = getattr(agent.state, "value", str(agent.state))
        status = f"PARKED at {agent.destination_name}" if state == "PARKED" else f"Destination: {agent.destination_name or '-'}"
        rows = [
            ("ID", agent.agent_id),
            ("STATE", state),
            ("STATUS", status),
            ("STOP", agent.stop_reason or "-"),
            ("SPEED", f"{agent.velocity:.1f}"),
            ("ROAD", agent.current_road_id or "-"),
            ("DEST", agent.destination_name or "-"),
            ("TYPE", agent.destination_type or "-"),
            ("DEST ID", agent.destination_poi_id or "-"),
            ("ENTRANCE", self._format_point(agent.parking_entrance_target)),
            ("STALL", self._format_point(agent.parking_target)),
            ("ROUTE", str(len(agent.route))),
            ("TARGET", self._format_point(agent.current_target)),
            ("ANOMALY", "true" if agent.anomaly else "false"),
            ("DEBUG", ""),
            ("STOP REASON", agent.stop_reason or "-"),
            ("LIGHT", agent.light_state or "-"),
            ("APPROACH", agent.approach_axis or "-"),
            ("BLOCKING", agent.blocking_agent_id or agent.blocking_vehicle_id or "-"),
            ("BLOCK DIST", self._format_number(agent.blocking_distance)),
            ("BLOCK LAT", self._format_number(agent.blocking_lateral)),
            ("SAME ROAD", "true" if agent.blocking_same_road else "false"),
            ("HEAD ALIGN", self._format_number(agent.blocking_heading_alignment)),
            ("ROUTE OK", "true" if agent.route_valid else "false"),
            ("RESERVED INT", agent.reserved_intersection_id or "-"),
            ("INSIDE INT", agent.inside_intersection_id or "-"),
            ("INT WAIT", f"{agent.intersection_wait_timer:.1f}"),
            ("COMMITTED", "true" if agent.intersection_clear_committed else "false"),
        ]
        if state == "PARKED":
            rows.append(("PARK", f"{agent.parked_timer:.1f}s"))
        for idx, (label, value) in enumerate(rows):
            row_y = y + 38 + idx * 16
            self._text(label, x + 10, row_y, config.COLORS["text_muted"])
            value_text = str(value)[: config.INFO_PANEL_VALUE_CHARS]
            value_surface = self.font.render(value_text, True, config.COLORS["text"])
            self.screen.blit(value_surface, (x + width - value_surface.get_width() - 10, row_y))

    def _panel(self, x: int, y: int, width: int, height: int) -> None:
        panel = self.pygame.Surface((width, height), self.pygame.SRCALPHA)
        panel.fill((*config.COLORS["overlay_bg"], 217))
        self.screen.blit(panel, (x, y))
        self.pygame.draw.rect(self.screen, config.COLORS["overlay_border"], (x, y, width, height), 1)

    def _text(self, text: str, x: int, y: int, color: tuple[int, int, int]) -> None:
        surface = self.font.render(text, True, color)
        self.screen.blit(surface, (x, y))

    def _format_point(self, point) -> str:
        if point is None:
            return "-"
        return f"{point[0]:.0f},{point[1]:.0f}"

    def _format_number(self, value) -> str:
        if value is None:
            return "-"
        return f"{value:.1f}"

    def _darken(self, color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
        return (int(color[0] * factor), int(color[1] * factor), int(color[2] * factor))
