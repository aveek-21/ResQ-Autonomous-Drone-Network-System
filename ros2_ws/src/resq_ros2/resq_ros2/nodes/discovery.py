"""ROS 2 vehicle discovery node."""


def main() -> None:
    try:
        import rclpy
    except ImportError as exc:
        raise SystemExit("ROS 2 rclpy is not available.") from exc
    rclpy.init()
    node = rclpy.create_node("resq_drone_discovery")
    node.get_logger().info("Vehicle discovery node started.")
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
