# fedora-repo-sync

Run `python sync_fedora_repo.py` with Python 3.14 and rsync. Mount persistent storage at `/mnt/storage-x/repo_mirror/fedora`. Each selected release includes the x86_64 Everything installation and update trees, excluding debug packages and delta RPMs. Plan storage for multiple full mirrors.

- `PREVIOUS_RELEASES` defaults to `2`. Set it to `0` for only the newest stable release plus pins.
- `PINNED_RELEASES` defaults to `34,42`. Set it to an empty string to disable pins. Pins inside the rolling window are synced once.

With Fedora 45 current, the default order is 45, 44, 43, 42, 34. Older releases use Fedora’s archive when available. Archived releases no longer receive security updates.

After all transfers succeed, the script removes the release immediately outside the rolling window unless pinned. Removing older pins does not automatically delete their files.
