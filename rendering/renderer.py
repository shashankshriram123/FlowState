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
            world.step(config.DT)
            self.draw(world)
            self.pygame.display.flip()
            self.clock.tick(config.FPS)
        self.pygame.quit()

    def draw(self, world) -> None:
        """Draw a complete frame."""
        self.screen.fill(config.COLORS["background"])
        self.draw_map(world.sim_map)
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
            x, y = intersection.position
            rect = pygame.Rect(0, 0, config.LIGHT_RECT_W, config.LIGHT_RECT_H)
            rect.center = (x, y - 6)
            pygame.draw.rect(self.screen, config.COLORS["overlay_bg"], rect, border_radius=2)
            red_color = config.COLORS["red"] if light.state == "RED" else (51, 51, 51)
            green_color = config.COLORS["green"] if light.state == "GREEN" else (51, 51, 51)
            pygame.draw.circle(self.screen, red_color, (rect.centerx, rect.top + 5), config.LIGHT_RADIUS)
            pygame.draw.circle(self.screen, green_color, (rect.centerx, rect.bottom - 5), config.LIGHT_RADIUS)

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
        return config.COLORS["vehicle_cruising"], config.COLORS["windshield_cruising"]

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
        ]
        cursor_x = x + 10
        for label, color in items:
            self.pygame.draw.rect(self.screen, color, (cursor_x, y + 29, 10, 8))
            self._text(label, cursor_x + 14, y + 25, config.COLORS["text"])
            cursor_x += 72 if label != "Decelerating" else 96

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

    def _panel(self, x: int, y: int, width: int, height: int) -> None:
        panel = self.pygame.Surface((width, height), self.pygame.SRCALPHA)
        panel.fill((*config.COLORS["overlay_bg"], 217))
        self.screen.blit(panel, (x, y))
        self.pygame.draw.rect(self.screen, config.COLORS["overlay_border"], (x, y, width, height), 1)

    def _text(self, text: str, x: int, y: int, color: tuple[int, int, int]) -> None:
        surface = self.font.render(text, True, color)
        self.screen.blit(surface, (x, y))

    def _darken(self, color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
        return (int(color[0] * factor), int(color[1] * factor), int(color[2] * factor))
