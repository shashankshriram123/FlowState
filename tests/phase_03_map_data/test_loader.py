import pytest

from map.loader import MapValidationError, load_map, parse_map


def test_default_map_loads():
    sim_map = load_map(__import__("config").DEFAULT_MAP_PATH)
    assert sim_map.roads
    assert sim_map.spawn_points


def test_invalid_map_fails():
    with pytest.raises(MapValidationError):
        parse_map({"meta": {}})
