# Mission Reassignment

`MissionReassignmentService` interrupts or cancels only the affected mission,
calculates replacement candidates through the task allocator, and records
the previous and replacement drone identifiers. Recovery procedures remain
controlled by the existing `SimulationEngine` and recovery components.
