import config
from engine.agent import Agent


def test_agent_moves_forward():
    agent = Agent("a1", (0.0, 0.0), 0.0, "r1", velocity=10.0, max_speed=10.0)
    agent.step(1.0, (config.SCREEN_WIDTH, config.SCREEN_HEIGHT))
    assert agent.position[0] > 0
