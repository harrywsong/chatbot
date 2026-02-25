#!/bin/bash
# View logs for Raspberry Pi chatbot services

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PI_DIR="$(dirname "$SCRIPT_DIR")"
FRONTEND_DIR="$HOME/chatbot_frontend"
LOG_DIR="$PI_DIR/logs"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

show_usage() {
    echo "Usage: $0 [backend|frontend|both]"
    echo ""
    echo "Options:"
    echo "  backend   - Show backend logs"
    echo "  frontend  - Show frontend logs"
    echo "  both      - Show both logs (default)"
    exit 1
}

MODE="${1:-both}"

case "$MODE" in
    backend)
        echo -e "${GREEN}Showing backend logs (Ctrl+C to exit)${NC}"
        echo "========================================"
        tail -f "$LOG_DIR/backend.log"
        ;;
    frontend)
        echo -e "${GREEN}Showing frontend logs (Ctrl+C to exit)${NC}"
        echo "========================================"
        tail -f "$FRONTEND_DIR/frontend.log"
        ;;
    both)
        echo -e "${GREEN}Showing both logs (Ctrl+C to exit)${NC}"
        echo "========================================"
        tail -f "$LOG_DIR/backend.log" "$FRONTEND_DIR/frontend.log"
        ;;
    *)
        show_usage
        ;;
esac
