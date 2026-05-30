import numpy as np

from analysis.metrics import ade, fde


def test_ade_fde():
    predicted = [(0, 0), (3, 4)]
    actual = [(0, 0), (0, 0)]
    assert ade(predicted, actual) == 2.5
    assert fde(predicted, actual) == 5.0


def test_lstm_shape_if_torch_available():
    try:
        import torch
        from prediction.lstm_model import TrajectoryLSTM
    except Exception:
        return
    model = TrajectoryLSTM()
    output = model(torch.tensor(np.zeros((2, 10, 2)), dtype=torch.float32))
    assert tuple(output.shape) == (2, 5, 2)
