#!/bin/bash
set -eu
exec python3 "$(dirname "$0")/swarm.py" status "${1:-.}"
