#!/bin/sh
set -eu

mkdir -p /app/data

if [ "$(id -u)" = "0" ]; then
  chown -R appuser:appuser /app/data 2>/dev/null || chmod -R a+rwX /app/data 2>/dev/null || true
  exec setpriv --reuid=10001 --regid=10001 --clear-groups "$@"
fi

exec "$@"
