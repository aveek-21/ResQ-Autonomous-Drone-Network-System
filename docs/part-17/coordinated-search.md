# Coordinated Search

`CoordinatedSearchPlanner` partitions rectangular regions into deterministic
grid sections and can assign available drones round-robin. Planned sections
track searched state and support reassignment through the `SearchPlan` model.
