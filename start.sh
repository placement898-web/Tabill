#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

can_connect_mysql() {
  python3 - <<'PY' >/dev/null 2>&1
import os
import pymysql

sock = os.environ.get("MYSQL_UNIX_SOCKET", "")
user = os.environ.get("MYSQL_USER", "root")
password = os.environ.get("MYSQL_PASSWORD", "")

if sock:
    conn = pymysql.connect(unix_socket=sock, user=user, password=password, connect_timeout=3)
else:
    conn = pymysql.connect(
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=user,
        password=password,
        connect_timeout=3,
    )
conn.close()
PY
}

if ! can_connect_mysql; then
  # If the user supplied custom MySQL credentials that failed, report clearly instead of hiding it.
  if [ -n "${MYSQL_PASSWORD:-}" ] || [ "${MYSQL_USER:-root}" != "root" ] || [ -n "${MYSQL_UNIX_SOCKET:-}" ]; then
    echo "ERROR: Could not connect to MySQL with the provided MYSQL_USER/MYSQL_PASSWORD settings." >&2
    exit 1
  fi

  DATA_DIR="${MYSQL_LOCAL_DATA_DIR:-/tmp/sitttr_ta_mysql}"
  SOCKET_PATH="${DATA_DIR}/mysql.sock"
  LOCAL_PORT="${MYSQL_LOCAL_PORT:-3307}"

  if [ ! -f "${DATA_DIR}/.initialized" ]; then
    echo "Initializing local MySQL data directory at ${DATA_DIR}..."
    rm -rf "$DATA_DIR"
    mkdir -p "$DATA_DIR"
    mysqld --no-defaults --initialize-insecure --datadir="$DATA_DIR" --log-error="${DATA_DIR}/error.log"
    touch "${DATA_DIR}/.initialized"
  fi

  if ! mysqladmin ping --socket="$SOCKET_PATH" --silent 2>/dev/null; then
    LOCAL_PORT="$(python3 -c "import socket
for p in [int('${LOCAL_PORT}'), 3308, 3309, 3310, 0]:
    s = socket.socket()
    try:
        s.bind(('127.0.0.1', p))
        print(s.getsockname()[1])
        s.close()
        break
    except OSError:
        s.close()
")"
    echo "Starting local MySQL server on port ${LOCAL_PORT} (socket: ${SOCKET_PATH})..."
    mysqld --no-defaults --mysqlx=OFF --datadir="$DATA_DIR" --port="$LOCAL_PORT" --socket="$SOCKET_PATH" --pid-file="${DATA_DIR}/mysql.pid" --log-error="${DATA_DIR}/error.log" --daemonize
    for _ in $(seq 1 25); do
      if mysqladmin ping --socket="$SOCKET_PATH" --silent 2>/dev/null; then
        break
      fi
      sleep 1
    done
  fi

  export MYSQL_UNIX_SOCKET="$SOCKET_PATH"
  export MYSQL_PORT="$LOCAL_PORT"
fi

echo "Starting SITTTR TA/DA Bill Management System on http://127.0.0.1:${PORT:-5000} ..."
exec python3 "${PROJECT_DIR}/backend/app.py"
