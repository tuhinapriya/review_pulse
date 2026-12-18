#!/usr/bin/env bash
# stop.sh — Stop the ReviewPulse dev stack
# Usage: ./stop.sh [--volumes]
#
# Stops all running ReviewPulse processes (backend, worker, frontend)
# and optionally tears down Docker containers + volumes.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

RED='\033[0;31m'; GREEN='\033[0;32m'; CYAN='\033[0;36m'; NC='\033[0m'
info()    { echo -e "${CYAN}[ReviewPulse]${NC} $*"; }
success() { echo -e "${GREEN}[ReviewPulse]${NC} $*"; }

REMOVE_VOLUMES=false
for arg in "$@"; do
  case $arg in
    --volumes|-v)
      REMOVE_VOLUMES=true
      ;;
    -h|--help)
      echo "Usage: $0 [--volumes]"
      echo "  --volumes   Also remove Docker volumes (deletes all database data)"
      exit 0
      ;;
  esac
done

# ── Stop processes started by start.sh using PID files ───────────────────────
PID_DIR="$SCRIPT_DIR/.pids"

stop_from_pid_file() {
  local service_name="$1"
  local pid_file="$2"
  local pid
  local attempts=0

  if [ ! -f "$pid_file" ]; then
    info "  No PID file for $service_name ($pid_file)"
    return
  fi

  pid="$(cat "$pid_file" 2>/dev/null || true)"
  if [[ ! "$pid" =~ ^[0-9]+$ ]]; then
    info "  Ignoring invalid PID file for $service_name"
    rm -f "$pid_file"
    return
  fi

  if ! kill -0 "$pid" 2>/dev/null; then
    info "  $service_name is not running (stale PID file)"
    rm -f "$pid_file"
    return
  fi

  kill "$pid" 2>/dev/null || true
  while kill -0 "$pid" 2>/dev/null && [ "$attempts" -lt 20 ]; do
    sleep 0.25
    attempts=$((attempts + 1))
  done

  if kill -0 "$pid" 2>/dev/null; then
    info "  $service_name did not stop gracefully; forcing shutdown"
    kill -9 "$pid" 2>/dev/null || true
  fi

  rm -f "$pid_file"
  info "  Stopped $service_name"
}

info "Stopping local ReviewPulse app processes..."
stop_from_pid_file "backend" "$PID_DIR/backend.pid"
stop_from_pid_file "worker" "$PID_DIR/worker.pid"
stop_from_pid_file "beat" "$PID_DIR/beat.pid"
stop_from_pid_file "frontend" "$PID_DIR/frontend.pid"

# ── Stop Docker Compose ───────────────────────────────────────────────────────
if $REMOVE_VOLUMES; then
  info "Stopping Docker services and removing volumes (all DB data will be deleted)..."
  docker compose down --volumes
  success "Docker containers and volumes removed."
else
  info "Stopping Docker services (data preserved)..."
  docker compose down
  success "Docker containers stopped. Data volumes preserved."
  echo -e "${CYAN}[ReviewPulse]${NC} Tip: run '${RED}./stop.sh --volumes${NC}' to also wipe the database."
fi

success "ReviewPulse stopped."
