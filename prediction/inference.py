"""ONNX inference wrapper with deterministic fallback prediction."""

from __future__ import annotations

import math
from pathlib import Path

import config


class Predictor:
    """Predicts future agent positions."""

    def __init__(self, model_path: Path | None = None) -> None:
        """Load ONNX Runtime session when available."""
        self.model_path = model_path or config.DEFAULT_MODEL_PATH
        self.session = None
        if self.model_path.exists():
            try:
                import onnxruntime as ort

                self.session = ort.InferenceSession(str(self.model_path))
            except Exception:
                self.session = None

    def predict(
        self,
        history: list[tuple[float, float]],
        current: tuple[float, float] | None = None,
        heading: float = 0.0,
        velocity: float = 0.0,
    ) -> list[tuple[float, float]]:
        """Return predicted future positions."""
        if self.session and len(history) >= config.PREDICTION_HISTORY:
            return self._predict_onnx(history[-config.PREDICTION_HISTORY :])
        if current is None:
            current = history[-1] if history else (0.0, 0.0)
        return [
            (
                current[0] + math.cos(heading) * velocity * config.DT * (idx + 1),
                current[1] + math.sin(heading) * velocity * config.DT * (idx + 1),
            )
            for idx in range(config.PREDICTION_HORIZON)
        ]

    def _predict_onnx(self, history: list[tuple[float, float]]) -> list[tuple[float, float]]:
        import numpy as np

        input_name = self.session.get_inputs()[0].name
        array = np.array(history, dtype=np.float32)[None, :, :]
        result = self.session.run(None, {input_name: array})[0][0]
        return [(float(x), float(y)) for x, y in result]
