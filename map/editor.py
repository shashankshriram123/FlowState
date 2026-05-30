"""Minimal map editor state and Pygame editor entrypoint."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from map.generator import generate_map


@dataclass
class EditorState:
    """Serializable editor state for map-building tests and UI."""

    map_data: dict = field(default_factory=generate_map)

    def clear(self) -> None:
        """Clear the editor canvas."""
        self.map_data = {"meta": {"name": "empty", "grid_size": 0, "seed": None}, "roads": [], "intersections": [], "traffic_lights": [], "spawn_points": []}

    def save(self, path: Path) -> None:
        """Save the current map as JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            json.dump(self.map_data, handle, indent=2)

    def load(self, path: Path) -> None:
        """Load the current map from JSON."""
        with path.open("r", encoding="utf-8") as handle:
            self.map_data = json.load(handle)

    def generate(self, seed: int = 42) -> None:
        """Replace the canvas with a generated map."""
        self.map_data = generate_map(seed=seed)


def run_editor(path: Path) -> None:
    """Run a minimal editor workflow.

    The full visual editor is intentionally lightweight in this first implementation:
    it ensures save/load/generate state behavior is present and leaves rich pyimgui
    controls as the next UI refinement.
    """
    state = EditorState()
    state.save(path)
    print(f"Editor scaffold saved generated map to {path}")
