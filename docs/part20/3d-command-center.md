# 3D Command Center

The React Three Fiber viewport renders backend-authoritative ResQ drone state.
It does not create or advance a separate simulation.

The procedural temporary drone model must be replaced with a GLTF/GLB model
only if a licensed asset is available. Camera modes, terrain layers, route
visibility, and quality presets are local presentation controls.

Drone movement is interpolated from successive API telemetry samples. Missing
telemetry is displayed as unavailable/stale rather than fabricated movement.
Mission lines represent planned backend mission targets, not verified flown
routes.
