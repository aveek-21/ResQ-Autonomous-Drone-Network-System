# Local Development

Backend:

```powershell
cd "D:\Programming\Projects\ResQ Autonomous Drone Network"
python -m pip install -e .
python -m pip install fastapi uvicorn httpx python-multipart passlib argon2-cffi
python -m resq.api.bootstrap_operator --operator-id OP001
python -m uvicorn resq.api.main:app --reload --host 127.0.0.1 --port 8000
```

The bootstrap command prompts for a private password (minimum 12 characters)
and saves its Argon2 hash in `data/resq.sqlite3`. Set `RESQ_DATABASE_PATH` to
choose another SQLite file. The database currently persists operator accounts;
simulation data and login sessions remain in memory. Use
`--reset-password` with the bootstrap command to replace an existing account's
password.

Frontend:

```powershell
cd "D:\Programming\Projects\ResQ Autonomous Drone Network\frontend"
npm install
npm run dev
```

Open `http://localhost:5173`. The frontend proxies `/api` and `/ws` to the
backend at `127.0.0.1:8000`.

In simulation mode, starting the engine runs its fixed-timestep simulation
automatically at 10 Hz; pause stops simulated time and advance adds one step.
Weather wind affects the drones' ground track, including horizontal drift
during landing, and the resulting travel distance contributes to battery use.
Wind direction uses meteorological convention (the direction the wind comes
from); vertical wind and aerodynamic attitude effects are not modeled.
The Gazebo Harmonic/PX4 SITL adapters require their ROS 2 runtime in Ubuntu/WSL;
they are not bundled with the Windows development server.
