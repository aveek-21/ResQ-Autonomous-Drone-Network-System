#!/usr/bin/env bash
set -euo pipefail

if [[ -f /opt/ros/jazzy/setup.bash ]]; then
  source /opt/ros/jazzy/setup.bash
else
  echo "ROS 2 Jazzy is not installed." >&2
  exit 1
fi

cd "$(dirname "$0")/../../ros2_ws"
colcon build --symlink-install
