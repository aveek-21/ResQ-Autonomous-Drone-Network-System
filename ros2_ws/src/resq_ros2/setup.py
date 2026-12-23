from setuptools import find_packages, setup

package_name = "resq_ros2"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(),
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="ResQ Development",
    maintainer_email="resq@example.invalid",
    description="ROS 2 bridge for ResQ",
    license="MIT",
    entry_points={
        "console_scripts": [
            "resq_bridge = resq_ros2.nodes.bridge:main",
            "drone_discovery = resq_ros2.nodes.discovery:main",
            "telemetry = resq_ros2.nodes.telemetry:main",
            "mission_command = resq_ros2.nodes.mission_command:main",
            "simulation_health = resq_ros2.nodes.simulation_health:main",
        ],
    },
)
