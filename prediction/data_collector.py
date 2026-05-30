"""Trajectory logging and sequence extraction."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

import config


class TrajectoryLogger:
    """Append simulation trajectory rows to CSV."""

    headers = ["timestamp", "agent_id", "x", "y", "heading", "velocity", "road_id", "state"]

    def __init__(self, path: Path) -> None:
        """Create a logger and write headers."""
        path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = path.open("w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.handle)
        self.writer.writerow(self.headers)

    def log(self, timestamp: float, agent) -> None:
        """Log one agent sample."""
        self.writer.writerow([timestamp, agent.agent_id, agent.position[0], agent.position[1], agent.heading, agent.velocity, agent.road_id, agent.state.value])

    def close(self) -> None:
        """Close the CSV file."""
        self.handle.close()


def sequences_from_csv(csv_path: Path, output_path: Path, history: int = config.PREDICTION_HISTORY, horizon: int = config.PREDICTION_HORIZON) -> np.ndarray:
    """Slice raw trajectories into supervised learning sequences."""
    by_agent: dict[str, list[tuple[float, float]]] = {}
    with csv_path.open("r", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            by_agent.setdefault(row["agent_id"], []).append((float(row["x"]), float(row["y"])))
    inputs = []
    labels = []
    for points in by_agent.values():
        window = history + horizon
        for idx in range(0, max(0, len(points) - window + 1)):
            inputs.append(points[idx : idx + history])
            labels.append(points[idx + history : idx + window])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if inputs:
        array = np.array({"inputs": np.array(inputs, dtype=np.float32), "labels": np.array(labels, dtype=np.float32)}, dtype=object)
    else:
        array = np.array({"inputs": np.empty((0, history, 2), dtype=np.float32), "labels": np.empty((0, horizon, 2), dtype=np.float32)}, dtype=object)
    np.save(output_path, array)
    return array
