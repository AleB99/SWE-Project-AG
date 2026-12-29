#!/bin/sh
# Start the app with an address phones on the same network can reach.
set -eu
cd "$(dirname "$0")"

if [ -z "${LIVEQA_PUBLIC_HOST:-}" ]; then
  if [ "$(uname -s)" = Darwin ]; then
    interface=$(route -n get default 2>/dev/null | awk '/interface:/{print $2; exit}')
    LIVEQA_PUBLIC_HOST=$(ipconfig getifaddr "$interface" 2>/dev/null || true)
  elif command -v ip >/dev/null 2>&1; then
    LIVEQA_PUBLIC_HOST=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i=1; i<=NF; i++) if ($i == "src") {print $(i+1); exit}}' || true)
  fi
fi
export LIVEQA_PUBLIC_HOST

if [ -z "${LIVEQA_PUBLIC_HOST:-}" ]; then
  echo "No network address found; open the app using its LAN address or set LIVEQA_PUBLIC_HOST." >&2
fi

if command -v docker >/dev/null 2>&1; then
  exec docker compose up --build -d
else
  exec podman-compose up --build -d
fi
