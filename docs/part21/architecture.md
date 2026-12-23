# Part 21 Architecture

ResQ remains the mission and disaster-intelligence application. ROS 2 is an
optional communication boundary; PX4 SITL owns low-level simulated flight
control; Gazebo owns physics and sensor simulation.

The integration package provides typed adapter, registry, command, telemetry,
coordinate, health, and Gazebo boundaries. The ordinary Python test suite uses
the deterministic mock PX4 adapter and never requires ROS 2 or external binaries.
