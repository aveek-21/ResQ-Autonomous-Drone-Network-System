# Part 20 Architecture

The Ground Control Station uses FastAPI as an application facade over existing
ResQ simulation, mission, fleet, recovery, and rescue services. It does not
create a competing simulation engine.

The shared `GCSState` owns API-only state: SQLite-backed operator accounts,
in-memory sessions, telemetry history buffers, alerts, rescue registries, and
audit records. Mission commands continue through `MissionManager` and
`SafetyManager`.
