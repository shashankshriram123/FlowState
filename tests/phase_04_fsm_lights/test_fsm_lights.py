from engine.agent import Agent, AgentState
from map.schema import TrafficLight


def test_light_cycles_to_red():
    light = TrafficLight("tl1", "i1", cycle_duration=10)
    assert light.state == "GREEN"
    light.step(6)
    assert light.state == "RED"


def test_agent_stops_for_red_light_distance():
    agent = Agent("a1", (0, 0), 0, "r1", velocity=0)
    agent.update_state(None, 10)
    assert agent.state == AgentState.STOPPED
