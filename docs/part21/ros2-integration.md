# ROS 2 Integration

The `resq_ros2` package is an isolated Python ROS 2 package. Ordinary ResQ
imports do not require `rclpy`.

Nodes:

- `resq_drone_bridge`
- `drone_discovery`
- `resq_telemetry`
- `resq_mission_command`
- `resq_simulation_health`

The package does not assume an exact PX4 message release. `px4_msgs` and topic
names must match the selected compatible PX4 SITL version.
