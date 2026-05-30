# Architecture

FlowState is organized around a fixed-timestep world loop.

`engine.world.World` owns simulation time, agents, traffic lights, prediction updates, routing updates, logging, and metrics. `engine.agent.Agent` owns vehicle state, physics controls, anomaly behavior, route memory, and finite-state transitions.

All drawing goes through `rendering.renderer.Renderer`. Logic modules should not import Pygame directly except for renderer and the editor entrypoint.

Map JSON is the source of truth for roads, intersections, traffic lights, and spawn points. Runtime code receives typed dataclasses from `map.loader`.
