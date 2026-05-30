# Phase 8 Test Notes

Proves ADE/FDE calculations and LSTM output shape when PyTorch is installed.

Run with `pytest tests/phase_08_lstm`.

Expected behavior: metrics are correct and the model returns `(batch, 5, 2)`.

Known limitation: training quality depends on collected trajectory data.

Pass checklist: metrics test passes; model test passes or skips when PyTorch is unavailable.
