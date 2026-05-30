import config
from main import build_parser


def test_cli_defaults_to_sim():
    args = build_parser().parse_args([])
    assert args.mode == "sim"


def test_default_map_path_exists():
    assert config.DEFAULT_MAP_PATH.exists()


def test_core_imports():
    import analysis.metrics
    import engine.world
    import map.loader
    import prediction.inference
    import rendering.renderer
    import routing.astar

    assert analysis.metrics
    assert engine.world
    assert map.loader
    assert prediction.inference
    assert rendering.renderer
    assert routing.astar
