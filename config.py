"""Global configuration values for FlowState."""

from __future__ import annotations

from pathlib import Path

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
SIDEBAR_WIDTH = 256
FPS = 20
DT = 1.0 / FPS

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
DEFAULT_MAP_PATH = ROOT_DIR / "map" / "maps" / "default.json"
DEFAULT_TRAJECTORY_CSV = DATA_DIR / "trajectories.csv"
DEFAULT_SEQUENCE_PATH = DATA_DIR / "sequences.npy"
DEFAULT_METRICS_CSV = DATA_DIR / "metrics.csv"
DEFAULT_MODEL_PATH = DATA_DIR / "model.onnx"

ROAD_WIDTH = 44
VEHICLE_LENGTH = 28
VEHICLE_WIDTH = 16
MAX_SPEED = 90.0
DEFAULT_SPEED = 48.0
MAX_ACCELERATION = 45.0
MAX_BRAKE = 120.0
FOLLOW_DISTANCE = 58.0
LIGHT_STOP_DISTANCE = 56.0
WRAP_MARGIN = 40.0

PREDICTION_HISTORY = 10
PREDICTION_HORIZON = 5
PREDICTIVE_COLLISION_DISTANCE = 32.0
PREDICTIVE_COLLISION_SECONDS = 3.0
ANOMALY_ERROR_THRESHOLD = 35.0
ANOMALY_CONSECUTIVE_FRAMES = 3

ROUTING_DENSITY_INTERVAL = 1.0
ROUTING_REROUTE_INTERVAL = 5.0
CONGESTION_PENALTY = 12.0

COLORS = {
    "background": (28, 43, 26),
    "road": (44, 44, 42),
    "road_line": (136, 135, 128),
    "intersection": (56, 56, 54),
    "vehicle_cruising": (24, 95, 165),
    "vehicle_decel": (133, 79, 11),
    "vehicle_stopped": (121, 31, 31),
    "vehicle_yielding": (60, 52, 137),
    "vehicle_anomaly": (153, 60, 29),
    "windshield_cruising": (133, 183, 235),
    "windshield_decel": (250, 199, 117),
    "windshield_stopped": (247, 193, 193),
    "windshield_yielding": (206, 203, 246),
    "windshield_anomaly": (245, 196, 179),
    "anomaly_pulse": (216, 90, 48),
    "prediction_trail": None,
    "green": (99, 153, 34),
    "red": (226, 75, 74),
    "text": (235, 238, 241),
    "text_muted": (136, 135, 128),
    "overlay_bg": (17, 17, 16),
    "overlay_border": (95, 94, 90),
    "sidebar": (36, 41, 48),
}

WINDSHIELD_RATIO = 0.45
WINDSHIELD_HEIGHT_RATIO = 0.55
ARROW_LENGTH = 14
LIGHT_RECT_W = 10
LIGHT_RECT_H = 20
LIGHT_RADIUS = 4
PULSE_RING_RADII = (22, 32)
PULSE_RING_ALPHAS = (70, 35)
OVERLAY_PANEL_W = 180
OVERLAY_PANEL_H = 128
OVERLAY_PANEL_X = 12
OVERLAY_PANEL_Y = 12
LEGEND_PANEL_W = 310
LEGEND_PANEL_H = 72
CONTROLS_PANEL_W = 210
CONTROLS_PANEL_H = 72
STATE_BADGE_H = 13
STATE_BADGE_PADDING = 4
FONT_MONO_SIZE = 11
FONT_BADGE_SIZE = 9
