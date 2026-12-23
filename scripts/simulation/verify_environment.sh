#!/usr/bin/env bash
set -euo pipefail

missing=0
for command_name in bash colcon ros2 gz; do
  if ! command -v "$command_name" >/dev/null 2>&1; then
    echo "Missing: $command_name"
    missing=1
  fi
done

if [[ -f /opt/ros/jazzy/setup.bash ]]; then
  echo "ROS 2 Jazzy base detected."
else
  echo "Missing: /opt/ros/jazzy/setup.bash"
  missing=1
fi

exit "$missing"
