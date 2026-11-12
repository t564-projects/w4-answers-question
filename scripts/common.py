"""Shared paths, constants and loaders for the Garmin analysis pipeline.

Run scripts from anywhere:  python scripts/01_build_tables.py
Nothing here ever writes to the original archive.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "work" / "raw"          # working copy of the archive (never the original)
OUT = ROOT / "output"
TAB = OUT / "tables"
FIG = OUT / "figures"
for _p in (RAW, TAB, FIG):
    _p.mkdir(parents=True, exist_ok=True)

# Study window as stated by the user. Data actually starts 2025-04-05 and the
# archive was exported on 2026-11-12, so Apr-2025 and Nov-2026 are both partial.
STUDY_START = pd.Timestamp("2025-04-01")
STUDY_END = pd.Timestamp("2026-11-30")

# Activity types -> broader groups used for the training-mix analysis.
ACTIVITY_GROUP = {
    "cycling": "cycling", "indoor_cycling": "cycling",
    "strength_training": "strength",
    "running": "running", "treadmill_running": "running",
    "lap_swimming": "swimming", "open_water_swimming": "swimming",
    "hiit": "hiit",
    "yoga": "yoga_pilates", "pilates": "yoga_pilates",
}   # everything else -> "other"

# Weeks start on Monday. A weekly wellness mean needs at least this many valid days.
MIN_VALID_DAYS_PER_WEEK = 4


def read_json_list(subdir: str, pattern: str) -> list:
    """Concatenate the top-level lists of every matching JSON file in work/raw/<subdir>."""
    records = []
    files = sorted((RAW / subdir).glob(pattern))
    if not files:
        raise FileNotFoundError(f"No files match {subdir}/{pattern}. Run scripts/00_copy_raw.py first.")
    for f in files:
        records.extend(json.loads(f.read_text()))
    return records


def read_activities() -> list:
    recs = []
    for f in sorted((RAW / "fitness").glob("summarizedActivities_part*.json")):
        for block in json.loads(f.read_text()):
            recs.extend(block["summarizedActivitiesExport"])
    return recs


def epoch_ms_to_date(s: pd.Series) -> pd.Series:
    """Epoch-ms -> naive date. For Garmin '...Local' stamps this yields local wall-clock time."""
    return pd.to_datetime(s, unit="ms").dt.normalize()
