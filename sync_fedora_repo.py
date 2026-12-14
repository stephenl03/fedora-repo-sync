import json
import logging
import shutil
import subprocess
from pathlib import Path
from urllib.request import urlopen

RELEASES_URL = "https://fedoraproject.org/releases.json"
MIRROR = "mirror.rackspace.com"
REPO_MIRROR_PATH = Path("/mnt/storage-x/repo_mirror/fedora")

logger = logging.getLogger(__name__)


def latest_release() -> int:
    with urlopen(RELEASES_URL, timeout=30) as response:
        releases = json.load(response)

    versions = [
        int(item["version"])
        for item in releases
        if item["variant"] == "Server"
        and item["arch"] == "x86_64"
        and item["version"].isdecimal()
    ]
    if not versions:
        raise ValueError("No stable x86_64 Fedora Server release found")
    return max(versions)


def sync_path(root: Path, source: str, excludes: tuple[str, ...]) -> None:
    destination = root / source
    destination.mkdir(parents=True, exist_ok=True)
    logger.info("Syncing %s to %s", source, destination)
    subprocess.run(
        [
            "rsync",
            "-amH",
            "--timeout=300",
            *(f"--exclude={name}" for name in excludes),
            f"rsync://{MIRROR}/fedora/linux/{source}",
            destination,
        ],
        check=True,
    )


def sync_repository(root: Path) -> None:
    newest = latest_release()
    # Intentionally stay one release behind Fedora.
    for release in (newest - 1, newest - 2):
        sync_path(root, f"releases/{release}/Everything/x86_64/os/", ("debug",))
        sync_path(root, f"updates/{release}/Everything/x86_64/", ("drpms", "debug"))

    # Only retire the old mirror once every transfer has succeeded.
    for tree in ("releases", "updates"):
        location = root / tree / str(newest - 3)
        if location.exists():
            shutil.rmtree(location)
            logger.info("Removed %s", location)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s"
    )
    sync_repository(REPO_MIRROR_PATH)
