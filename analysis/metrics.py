"""Simulation and prediction metrics."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import config


def ade(predicted, actual) -> float:
    """Compute average displacement error."""
    if not predicted or not actual:
        return 0.0
    n = min(len(predicted), len(actual))
    return sum(math.dist(predicted[idx], actual[idx]) for idx in range(n)) / n


def fde(predicted, actual) -> float:
    """Compute final displacement error."""
    if not predicted or not actual:
        return 0.0
    return math.dist(predicted[min(len(predicted), len(actual)) - 1], actual[min(len(predicted), len(actual)) - 1])


@dataclass
class MetricsTracker:
    """Tracks live metrics and anomaly reaction time."""

    injections: dict[str, tuple[float, str]] = field(default_factory=dict)
    consecutive_errors: dict[str, int] = field(default_factory=dict)
    reaction_ms: float = 0.0

    def record_injection(self, timestamp: float, agent_id: str, anomaly: str) -> None:
        """Record anomaly injection time."""
        self.injections[agent_id] = (timestamp, anomaly)

    def update(self, timestamp: float, agents) -> dict:
        """Update live metrics from current agent states."""
        errors = []
        for agent in agents:
            if agent.prediction and agent.history:
                error = math.dist(agent.prediction[0], agent.position)
                errors.append(error)
                if agent.agent_id in self.injections:
                    count = self.consecutive_errors.get(agent.agent_id, 0)
                    self.consecutive_errors[agent.agent_id] = count + 1 if error > config.ANOMALY_ERROR_THRESHOLD else 0
                    if self.consecutive_errors[agent.agent_id] >= config.ANOMALY_CONSECUTIVE_FRAMES and self.reaction_ms == 0:
                        self.reaction_ms = (timestamp - self.injections[agent.agent_id][0]) * 1000
        avg = sum(errors) / len(errors) if errors else 0.0
        return {"ade": avg, "fde": max(errors) if errors else 0.0, "reaction_ms": self.reaction_ms, "agent_count": len(agents)}
