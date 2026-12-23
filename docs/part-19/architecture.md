# Part 19 Rescue Intelligence Architecture

Part 19 connects aerial observations to operator-verified rescue operations.
The rescue package maintains incident, resource, task, and recommendation
state independently from flight control.

- Search intelligence validates observations and associates incidents.
- The incident registry owns incident lifecycle and audit history.
- Deduplication and tracking associate repeated observations.
- Prioritization provides explainable decision support.
- Adaptive search reuses the Part 17 coordinated search interface.
- Search coverage reports geometric estimates, not verified visual coverage.
- Rescue resources and tasks manage operator-authorized operational work.
- Mission assignment uses existing `MissionManager` interfaces.
- Safety and consequential rescue deployment remain under existing safeguards
  and human/operator authorization.
