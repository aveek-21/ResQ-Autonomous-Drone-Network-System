# Search Intelligence

`SearchIntelligenceEngine` validates and processes structured
`SearchObservation` records. It associates observations with the incident
registry and deduplicator, preserves drone and observation references, and
records operational events. Missing GPS or mission data is represented as
`None`; the system does not fabricate coordinates.
