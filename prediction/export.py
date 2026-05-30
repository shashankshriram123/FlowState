"""ONNX export for trained trajectory model."""

from __future__ import annotations

from pathlib import Path

import config
from prediction.lstm_model import TrajectoryLSTM


def export_onnx(weights_path: Path = config.DATA_DIR / "lstm.pt", output_path: Path = config.DEFAULT_MODEL_PATH) -> Path:
    """Export trained weights to ONNX."""
    import torch

    model = TrajectoryLSTM()
    model.load_state_dict(torch.load(weights_path, map_location="cpu"))
    model.eval()
    dummy = torch.zeros(1, config.PREDICTION_HISTORY, 2)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(model, dummy, output_path, input_names=["positions"], output_names=["prediction"], opset_version=17)
    return output_path
