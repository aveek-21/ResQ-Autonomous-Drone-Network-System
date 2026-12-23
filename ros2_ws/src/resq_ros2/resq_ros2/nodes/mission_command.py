"""ROS 2 authorized mission command node."""


def main() -> None:
    try:
        import rclpy
    except ImportError as exc:
        raise SystemExit("ROS 2 rclpy is not available.") from exc
    rclpy.init()
    node = rclpy.create_node("resq_mission_command")
    node.get_logger().info("Mission command node started.")
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
