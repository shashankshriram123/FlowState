from map.generator import generate_map, has_no_dead_ends
from map.loader import parse_map


def test_generator_is_deterministic():
    assert generate_map(seed=7) == generate_map(seed=7)


def test_generated_map_validates():
    data = generate_map(seed=42)
    sim_map = parse_map(data)
    assert sim_map.roads
    assert has_no_dead_ends(data)
