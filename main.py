"""Command-line entrypoint for FlowState."""

from __future__ import annotations

import argparse
from pathlib import Path

import config
from analysis.plot import plot_metrics
from engine.world import World
from map.editor import run_editor
from map.loader import load_map
from prediction.data_collector import TrajectoryLogger, sequences_from_csv
from rendering.renderer import Renderer


def build_parser() -> argparse.ArgumentParser:
    """Build the FlowState command-line parser."""
    parser = argparse.ArgumentParser(description="FlowState traffic simulator")
    parser.add_argument(
        "--mode",
        choices=("sim", "collect", "editor", "optimize", "plot"),
        default="sim",
        help="Runtime mode.",
    )
    parser.add_argument("--map", default=str(config.DEFAULT_MAP_PATH), help="Map JSON path.")
    parser.add_argument("--agents", type=int, default=8, help="Number of agents to spawn.")
    parser.add_argument("--seconds", type=float, default=0.0, help="Optional headless run duration.")
    parser.add_argument("--collect", action="store_true", help="Enable trajectory logging.")
    parser.add_argument("--headless", action="store_true", help="Run without opening a Pygame window.")
    parser.add_argument("--output", default=str(config.DEFAULT_TRAJECTORY_CSV), help="Output CSV path.")
    return parser


def run_simulation(args: argparse.Namespace) -> None:
    """Run the simulator in visual or headless mode."""
    sim_map = load_map(Path(args.map))
    optimize = args.mode == "optimize"
    logger = None
    if args.collect or args.mode == "collect":
        logger = TrajectoryLogger(Path(args.output))

    world = World(sim_map=sim_map, agent_count=args.agents, optimize=optimize, logger=logger)
    if args.headless or args.seconds > 0:
        steps = int((args.seconds or 5.0) * config.FPS)
        for _ in range(steps):
            world.step(config.DT)
        if logger:
            logger.close()
            sequences_from_csv(Path(args.output), config.DEFAULT_SEQUENCE_PATH)
        return

    renderer = Renderer(config.SCREEN_WIDTH, config.SCREEN_HEIGHT)
    renderer.run(world)


def main() -> None:
    """Dispatch FlowState commands."""
    args = build_parser().parse_args()
    config.DATA_DIR.mkdir(exist_ok=True)

    if args.mode == "editor":
        run_editor(Path(args.map))
    elif args.mode == "plot":
        plot_metrics(config.DEFAULT_METRICS_CSV, config.DATA_DIR)
    else:
        run_simulation(args)


if __name__ == "__main__":
    main()
