#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd
)"

cd "$PROJECT_ROOT"

set -a

source .env.auth.local

BACKEND_AUTH_DOMAIN="$AUTH0_DOMAIN"
BACKEND_AUTH_AUDIENCE="$AUTH_AUDIENCE"

source frontend/.env.auth.local

source .env.auth.docker.local

set +a

if [[ "$AUTH0_DOMAIN" != "$BACKEND_AUTH_DOMAIN" ]]; then
    echo "Frontend and backend Auth0 domains do not match."
    exit 1
fi

if [[ "$AUTH0_AUDIENCE" != "$BACKEND_AUTH_AUDIENCE" ]]; then
    echo "Frontend and backend Auth0 audiences do not match."
    exit 1
fi

exec docker compose \
    --project-name agentic-bi-auth \
    -f compose.yaml \
    -f compose.auth.yaml \
    "$@"
