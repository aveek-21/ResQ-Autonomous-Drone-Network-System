#!/usr/bin/env bash
set -euo pipefail

echo "Stop accepting commands and request safe vehicle shutdown before process shutdown."
pkill -TERM -f "resq_ros2" 2>/dev/null || true
