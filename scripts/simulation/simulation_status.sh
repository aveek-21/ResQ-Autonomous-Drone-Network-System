#!/usr/bin/env bash
set -euo pipefail

echo "ROS 2 nodes:"
if command -v ros2 >/dev/null 2>&1; then
  ros2 node list 2>/dev/null || true
else
  echo "ros2 CLI unavailable"
fi

echo "Gazebo processes:"
pgrep -a gz 2>/dev/null || echo "No Gazebo process detected"
