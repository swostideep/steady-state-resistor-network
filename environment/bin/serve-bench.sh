#!/bin/bash
# Start/stop the local bench service.
set -uo pipefail

PID_FILE=/app/var/bench.pid
LOG_FILE=/app/var/bench.out

running() {
    [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}

case "${1:-}" in
    start)
        if running; then
            echo "already running (pid $(cat "$PID_FILE"))"
            exit 0
        fi
        mkdir -p /app/var
        node /app/services/bench/server.js >>"$LOG_FILE" 2>&1 &
        echo $! >"$PID_FILE"
        for _ in $(seq 1 50); do
            if node -e '
                const http = require("http");
                http.get("http://127.0.0.1:8787/healthz", (r) => process.exit(r.statusCode === 200 ? 0 : 1))
                    .on("error", () => process.exit(1));
            ' 2>/dev/null; then
                echo "listening on 127.0.0.1:8787"
                exit 0
            fi
            sleep 0.2
        done
        echo "service did not come up; see $LOG_FILE" >&2
        exit 1
        ;;
    stop)
        if running; then
            kill "$(cat "$PID_FILE")"
            rm -f "$PID_FILE"
            echo "stopped"
        else
            echo "not running"
        fi
        ;;
    status)
        if running; then
            echo "running (pid $(cat "$PID_FILE"))"
        else
            echo "not running"
            exit 1
        fi
        ;;
    *)
        echo "usage: /app/bin/serve-bench.sh {start|stop|status}" >&2
        exit 2
        ;;
esac
