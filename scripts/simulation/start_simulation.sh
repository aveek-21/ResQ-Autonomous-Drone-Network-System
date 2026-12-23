#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
"$SCRIPT_DIR/verify_environment.sh"
"$SCRIPT_DIR/build_ros2.sh"

echo "This environment script is a launch boundary only."
echo "Start the compatible PX4 SITL, XRCE-DDS Agent, and Gazebo commands"
echo "for the selected PX4 release before launching ResQ nodes."
