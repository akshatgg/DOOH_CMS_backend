#!/bin/bash
# Alembic helper for markai-signage-api.
#
# Usage:
#   ./migration.sh upgrade                 # alembic upgrade head
#   ./migration.sh downgrade [-1|<rev>]    # alembic downgrade (default -1)
#   ./migration.sh revision "message"      # autogenerate a new revision
#   ./migration.sh current                 # show current revision
#   ./migration.sh history                 # show revision history

set -e

# Prefer poetry if available; otherwise fall back to a bare alembic on PATH.
if command -v poetry &> /dev/null; then
    ALEMBIC="poetry run alembic"
else
    ALEMBIC="alembic"
fi

CMD="${1:-upgrade}"

case "$CMD" in
    upgrade)
        $ALEMBIC upgrade "${2:-head}"
        ;;
    downgrade)
        $ALEMBIC downgrade "${2:--1}"
        ;;
    revision)
        if [ -z "$2" ]; then
            echo "Usage: ./migration.sh revision \"message\""
            exit 1
        fi
        $ALEMBIC revision --autogenerate -m "$2"
        ;;
    current)
        $ALEMBIC current
        ;;
    history)
        $ALEMBIC history --verbose
        ;;
    *)
        echo "Unknown command: $CMD"
        echo "Use: upgrade | downgrade | revision | current | history"
        exit 1
        ;;
esac
