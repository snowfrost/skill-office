#!/bin/bash
set -eu
exec python3 "$(dirname "$0")/swarm.py" start "${2:-.}" "${1:-1}"
