#!/bin/sh

chown -R botuser:botuser /smm-bot/data /smm-bot/logs /smm-bot/config /smm-bot/input
chown botuser:botuser /smm-bot/*.session /smm-bot/.env /smm-bot/credentials.json 2>/dev/null || true
if [ "$1" = "busybox" ] && [ "$2" = "crond" ]; then
    exec "$@"
else
    exec gosu botuser "$@"
fi