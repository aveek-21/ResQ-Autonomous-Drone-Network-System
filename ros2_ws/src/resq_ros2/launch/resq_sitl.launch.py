from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            Node(
                package="resq_ros2",
                executable="resq_bridge",
                name="resq_drone_bridge",
                output="screen",
            ),
            Node(
                package="resq_ros2",
                executable="drone_discovery",
                name="drone_discovery",
                output="screen",
            ),
            Node(
                package="resq_ros2",
                executable="telemetry",
                name="resq_telemetry",
                output="screen",
            ),
            Node(
                package="resq_ros2",
                executable="mission_command",
                name="mission_command",
                output="screen",
            ),
            Node(
                package="resq_ros2",
                executable="simulation_health",
                name="simulation_health",
                output="screen",
            ),
        ]
    )
