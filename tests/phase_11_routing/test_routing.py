from routing.astar import astar
from routing.density import update_edge_weights
from routing.graph import RoadGraph


class AgentStub:
    road_id = "r1"


def test_astar_route():
    graph = RoadGraph(positions={"a": (0, 0), "b": (1, 0), "c": (2, 0)}, edges={"a": {"b": 1}, "b": {"c": 1}, "c": {}})
    assert astar(graph, "a", "c") == ["a", "b", "c"]


def test_density_increases_weight():
    graph = RoadGraph(positions={"a": (0, 0), "b": (1, 0)}, edges={"a": {"b": 1}, "b": {"a": 1}}, road_edges={"r1": ("a", "b")})
    update_edge_weights(graph, [AgentStub()])
    assert graph.edges["a"]["b"] > 1
