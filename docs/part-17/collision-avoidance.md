# Collision Avoidance

`CollisionAvoidance` compares horizontal and vertical separation and predicts
closest approach over a configurable horizon. It emits recommendations but
never directly modifies drone commands or overrides flight controllers.
This is a simulation-level aid, not certified aviation-grade collision avoidance.
