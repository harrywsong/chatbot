#!/bin/bash
# Start script for Raspberry Pi chatbot frontend and backend

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PI_DIR="$(dirname "$SCRIPT_DIR")"
FRONTEND_DIR="$HOME/chatbot_frontend"
LOG_DIR="$PI_DIR/logs"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}Starting Raspberry Pi Chatbot Services${NC}"
echo "========================================"

# Create logs directory if it doesn't exist
mkdir -p "$LOG_DIR"

# Check if backend is already running
if pgrep -f "python main.py" > /dev/null; then
    echo -e "${YELLOW}Backend is already running${NC}"
else
    echo -e "${GREEN}Starting backend...${NC}"
    cd "$PI_DIR"
    nohup venv/bin/python main.py > "$LOG_DIR/backend.log" 2>&1 < /dev/null &
    BACKEND_PID=$!
    sleep 2
    
    if ps -p $BACKEND_PID > /dev/null; then
        echo -e "${GREEN}✓ Backend started (PID: $BACKEND_PID)${NC}"
    else
        echo -e "${RED}✗ Backend failed to start${NC}"
        exit 1
    fi
fi

# Check if frontend is already running
if pgrep -f "serve.*3001" > /dev/null; then
    echo -e "${YELLOW}Frontend is already running${NC}"
else
    echo -e "${GREEN}Starting frontend...${NC}"
    cd "$FRONTEND_DIR"
    nohup serve -s dist -l 3001 > "$FRONTEND_DIR/frontend.log" 2>&1 < /dev/null &
    FRONTEND_PID=$!
    sleep 2
    
    if ps -p $FRONTEND_PID > /dev/null; then
        echo -e "${GREEN}✓ Frontend started (PID: $FRONTEND_PID)${NC}"
    else
        echo -e "${RED}✗ Frontend failed to start${NC}"
        exit 1
    fi
fi

echo ""
echo -e "${GREEN}Services Status:${NC}"
echo "Backend:  http://localhost:9001"
echo "Frontend: http://localhost:3001"
echo ""
echo -e "${YELLOW}Opening backend logs in new terminal...${NC}"
echo "Press Ctrl+C in the log terminal to stop viewing (services will keep running)"
echo ""

# Open a new terminal with live logs
if command -v gnome-terminal &> /dev/null; then
    gnome-terminal -- bash -c "tail -f $LOG_DIR/backend.log; exec bash"
elif command -v xterm &> /dev/null; then
    xterm -e "tail -f $LOG_DIR/backend.log" &
else
    echo -e "${YELLOW}No terminal emulator found. View logs manually with:${NC}"
    echo "  tail -f $LOG_DIR/backend.log"
fi

echo -e "${GREEN}All services started successfully!${NC}"
