from engine.collision import paths_intersect
from prediction.inference import Predictor


def test_fallback_prediction_shape():
    result = Predictor().predict([], (0, 0), 0, 10)
    assert len(result) == 5


def test_path_intersection_detection():
    assert paths_intersect([(0, 0)], [(10, 0)], threshold=12)
