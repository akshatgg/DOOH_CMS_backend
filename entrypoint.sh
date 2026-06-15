#!/bin/sh
set -e

echo "=== Mark AI Signage API — container starting ==="
echo "Time: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "Python: $(python --version 2>&1)"

echo ""
echo "Running database migrations (alembic upgrade head)..."
alembic upgrade head

echo "Starting application..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
