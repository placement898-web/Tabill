#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

PORT="${PORT:-5000}"
LOCAL_URL="http://127.0.0.1:${PORT}"
BIN_DIR="${HOME}/.local/bin"
CLOUDFLARED_BIN=""

find_cloudflared() {
  if command -v cloudflared >/dev/null 2>&1; then
    CLOUDFLARED_BIN="$(command -v cloudflared)"
    return 0
  fi
  if [ -x "${BIN_DIR}/cloudflared" ]; then
    CLOUDFLARED_BIN="${BIN_DIR}/cloudflared"
    return 0
  fi
  return 1
}

install_cloudflared() {
  local arch pkg_arch url
  arch="$(uname -m)"
  case "$arch" in
    x86_64|amd64) pkg_arch="amd64" ;;
    aarch64|arm64) pkg_arch="arm64" ;;
    *)
      echo "ERROR: Unsupported architecture '$arch'. Please install cloudflared manually." >&2
      exit 1
      ;;
  esac
  url="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${pkg_arch}"
  mkdir -p "$BIN_DIR"
  echo "cloudflared not found. Downloading official binary for linux-${pkg_arch}..."
  curl -fsSL "$url" -o "${BIN_DIR}/cloudflared"
  chmod +x "${BIN_DIR}/cloudflared"
  CLOUDFLARED_BIN="${BIN_DIR}/cloudflared"
  echo "Installed cloudflared to ${CLOUDFLARED_BIN}"
}

if ! find_cloudflared; then
  install_cloudflared
fi

APP_PID=""
cleanup() {
  if [ -n "$APP_PID" ] && kill -0 "$APP_PID" 2>/dev/null; then
    echo "Stopping local web server (PID ${APP_PID})..."
    kill "$APP_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

# Start the TA Bill app automatically if it is not already listening on PORT
if ! curl -s -o /dev/null "${LOCAL_URL}/dashboard"; then
  echo "App is not running on ${LOCAL_URL}; starting ./start.sh in background..."
  PORT="$PORT" "${PROJECT_DIR}/start.sh" > "${PROJECT_DIR}/.app_tunnel.log" 2>&1 &
  APP_PID=$!
  for _ in $(seq 1 35); do
    if curl -s -o /dev/null "${LOCAL_URL}/dashboard"; then
      break
    fi
    sleep 1
  done
  if ! curl -s -o /dev/null "${LOCAL_URL}/dashboard"; then
    echo "ERROR: App failed to start on ${LOCAL_URL}. Check ${PROJECT_DIR}/.app_tunnel.log" >&2
    exit 1
  fi
  echo "Web server ready at ${LOCAL_URL}"
fi

echo "=================================================================="
echo " Starting Cloudflare Tunnel -> ${LOCAL_URL}"
echo " Look below for the public https://*.trycloudflare.com URL"
echo " Press Ctrl+C to stop the tunnel."
echo "=================================================================="

if [ -n "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]; then
  exec "$CLOUDFLARED_BIN" tunnel --no-autoupdate run --token "$CLOUDFLARE_TUNNEL_TOKEN"
else
  exec "$CLOUDFLARED_BIN" tunnel --no-autoupdate --url "$LOCAL_URL"
fi
