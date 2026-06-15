#!/bin/bash
# Stop the Mark AI Signage API dev environment: uvicorn + postgres container.

YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m'

echo -e "${YELLOW}Stopping Mark AI Signage API dev environment...${NC}"
echo ""

# Kill uvicorn on port 8000.
if command -v lsof &> /dev/null; then
    PID=$(lsof -ti:8000 2>/dev/null)
    if [ -n "$PID" ]; then
        echo -e "${YELLOW}Killing uvicorn on port 8000 (pid $PID)...${NC}"
        echo "$PID" | xargs -r kill -9 2>/dev/null || true
    fi
fi

# Stop the postgres container.
docker compose -f docker-compose.dev.yml down

echo ""
echo -e "${GREEN}\xE2\x9C\x93 Dev environment stopped${NC}"
