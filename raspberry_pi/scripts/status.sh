#!/bin/bash
# Status script for Raspberry Pi chatbot services

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "Raspberry Pi Chatbot Services Status"
echo "====================================="
echo ""

# Check backend
if pgrep -f "python main.py" > /dev/null; then
    BACKEND_PID=$(pgrep -f "python main.py")
    echo -e "${GREEN}✓ Backend: RUNNING${NC} (PID: $BACKEND_PID)"
    echo "  URL: http://localhost:9001"
else
    echo -e "${RED}✗ Backend: STOPPED${NC}"
fi

echo ""

# Check frontend
if pgrep -f "serve.*3001" > /dev/null; then
    FRONTEND_PID=$(pgrep -f "serve.*3001")
    echo -e "${GREEN}✓ Frontend: RUNNING${NC} (PID: $FRONTEND_PID)"
    echo "  URL: http://localhost:3001"
else
    echo -e "${RED}✗ Frontend: STOPPED${NC}"
fi

echo ""

# Check if services are accessible
echo "Service Health:"
if curl -s http://localhost:9001/health > /dev/null 2>&1; then
    echo -e "  Backend API: ${GREEN}✓ Healthy${NC}"
else
    echo -e "  Backend API: ${RED}✗ Not responding${NC}"
fi

if curl -s http://localhost:3001 > /dev/null 2>&1; then
    echo -e "  Frontend: ${GREEN}✓ Accessible${NC}"
else
    echo -e "  Frontend: ${RED}✗ Not accessible${NC}"
fi
