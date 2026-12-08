#!/usr/bin/env bash
cd "$(dirname "$0")"

PIDFILE=.web.pid

if [[ -f $PIDFILE ]] && kill "$(cat $PIDFILE)" 2>/dev/null; then
  echo "Stopped (pid $(cat $PIDFILE))"
else
  pkill -f "http.server .*--directory web|http.server 8000" && echo "Stopped" || echo "Not running"
fi
rm -f $PIDFILE
