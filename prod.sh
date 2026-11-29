#!/usr/bin/env bash
# Production-style local run: built files, several server processes, the job worker, Postgres. One address.
#
#   ./prod.sh build      build the app and the public site
#   ./prod.sh start      start Postgres (if needed), the server and the worker; waits for the health check
#   ./prod.sh stop | restart | reload | status | logs [server|worker|db]   (reload keeps the tunnel and its link)
#   ./prod.sh check      smoke-test every kind of route
#   ./prod.sh share      open a public https link through a Cloudflare quick tunnel (unshare stops it)
#
# PORT (default 5180) and WORKERS (default 4) can be set in the environment.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
BE="$ROOT/backend"; SITE="$ROOT/site"; RUN="$ROOT/run"; LOGS="$RUN/logs"
DASH="${RB_DATA_DIR:-$ROOT/dashboard}"
PORT="${PORT:-5180}"; WORKERS="${WORKERS:-4}"
URL="http://localhost:$PORT"
mkdir -p "$LOGS"

say() { printf '%s\n' "$*"; }
pidof_() { [[ -f "$RUN/$1.pid" ]] && kill -0 "$(cat "$RUN/$1.pid")" 2>/dev/null && cat "$RUN/$1.pid"; }

launch() { # name, command: runs in its own process group so stop can end it and its children
  local name=$1; shift
  if pidof_ "$name" >/dev/null; then say "$name already running (pid $(pidof_ "$name"))"; return; fi
  # The process writes its own pid (it leads a new session, so stop can end its whole process group).
  (cd "$BE" && setsid nohup bash -c "echo \$\$ >'$RUN/$name.pid'; $*" </dev/null >>"$LOGS/$name.log" 2>&1 &) >/dev/null 2>&1
  for _ in $(seq 20); do [[ -s "$RUN/$name.pid" ]] && break; sleep 0.1; done
  say "started $name (pid $(cat "$RUN/$name.pid")), log: run/logs/$name.log"
}

db_up() { (cd "$BE" && uv run python -c "import psycopg; from app.config import settings; psycopg.connect(settings.database_url, connect_timeout=2).close()") >/dev/null 2>&1; }

build() {
  (cd "$BE" && uv sync --frozen -q)  # makes sure .venv is complete before the server runs from it
  say "building the app…"
  (cd "$DASH" && SKIP_DATA_COPY=1 npx vite build --outDir build --emptyOutDir --logLevel warn)
  say "building the public site…"
  (cd "$SITE" && npx astro build --silent 2>/dev/null || (cd "$SITE" && npx astro build))
  say "built: $DASH/build and $SITE/dist"
}

start() {
  [[ -f "$DASH/build/index.html" && -f "$SITE/dist/index.html" ]] || build
  if db_up; then say "Postgres already running"; else
    launch db "uv run python devdb.py"
    for _ in $(seq 30); do db_up && break; sleep 1; done
    db_up || { say "Postgres did not start; see run/logs/db.log"; exit 1; }
  fi
  if ss -ltn "sport = :$PORT" | grep -q LISTEN && ! pidof_ server >/dev/null; then
    say "Port $PORT is busy (a dev server?). Stop it first, or run with PORT=…"; exit 1
  fi
  launch server "exec .venv/bin/uvicorn app.gateway:app --host 127.0.0.1 --port $PORT --workers $WORKERS --proxy-headers --forwarded-allow-ips 127.0.0.1 --timeout-graceful-shutdown 10 --no-server-header"
  launch worker "exec .venv/bin/python -m app.worker"
  for _ in $(seq 40); do curl -fsS "$URL/api/health" >/dev/null 2>&1 && { say "ready: $URL"; return; }; sleep 0.5; done
  say "server did not answer the health check; see run/logs/server.log"; exit 1
}

stop_one() {
  local pid; pid=$(pidof_ "$1") || { rm -f "$RUN/$1.pid"; return; }
  kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
  for _ in $(seq 20); do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
  kill -KILL -- "-$pid" 2>/dev/null || true
  rm -f "$RUN/$1.pid"; say "stopped $1"
}
stop() { stop_one tunnel; stop_one worker; stop_one server; [[ "${1:-}" == all ]] && stop_one db || true; }

status() {
  for n in server worker; do
    if p=$(pidof_ $n); then say "$n: running (pid $p)"; else say "$n: stopped"; fi
  done
  if p=$(pidof_ tunnel); then say "tunnel: running (pid $p) $(cat "$RUN/public-url" 2>/dev/null)"; else say "tunnel: off"; fi
  if p=$(pidof_ db); then say "db: running (pid $p)"; elif db_up; then say "db: running (started outside this script)"; else say "db: stopped"; fi
  curl -fsS "$URL/api/health" >/dev/null 2>&1 && say "health: ok at $URL" || say "health: not answering at $URL"
}

check() {
  local fail=0
  t() { local code; code=$(curl -s -o /dev/null -w '%{http_code}' "$URL$1"); if [[ "$code" == "$2" ]]; then say "ok   $1 → $code"; else say "FAIL $1 → $code (wanted $2)"; fail=1; fi; }
  t / 200; t /features/ 200; t /features/meta-ad-library-tracker/ 200; t /robots.txt 200; t /sitemap-index.xml 200
  t /nope-public-404 200   # app route: React shows its own not-found
  t /app 200; t /login 200; t /logos/grt.jpg 200; t /insights.js 401   # client data needs a sign-in; logos stay public
  t /api/health 200; t /api/me 401; t /api/session 200
  local js; js=$(grep -o '/assets/[^"]*\.js' "$DASH/build/index.html" | head -1)
  curl -s -D - -o /dev/null "$URL$js" | grep -qi 'immutable' && say "ok   app assets cached for a year" || { say "FAIL asset caching"; fail=1; }
  curl -s -D - -o /dev/null -H 'Range: bytes=0-99' "$URL/logos/grt.jpg" | grep -q ' 206' && say "ok   byte ranges (video seeking) (206)" || { say "FAIL byte ranges"; fail=1; }
  curl -s -D - -o /dev/null -H 'Accept-Encoding: gzip' "$URL/" | grep -qi 'content-encoding: gzip' && say "ok   gzip on pages" || { say "FAIL gzip"; fail=1; }
  curl -sI "$URL/" | grep -qi 'content-security-policy' && say "ok   security headers" || { say "FAIL security headers"; fail=1; }
  return $fail
}

share() {
  curl -fsS "$URL/api/health" >/dev/null 2>&1 || start
  command -v cloudflared >/dev/null || { say "cloudflared isn't installed"; exit 1; }
  if ! pidof_ tunnel >/dev/null; then
    : >"$LOGS/tunnel.log"
    launch tunnel "exec cloudflared tunnel --no-autoupdate --url http://localhost:$PORT"
  fi
  for _ in $(seq 60); do
    link=$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOGS/tunnel.log" | tail -1 || true)
    [[ -n "$link" ]] && { echo "$link" >"$RUN/public-url"; say "public link: $link"; say "(works while this laptop is on and the tunnel runs; the link changes if the tunnel restarts)"; return; }
    sleep 1
  done
  say "no link yet; see run/logs/tunnel.log"; exit 1
}

case "${1:-}" in
  share) share ;;
  unshare) stop_one tunnel; rm -f "$RUN/public-url" ;;
  build) build ;;
  start) start ;;
  stop) stop "${2:-}" ;;
  reload) stop_one worker; stop_one server; start ;;  # new code, same tunnel and link
  restart) had_tunnel=$(pidof_ tunnel >/dev/null && echo 1 || true); stop; start; [[ -n "$had_tunnel" ]] && share || true ;;  # keep sharing if it was on
  status) status ;;
  logs) tail -n 80 -f "$LOGS/${2:-server}.log" ;;
  check) check ;;
  *) sed -n '2,9p' "$0" ;;
esac
