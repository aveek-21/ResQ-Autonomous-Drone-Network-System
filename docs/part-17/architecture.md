# Part 17 Fleet Architecture

Part 17 adds an optional `resq.fleet` coordination layer. The fleet package
owns membership and coordination state, while existing `MissionManager`,
`SafetyManager`, `SimulationEngine`, navigation, and recovery components remain
the owners of mission and flight behavior.

The main components are:

- `FleetManager` and `DroneRegistry`: fleet membership and immutable snapshots.
- `FleetHealthMonitor`: battery, connectivity, emergency, and telemetry health.
- `GreedyTaskAllocator`: deterministic mission-to-drone assignment.
- `FleetScheduler`: priority-aware concurrent scheduling.
- `CollisionAvoidance`: geometric simulation-level risk detection.
- `ZoneManager`: search-zone assignment and lifecycle.
- `MissionReassignmentService`: replacement selection for interrupted work.
- `CoordinatedSearchPlanner`: grid and extensible search planning.
- `FleetAnalyticsService`: fleet and mission metrics.

The simulation engine accepts an optional fleet manager and optional collision
avoidance component. Existing single-drone behavior is unchanged.
