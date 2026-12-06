#!/bin/sh
# Keep a cron job's log under a size: past it (default 5 MB) the log moves to <log>.1, replacing
# the older one, so at most about twice the size is kept. Run before the job appends to it:
#   sh scripts/rotate_log.sh logs/daily_pipeline.log; <job> >> logs/daily_pipeline.log 2>&1
# (RV-67 of the 2026-12-05 audit)
log="$1"
max="${2:-5000000}"
[ -n "$log" ] || { echo "usage: rotate_log.sh <log> [max bytes]" >&2; exit 2; }
if [ -f "$log" ] && [ "$(wc -c < "$log")" -gt "$max" ]; then
  mv -f "$log" "$log.1"
fi
exit 0
