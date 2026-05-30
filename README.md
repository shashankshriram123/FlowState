# FlowState

FlowState is a 2D multi-agent traffic simulator for testing predictive collision avoidance and congestion-aware routing. V1 focuses on vehicle behavior, traffic lights, trajectory prediction, anomaly injection, and ADE/FDE metrics; V2 adds dynamic A* routing with density-based edge weights.

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py --mode sim
```

For a non-visual smoke test:

```bash
python main.py --mode sim --headless --seconds 3
```

## Modes

```bash
python main.py --mode sim       # visual V1 simulator
python main.py --mode collect   # collect trajectories and build sequences
python main.py --mode editor    # editor scaffold that saves a generated map
python main.py --mode optimize  # V2 routing-enabled simulator
python main.py --mode plot      # generate metric plots
```

Press `A` in visual simulation mode to inject an anomaly into a random agent.

## Results To Report

| Metric | Meaning | Source |
|---|---|---|
| ADE | Average prediction displacement error | live overlay / metrics |
| FDE | Final prediction displacement error | live overlay / metrics |
| Anomaly reaction time | Time from anomaly injection to detection | live overlay |
| Max stable agent count | Performance ceiling at 20Hz | benchmark runs |
| Wait time reduction | V2 routing improvement over static routes | optimizer comparison |

## Documentation

See `docs/` for architecture, maps, prediction, routing, and testing details. Each phase-specific test folder under `tests/` has a README with expected behavior and a checklist.
