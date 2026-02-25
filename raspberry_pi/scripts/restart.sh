#!/bin/bash
# Restart script for Raspberry Pi chatbot frontend and backend

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Colors
GREEN='\033[0;32m'
NC='\033[0m' # No Color

echo -e "${GREEN}Restarting Raspberry Pi Chatbot Services${NC}"
echo "=========================================="
echo ""

# Stop services
"$SCRIPT_DIR/stop.sh"

echo ""
echo "Waiting 2 seconds..."
sleep 2
echo ""

# Start services
"$SCRIPT_DIR/start.sh"
