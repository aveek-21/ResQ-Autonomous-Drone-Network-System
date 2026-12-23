"""ROS 2 normalized telemetry node."""


def main() -> None:
    try:
        import rclpy
    except ImportError as exc:
        raise SystemExit("ROS 2 rclpy is not available.") from exc
    rclpy.init()
    node = rclpy.create_node("resq_telemetry")
    node.get_logger().info("Telemetry node started.")
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
