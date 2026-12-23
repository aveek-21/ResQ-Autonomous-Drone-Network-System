# API Reference

Versioned endpoints are available below `/api/v1`.

Key route groups:

- `/system`, `/health`
- `/drones`, `/fleet`, `/telemetry`
- `/missions`
- `/incidents`, `/recovery`
- `/alerts`, `/analytics`, `/audit`
- `/operators`

Protected consequential operations use `X-Operator-Token`.
Mission creation and start/cancellation require explicit `confirm: true`.
