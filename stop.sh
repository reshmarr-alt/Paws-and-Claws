#!/usr/bin/env bash
# Stop the Paws & Claws Flask app if it is running.
cd "$(dirname "$0")"

if pgrep -f "python.*app.py" > /dev/null 2>&1; then
  pkill -f "python.*app.py"
  echo "Paws & Claws stopped."
else
  echo "Paws & Claws is not running."
fi
