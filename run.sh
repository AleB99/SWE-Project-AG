#!/usr/bin/env bash
# Start the local stack and advertise the host's LAN address in invitation links.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [[ -z "${LIVEQA_PUBLIC_HOST:-}" ]] && command -v ip >/dev/null 2>&1; then
    LIVEQA_PUBLIC_HOST=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '
        { for (i = 1; i < NF; i++) if ($i == "src") { print $(i + 1); exit } }
    ') || true
fi

if [[ -z "${LIVEQA_PUBLIC_HOST:-}" ]]; then
    printf 'Could not detect a LAN IP. Run LIVEQA_PUBLIC_HOST=<your LAN IP> ./run.sh\n' >&2
    exit 1
fi
export LIVEQA_PUBLIC_HOST

if command -v podman-compose >/dev/null 2>&1; then
    compose=(podman-compose)
elif command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    compose=(docker compose)
else
    printf 'Install podman-compose or Docker Compose to start Live Q&A.\n' >&2
    exit 1
fi

printf 'Live Q&A URL: http://%s:8080\n' "$LIVEQA_PUBLIC_HOST"
exec "${compose[@]}" up --build -d "$@"
