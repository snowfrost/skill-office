#!/bin/bash
set -eu
exec python3 "$(dirname "$0")/swarm.py" send "${1:-.}" "${2:-}"
