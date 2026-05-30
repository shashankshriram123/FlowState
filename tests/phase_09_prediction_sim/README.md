# Phase 9 Test Notes

Proves prediction fallback shape and path conflict detection.

Run with `pytest tests/phase_09_prediction_sim`.

Expected behavior: predictor returns five future points and nearby paths intersect.

Known limitation: ONNX latency should be benchmarked after a trained model exists.

Pass checklist: prediction and intersection tests pass.
