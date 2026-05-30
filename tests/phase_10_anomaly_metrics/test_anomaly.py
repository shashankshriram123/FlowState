from engine.agent import Agent, AnomalyType


def test_anomaly_can_be_injected():
    agent = Agent("a1", (0, 0), 0, "r1")
    selected = agent.inject_anomaly(AnomalyType.SUDDEN_STOP)
    assert selected == AnomalyType.SUDDEN_STOP
    assert agent.anomaly == AnomalyType.SUDDEN_STOP
