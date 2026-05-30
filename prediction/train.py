"""Training script for the trajectory LSTM."""

from __future__ import annotations

from pathlib import Path

import numpy as np

import config
from prediction.lstm_model import TrajectoryLSTM


def train(sequence_path: Path = config.DEFAULT_SEQUENCE_PATH, output_path: Path = config.DATA_DIR / "lstm.pt", epochs: int = 50) -> Path:
    """Train the LSTM model and save weights."""
    import torch
    from torch import nn

    data = np.load(sequence_path, allow_pickle=True).item()
    x = torch.tensor(data["inputs"], dtype=torch.float32)
    y = torch.tensor(data["labels"], dtype=torch.float32)
    split = max(1, int(len(x) * 0.8))
    model = TrajectoryLSTM()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    loss_fn = nn.MSELoss()
    best = float("inf")
    for _ in range(epochs):
        model.train()
        optimizer.zero_grad()
        loss = loss_fn(model(x[:split]), y[:split])
        loss.backward()
        optimizer.step()
        model.eval()
        with torch.no_grad():
            val_loss = loss_fn(model(x[split:]), y[split:]) if split < len(x) else loss
        if float(val_loss) < best:
            best = float(val_loss)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            torch.save(model.state_dict(), output_path)
    return output_path
