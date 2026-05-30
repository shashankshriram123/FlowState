# Phase 7 Test Notes

Proves trajectory CSV rows can be sliced into model-ready sequences.

Run with `pytest tests/phase_07_data_collection`.

Expected behavior: 16 points produce two samples with 10-step inputs and 5-step labels.

Known limitation: long-run dataset quality requires manual collection runs.

Pass checklist: output arrays have expected input and label shapes.
