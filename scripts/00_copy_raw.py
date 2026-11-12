"""Step 0 - copy ONLY the files needed for the analysis from the Garmin archive into ./work/raw.

Usage:  python scripts/00_copy_raw.py [path/to/"Garmin data"]

* The source is opened read-only and never modified.
* Only whitelisted files are copied. Profile/device/social folders, hydration logs,
  zipped backups, gear, workouts and personal-record files are NOT copied.
* File names that embed an e-mail address are renamed to neutral names.
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import RAW  # noqa: E402

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Downloads" / "Garmin data"
base = src / "DI_CONNECT"
if not base.is_dir():
    sys.exit(f"Archive not found: {base}")

WHITELIST = [  # (source sub-folder, glob, destination sub-folder)
    ("DI-Connect-Aggregator", "UDSFile_*.json", "aggregator"),
    ("DI-Connect-Wellness", "*_sleepData.json", "wellness"),
    ("DI-Connect-Wellness", "*_healthStatusData.json", "wellness"),
    ("DI-Connect-Metrics", "MetricsMaxMetData_*.json", "metrics"),
    ("DI-Connect-Metrics", "MetricsAcuteTrainingLoad_*.json", "metrics"),
    ("DI-Connect-Metrics", "TrainingReadinessDTO_*.json", "metrics"),
    ("DI-Connect-Metrics", "TrainingHistory_*.json", "metrics"),
]

n = 0
for sub, pat, dest in WHITELIST:
    (RAW / dest).mkdir(parents=True, exist_ok=True)
    for f in sorted((base / sub).glob(pat)):
        shutil.copyfile(f, RAW / dest / f.name)
        n += 1

(RAW / "fitness").mkdir(parents=True, exist_ok=True)
acts = sorted((base / "DI-Connect-Fitness").glob("*_summarizedActivities.json"))
for i, f in enumerate(acts, 1):  # drops the e-mail from the file name
    shutil.copyfile(f, RAW / "fitness" / f"summarizedActivities_part{i}.json")
    n += 1
print(f"Copied {n} files into {RAW}")
