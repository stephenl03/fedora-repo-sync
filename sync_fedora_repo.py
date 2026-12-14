import json
import logging
import os
import shutil
import subprocess
from pathlib import Path
from urllib.request import urlopen

RELEASES_URL = "https://fedoraproject.org/releases.json"
MIRROR = "rsync://mirror.rackspace.com/fedora/linux"
ARCHIVE = "rsync://archives.fedoraproject.org/fedora-archive/fedora/linux"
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


def sync_path(root: Path, mirror: str, source: str, excludes: tuple[str, ...]) -> None:
    destination = root / source
    destination.mkdir(parents=True, exist_ok=True)
    logger.info("Syncing %s to %s", source, destination)
    subprocess.run(
        [
            "rsync",
            "-amH",
            "--timeout=300",
            *(f"--exclude={name}" for name in excludes),
            f"{mirror}/{source}",
            destination,
        ],
        check=True,
    )


def release_mirror(release: int, newest: int) -> str:
    if newest - release < 2:
        return MIRROR
    # A release may still be on the primary mirror during the archive transition.
    metadata = f"updates/{release}/Everything/x86_64/repodata/repomd.xml"
    for mirror in (ARCHIVE, MIRROR):
        result = subprocess.run(
            ["rsync", "--list-only", "--timeout=60", f"{mirror}/{metadata}"],
            check=False,
            stdout=subprocess.DEVNULL,
        )
        if result.returncode == 0:
            return mirror
    raise RuntimeError(f"No update metadata available for Fedora {release}")


def sync_repository(root: Path, previous: int, pinned: set[int]) -> None:
    newest = latest_release()
    if not 0 <= previous < newest or any(not 1 <= v <= newest for v in pinned):
        raise ValueError("Invalid previous release count or pinned release")
    selected = set(range(newest - previous, newest + 1)) | pinned
    for release in sorted(selected, reverse=True):
        mirror = release_mirror(release, newest)
        sync_path(root, mirror, f"releases/{release}/Everything/x86_64/os/", ("debug",))
        sync_path(
            root, mirror, f"updates/{release}/Everything/x86_64/", ("drpms", "debug")
        )

    # Retire only the release just outside the window after every sync succeeds.
    expired = newest - previous - 1
    if expired in pinned:
        return
    for tree in ("releases", "updates"):
        location = root / tree / str(expired)
        if location.exists():
            shutil.rmtree(location)
            logger.info("Removed %s", location)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s"
    )
    previous = int(os.getenv("PREVIOUS_RELEASES", "2"))
    pinned = {
        int(v) for v in os.getenv("PINNED_RELEASES", "34,42").split(",") if v.strip()
    }
    sync_repository(REPO_MIRROR_PATH, previous, pinned)
