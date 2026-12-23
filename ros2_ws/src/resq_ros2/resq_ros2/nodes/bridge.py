"""Optional ROS 2 bridge entry point."""


def main() -> None:
    try:
        import rclpy
    except ImportError as exc:
        raise SystemExit("ROS 2 rclpy is not available in this environment.") from exc

    rclpy.init()
    node = rclpy.create_node("resq_drone_bridge")
    node.get_logger().info("ResQ drone bridge placeholder started.")
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
