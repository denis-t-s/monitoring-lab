# HostDiskAlmostFull

**Severity:** warning

## What it means
A writable filesystem has had less than 10% free space for 5 minutes. When it fills up, services start failing in confusing ways.

## Check
```bash
df -h                                     # which filesystem?
sudo du -xh /var | sort -rh | head -n 15  # what is big?
journalctl --disk-usage                   # system logs
docker system df                          # images, containers, volumes
```

## Likely causes
Logs without rotation, old Docker images, backups or temporary files that are never cleaned.

## Fix
Delete only what you understand. `docker system prune` removes stopped containers, unused networks and dangling images. Then fix the cause (log rotation, retention), or grow the disk.

## Escalate when
The disk will be full within hours, or it holds a database.
