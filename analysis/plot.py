"""Offline plotting utilities."""

from __future__ import annotations

import csv
from pathlib import Path


def plot_metrics(csv_path: Path, output_dir: Path) -> list[Path]:
    """Generate basic metric plots from a metrics CSV."""
    import matplotlib.pyplot as plt

    rows = []
    if csv_path.exists():
        with csv_path.open("r", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / "metrics_summary.png"
    plt.figure(figsize=(8, 4))
    if rows:
        plt.plot([float(row.get("ade", 0)) for row in rows], label="ADE")
        plt.plot([float(row.get("fde", 0)) for row in rows], label="FDE")
        plt.legend()
    else:
        plt.text(0.5, 0.5, "No metrics rows found", ha="center")
    plt.tight_layout()
    plt.savefig(output)
    plt.close()
    return [output]
