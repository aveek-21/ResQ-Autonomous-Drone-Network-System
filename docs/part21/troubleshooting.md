# Troubleshooting

- **ROS 2 unavailable:** ordinary ResQ tests remain valid; verify `/opt/ros/jazzy`.
- **No PX4 telemetry:** verify the DDS Agent and the namespace/instance mapping.
- **NED versus ENU confusion:** use `ned_to_enu` and `enu_to_ned` explicitly.
- **Gazebo unavailable:** use `simulation_status.sh` and do not treat internal
  ResQ simulation state as Gazebo state.
- **Wrong vehicle:** verify PX4 instance, namespace, Gazebo model name, and
  vehicle identifier separately.
