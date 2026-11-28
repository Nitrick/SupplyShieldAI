#!/bin/sh
set -eu

python /app/prepare_storage.py
PORT_VALUE=$(printenv PORT 2>/dev/null || printf '8000')
exec uvicorn deployment_entrypoint:app --host 0.0.0.0 --port "$PORT_VALUE"
