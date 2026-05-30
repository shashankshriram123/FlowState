# Prediction

Trajectory collection writes one row per agent per frame:

```text
timestamp, agent_id, x, y, heading, velocity, road_id, state
```

`prediction.data_collector.sequences_from_csv` converts raw CSV rows into supervised samples:

- Input: 10 historical `(x, y)` points
- Label: 5 future `(x, y)` points

`prediction.lstm_model.TrajectoryLSTM` defines the PyTorch model. `prediction.export.export_onnx` exports trained weights to ONNX. `prediction.inference.Predictor` uses ONNX Runtime when a model exists and falls back to deterministic constant-velocity prediction otherwise.

ADE and FDE live in `analysis.metrics`.
