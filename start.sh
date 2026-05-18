#!/usr/bin/env bash
# start.sh — Start Smart Wallet (ngrok + Docker services)
#
# Usage:
#   ./start.sh            # normal start (builds images only if they don't exist yet)
#   ./start.sh --build    # force rebuild (use after pulling code changes)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/.env"

# ── Check dependencies ─────────────────────────────────────────────────────────
for cmd in docker ngrok curl jq; do
  if ! command -v "$cmd" &>/dev/null; then
    echo "❌  '$cmd' is required but not installed."
    case "$cmd" in
      ngrok) echo "    Install: https://ngrok.com/download" ;;
      jq)    echo "    Install: sudo apt install jq   or   brew install jq" ;;
    esac
    exit 1
  fi
done

# ── Check .env exists ──────────────────────────────────────────────────────────
if [[ ! -f "$ENV_FILE" ]]; then
  echo "❌  .env not found."
  echo "    Copy the example and fill in your credentials:"
  echo "      cp .env.example .env"
  exit 1
fi

# ── Stop any running ngrok ─────────────────────────────────────────────────────
pkill -f "ngrok http" 2>/dev/null && echo "⏹  Stopped previous ngrok instance." || true
sleep 1

# ── Start ngrok tunnel on port 5000 (backend) ─────────────────────────────────
echo "🚇  Starting ngrok tunnel on port 5000..."
ngrok http 5000 --log=stdout > /tmp/ngrok-smart.log 2>&1 &
NGROK_PID=$!

# ── Wait for ngrok and grab the HTTPS public URL ──────────────────────────────
echo "⏳  Waiting for ngrok URL..."
NGROK_URL=""
for i in $(seq 1 30); do
  sleep 1
  NGROK_URL=$(curl -s http://localhost:4040/api/tunnels 2>/dev/null \
    | jq -r '[.tunnels[] | select(.proto=="https")] | first | .public_url // empty' 2>/dev/null \
    || true)
  [[ -n "$NGROK_URL" ]] && break
done

if [[ -z "$NGROK_URL" ]]; then
  echo "❌  Could not get ngrok URL after 30 seconds."
  echo "    Make sure ngrok is authenticated:"
  echo "      ngrok config add-authtoken <your-token>"
  echo "    Get your free token at: https://dashboard.ngrok.com/get-started/your-authtoken"
  kill "$NGROK_PID" 2>/dev/null || true
  exit 1
fi

echo "✅  ngrok URL: $NGROK_URL"

# ── Update PUBLIC_BASE_URL in .env ────────────────────────────────────────────
sed -i "s|^PUBLIC_BASE_URL=.*|PUBLIC_BASE_URL=$NGROK_URL|" "$ENV_FILE"
echo "📝  .env updated: PUBLIC_BASE_URL=$NGROK_URL"

# ── Start Docker services ─────────────────────────────────────────────────────
cd "$SCRIPT_DIR"

if [[ "$*" == *"--build"* ]]; then
  echo "🔨  Building and starting Docker services..."
  docker compose up -d --build
else
  echo "🐳  Starting Docker services..."
  docker compose up -d
fi

# Recreate backend so it picks up the new PUBLIC_BASE_URL from .env
# NOTE: `docker compose restart` does NOT reload .env — `up -d` is required.
echo "🔄  Recreating backend to apply new PUBLIC_BASE_URL..."
docker compose up -d backend

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
echo "=================================================="
echo "  Smart Wallet is running!"
echo "=================================================="
echo "  Frontend  →  http://localhost"
echo "  Backend   →  http://localhost:5000"
echo "  ngrok UI  →  http://localhost:4040"
echo "  Webhook   →  $NGROK_URL/api/webhook/notification"
echo "=================================================="
echo ""
echo "  Press Ctrl+C to stop ngrok."
echo "  Docker services keep running after Ctrl+C."
echo "  To stop everything:  docker compose down"
echo ""

# Keep ngrok alive in the foreground
wait "$NGROK_PID"
