#!/bin/bash
# Stop script for Raspberry Pi chatbot frontend and backend

set -e

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${RED}Stopping Raspberry Pi Chatbot Services${NC}"
echo "========================================"

# Stop backend
if pgrep -f "python main.py" > /dev/null; then
    echo -e "${YELLOW}Stopping backend...${NC}"
    pkill -f "python main.py"
    sleep 1
    
    if pgrep -f "python main.py" > /dev/null; then
        echo -e "${RED}✗ Backend still running, forcing kill...${NC}"
        pkill -9 -f "python main.py"
    else
        echo -e "${GREEN}✓ Backend stopped${NC}"
    fi
else
    echo -e "${YELLOW}Backend is not running${NC}"
fi

# Stop frontend
if pgrep -f "serve.*3001" > /dev/null; then
    echo -e "${YELLOW}Stopping frontend...${NC}"
    pkill -f "serve.*3001"
    sleep 1
    
    if pgrep -f "serve.*3001" > /dev/null; then
        echo -e "${RED}✗ Frontend still running, forcing kill...${NC}"
        pkill -9 -f "serve.*3001"
    else
        echo -e "${GREEN}✓ Frontend stopped${NC}"
    fi
else
    echo -e "${YELLOW}Frontend is not running${NC}"
fi

echo ""
echo -e "${GREEN}All services stopped${NC}"
