# Part 17 Testing

Fleet unit coverage is in
`tests/unit/test_fleet_coordination.py`. Run:

```powershell
python -m pytest tests/unit -v
python -m ruff check src tests
python -m ruff format --check src tests
```

The suite covers registration, snapshots, health states, deterministic
allocation, collision geometry, zone lifecycle, and coordinated search
completion.
