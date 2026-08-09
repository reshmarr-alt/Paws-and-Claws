#!/usr/bin/env bash
# Start the Paws & Claws Flask app in the background.
#
# Reads optional settings from a .env file next to this script:
#   HOST, PORT, DB_ENGINE, FLASK_SECRET_KEY, STAFF_USERNAME, STAFF_PASSWORD, ...
#
# Examples:
#   ./start.sh                                # uses .env (or defaults, Oracle engine)
#   DB_ENGINE=sqlite STAFF_PASSWORD=mypass ./start.sh   # local dev, no Oracle
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "Virtual environment not found. Create it first:"
  echo "  python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

# Load .env if present (without clobbering already-exported variables).
if [ -f ".env" ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

if pgrep -f "python.*app.py" > /dev/null 2>&1; then
  echo "Paws & Claws is already running."
  exit 0
fi

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-5000}"

nohup .venv/bin/python app.py > /tmp/paws_app.log 2>&1 &
echo "Paws & Claws started in the background (PID $!)."
echo "Open http://localhost:${PORT}  |  log: /tmp/paws_app.log  |  stop: ./stop.sh"
