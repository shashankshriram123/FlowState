import csv

from prediction.data_collector import sequences_from_csv


def test_sequence_slicing(tmp_path):
    path = tmp_path / "trajectories.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["timestamp", "agent_id", "x", "y", "heading", "velocity", "road_id", "state"])
        for idx in range(16):
            writer.writerow([idx, "a1", idx, idx * 2, 0, 1, "r1", "CRUISING"])
    array = sequences_from_csv(path, tmp_path / "seq.npy")
    data = array.item()
    assert data["inputs"].shape == (2, 10, 2)
    assert data["labels"].shape == (2, 5, 2)
