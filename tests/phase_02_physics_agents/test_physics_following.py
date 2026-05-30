from engine.agent import Agent, AgentState
from engine.physics import integrate


def test_integrate_moves_by_velocity():
    assert integrate((0, 0), 0, 20, 0.5) == (10, 0)


def test_agent_decelerates_for_obstacle():
    agent = Agent("a1", (0, 0), 0, "r1", velocity=30)
    agent.update_state(obstacle_distance=10, red_light_distance=None)
    assert agent.state == AgentState.DECELERATING
