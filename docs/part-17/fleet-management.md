# Fleet Management

`FleetManager` maintains independent fleet membership and availability derived
from `DroneState`, connectivity, and `MissionManager` assignments.
`DroneRegistry` prevents duplicate identifiers and provides copy-safe retrieval.
`FleetSnapshot` is frozen Pydantic data containing per-drone records and
operational counts.
