# Simulation Guide

The deterministic mock adapter allows discovery and telemetry behavior to be
tested without external binaries. The PX4 SITL adapter raises an explicit
unavailable error until the Ubuntu ROS 2 runtime is connected.

Gazebo orchestration is a lifecycle boundary only until a compatible
PX4/Gazebo release pair is verified. No simulated flight or sensor result is
claimed until the external processes are actually executed and observed.
