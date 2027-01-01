# HostLowMemory

**Severity:** warning

## What it means
Less than 10% of the machine's memory has been available for 5 minutes. The kernel may soon kill processes.

## Check
```bash
free -h                                                 # "available" is the number that matters
ps -eo pid,user,%mem,rss,comm --sort=-%mem | head       # who uses it
docker stats --no-stream                                # per container
sudo dmesg -T | grep -i 'out of memory'                 # has anything been killed already?
```

## Likely causes
A memory leak, too many processes for the machine, or a limit that is missing on a container.

## Fix
Restart the leaking process to buy time, then fix the leak or set limits.

## Escalate when
Processes are already being killed.
