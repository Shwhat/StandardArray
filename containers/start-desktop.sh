#!/bin/sh
set -eu
Xvfb "$DISPLAY" -screen 0 1600x1000x24 -nolisten tcp &
display_pid=$!
trap 'kill $(jobs -p) 2>/dev/null || true' EXIT
for attempt in $(seq 1 50); do
    xdpyinfo >/dev/null 2>&1 && break
    kill -0 "$display_pid"
    sleep 0.2
done
xdpyinfo >/dev/null
openbox &
x11vnc -display "$DISPLAY" -listen 127.0.0.1 -forever -nevershared -dontdisconnect -nopw -rfbport 5900 &
websockify --web /usr/share/novnc 6080 127.0.0.1:5900 &
(cd /opt/standardarray && waitress-serve --listen=0.0.0.0:8081 workspace:app) &
while /opt/freecad/AppRun; do sleep 1; done
