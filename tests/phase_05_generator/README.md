# Phase 5 Test Notes

Proves deterministic procedural map generation.

Run with `pytest tests/phase_05_generator`.

Expected behavior: the same seed creates identical valid map JSON.

Known limitation: advanced no-dead-end guarantees can be tightened as the generator matures.

Pass checklist: generated maps parse through the standard loader.
