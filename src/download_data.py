import subprocess
from pathlib import Path

from huggingface_hub import snapshot_download

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

CHARTING_URL = "https://github.com/JeffSackmann/tennis_MatchChartingProject.git"
ARCHIVE_REPO = "Aneeshers/tennis-sackmann-archive"


def download_charting():
    target = RAW_DIR / "tennis_MatchChartingProject"
    if target.exists():
        print("Updating charting data...")
        subprocess.run(["git", "-C", str(target), "pull", "--ff-only"], check=True)
    else:
        print("Downloading charting data...")
        subprocess.run(["git", "clone", "--depth", "1", CHARTING_URL, str(target)], check=True)


def download_archive():
    print("Downloading ATP and Grand Slam data...")
    snapshot_download(
        repo_id=ARCHIVE_REPO,
        repo_type="dataset",
        allow_patterns=["atp/*", "slam_pointbypoint/*"],
        local_dir=RAW_DIR / "sackmann_archive",
    )


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    download_charting()
    download_archive()
    print("All data downloaded to", RAW_DIR)


if __name__ == "__main__":
    main()