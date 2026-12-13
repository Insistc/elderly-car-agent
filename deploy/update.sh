#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
target=${1:-all}
case "$target" in all|frontend|backend) ;; *) echo 'Usage: sudo sh deploy/update.sh [all|frontend|backend]' >&2; exit 2;; esac
test -s backend/.env || { echo 'Missing backend/.env' >&2; exit 1; }
test -s deploy/auth/htpasswd || { echo 'Missing deploy/auth/htpasswd' >&2; exit 1; }
docker compose config --quiet
# Sequential builds reduce peak memory use. Build succeeds before replacing services.
if [ "$target" = all ]; then
    docker compose --parallel 1 build
    docker compose up -d --wait --wait-timeout 120
else
    docker compose build "$target"
    docker compose up -d --no-deps --wait --wait-timeout 120 "$target"
fi
docker compose ps
