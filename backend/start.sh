#!/bin/sh
# Starts the API. With WORKER_IN_API=true it also prepares the database, for hosts that allow few services.
set -e
if [ "$WORKER_IN_API" = "true" ]; then
    alembic upgrade head
fi
# An empty host listens on every address, IPv4 and IPv6.
exec uvicorn app.main:app --host "" --port "${PORT:-8000}"
