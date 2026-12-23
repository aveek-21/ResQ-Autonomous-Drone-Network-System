# Part 21 Testing

Ordinary tests use `MockPX4Adapter` and never require ROS 2 or hardware:

```powershell
python -m pytest tests/unit/test_integration.py -v
python -m pytest tests/unit -q
python -m ruff check src tests
```

Actual SITL, Gazebo, DDS, ROS 2 node, sensor, and multi-drone tests must run
in Ubuntu and are not claimed unless their processes and state transitions are
actually observed.
