"""ROS 2, PX4, and Gazebo health reporting node."""


def main() -> None:
    try:
        import rclpy
    except ImportError as exc:
        raise SystemExit("ROS 2 rclpy is not available.") from exc
    rclpy.init()
    node = rclpy.create_node("resq_simulation_health")
    node.get_logger().info("Simulation health node started.")
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()
