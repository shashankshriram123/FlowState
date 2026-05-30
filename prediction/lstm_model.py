"""PyTorch LSTM trajectory model."""

from __future__ import annotations

try:
    import torch
    from torch import nn
except Exception:  # pragma: no cover
    torch = None
    nn = object

import config


if torch:

    class TrajectoryLSTM(nn.Module):
        """Predicts five future xy points from ten historical xy points."""

        def __init__(self, hidden_size: int = 128) -> None:
            """Create the LSTM model."""
            super().__init__()
            self.lstm = nn.LSTM(input_size=2, hidden_size=hidden_size, batch_first=True)
            self.head = nn.Linear(hidden_size, config.PREDICTION_HORIZON * 2)

        def forward(self, x):
            """Run a forward pass."""
            output, _ = self.lstm(x)
            final = output[:, -1, :]
            return self.head(final).reshape(-1, config.PREDICTION_HORIZON, 2)
else:

    class TrajectoryLSTM:  # pragma: no cover
        """Placeholder when PyTorch is not installed."""

        def __init__(self, *args, **kwargs) -> None:
            """Raise a helpful dependency error."""
            raise RuntimeError("Install torch to use TrajectoryLSTM")
