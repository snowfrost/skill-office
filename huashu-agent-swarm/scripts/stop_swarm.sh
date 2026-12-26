#!/bin/bash
set -eu
exec python3 "$(dirname "$0")/swarm.py" stop "${1:-.}"
