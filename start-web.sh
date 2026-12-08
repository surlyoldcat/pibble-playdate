#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"
PIDFILE=.web.pid

if [[ -f $PIDFILE ]] && kill -0 "$(cat $PIDFILE)" 2>/dev/null; then
  echo "Already running (pid $(cat $PIDFILE)) at http://localhost:$PORT"
  exit 0
fi

nohup python3 -m http.server "$PORT" --directory web >/dev/null 2>&1 &
echo $! > $PIDFILE
echo "Started (pid $!) at http://localhost:$PORT"
