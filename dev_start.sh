#!/bin/bash
# Mark AI Signage API — local dev orchestration.
#   1. start postgres via docker compose
#   2. wait for it to be ready
#   3. apply alembic migrations
#   4. run uvicorn with --reload on :8000

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}   Mark AI Signage API — Dev Environment${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Resolve poetry (optional — fall back to bare commands).
if command -v poetry &> /dev/null; then
    POETRY_CMD="poetry"
elif [ -f "$HOME/.local/bin/poetry" ]; then
    POETRY_CMD="$HOME/.local/bin/poetry"
else
    POETRY_CMD=""
fi

# Bootstrap .env from the example on first run.
if [ ! -f .env ]; then
    echo -e "${YELLOW}No .env found — copying .env.example -> .env${NC}"
    cp .env.example .env
fi

# Step 1: install deps (best effort).
if [ -n "$POETRY_CMD" ]; then
    echo -e "${YELLOW}[1/4] Installing dependencies (poetry install)...${NC}"
    $POETRY_CMD install || { echo -e "${RED}poetry install failed${NC}"; exit 1; }
    RUN="$POETRY_CMD run"
else
    echo -e "${YELLOW}[1/4] Poetry not found — assuming dependencies are already installed.${NC}"
    RUN=""
fi
echo ""

# Step 2: start postgres.
echo -e "${YELLOW}[2/4] Starting PostgreSQL container...${NC}"
docker compose -f docker-compose.dev.yml up -d postgres

echo -e "${YELLOW}Waiting for PostgreSQL to be ready...${NC}"
for i in $(seq 1 30); do
    if docker compose -f docker-compose.dev.yml exec -T postgres pg_isready -U markai -d markai_signage &> /dev/null; then
        echo -e "${GREEN}\xE2\x9C\x93 PostgreSQL is ready${NC}"
        break
    fi
    if [ "$i" -eq 30 ]; then
        echo -e "${RED}PostgreSQL did not become ready in time.${NC}"
        exit 1
    fi
    sleep 2
done
echo ""

# Load .env so DATABASE_URL etc. are visible to alembic + uvicorn.
set -a
# shellcheck disable=SC1091
source .env
set +a

# Step 3: apply migrations.
echo -e "${YELLOW}[3/4] Applying database migrations (alembic upgrade head)...${NC}"
$RUN alembic upgrade head
if [ $? -ne 0 ]; then
    echo -e "${RED}\xE2\x9C\x97 Migration failed.${NC}"
    exit 1
fi
echo -e "${GREEN}\xE2\x9C\x93 Migrations applied${NC}"
echo ""

# Free port 8000 if occupied.
if command -v lsof &> /dev/null; then
    PID=$(lsof -ti:8000 2>/dev/null)
    if [ -n "$PID" ]; then
        echo -e "${YELLOW}Port 8000 in use — killing $PID${NC}"
        kill -9 "$PID" 2>/dev/null || true
        sleep 1
    fi
fi

# Step 4: run the server.
echo -e "${YELLOW}[4/4] Starting uvicorn on http://localhost:8000 ...${NC}"
echo ""
echo -e "${GREEN}  API:    http://localhost:8000${NC}"
echo -e "${GREEN}  Docs:   http://localhost:8000/docs${NC}"
echo -e "${GREEN}  DB:     postgresql://markai:markai@localhost:5433/markai_signage${NC}"
echo ""
echo -e "${YELLOW}Press Ctrl+C to stop the server (run ./dev_stop.sh to stop Postgres).${NC}"
echo ""

$RUN uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
