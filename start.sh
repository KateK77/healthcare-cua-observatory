#!/bin/sh
set -eu
python storage.py
exec gunicorn 'app:create_app()' --bind "0.0.0.0:${PORT:-10000}" --workers 1 --threads 4 --timeout 60 --access-logfile -
