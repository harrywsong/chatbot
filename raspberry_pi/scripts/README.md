# Raspberry Pi Chatbot Management Scripts

Easy-to-use scripts for managing the chatbot frontend and backend services.

## Available Scripts

### `start.sh`
Start both frontend and backend services.
- Checks if services are already running
- Starts backend (port 9001) and frontend (port 3001)
- Opens a new terminal window with live backend logs
- Shows service URLs

```bash
~/chatbot_pi/scripts/start.sh
```

### `stop.sh`
Stop both frontend and backend services.
- Gracefully stops all running services
- Forces kill if graceful shutdown fails

```bash
~/chatbot_pi/scripts/stop.sh
```

### `restart.sh`
Restart both services (stop + start).

```bash
~/chatbot_pi/scripts/restart.sh
```

### `status.sh`
Check the status of all services.
- Shows if services are running (with PIDs)
- Displays service URLs
- Checks service health

```bash
~/chatbot_pi/scripts/status.sh
```

### `logs.sh`
View live logs from services.

```bash
# View backend logs only
~/chatbot_pi/scripts/logs.sh backend

# View frontend logs only
~/chatbot_pi/scripts/logs.sh frontend

# View both logs (default)
~/chatbot_pi/scripts/logs.sh both
```

## Quick Start

```bash
# Start everything
~/chatbot_pi/scripts/start.sh

# Check status
~/chatbot_pi/scripts/status.sh

# View logs
~/chatbot_pi/scripts/logs.sh

# Restart after code changes
~/chatbot_pi/scripts/restart.sh

# Stop everything
~/chatbot_pi/scripts/stop.sh
```

## Service URLs

- Backend API: http://localhost:9001
- Frontend: http://localhost:3001
- Backend Health: http://localhost:9001/health

## Log Files

- Backend: `~/chatbot_pi/logs/backend.log`
- Frontend: `~/chatbot_frontend/frontend.log`
