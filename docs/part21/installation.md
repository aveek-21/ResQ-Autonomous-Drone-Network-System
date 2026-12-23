# Ubuntu Installation and Startup

The exact PX4, Gazebo, DDS, and `px4_msgs` versions must be confirmed against
the selected compatible releases. No machine-specific path or credential is
embedded in this repository.

From Ubuntu 24.04:

```bash
cd /path/to/ResQ
bash scripts/simulation/verify_environment.sh
bash scripts/simulation/build_ros2.sh
bash scripts/simulation/start_simulation.sh
```

Before sending commands, start and verify the release-matched Micro XRCE-DDS
Agent, PX4 SITL, and Gazebo processes. The script intentionally does not claim
or infer a successful external runtime.
