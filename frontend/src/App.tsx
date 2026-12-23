import React from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "./api";
import { displayDroneName } from "./formatters";
import { ROOFTOP_LANDING_SITES } from "./rooftopSites";
import {
  playLandingSound,
  playTakeoffSound,
  startRotorSound,
  stopAllRotorSounds,
  stopRotorSound,
  unlockSoundEffects,
} from "./soundEffects";
import { useViewStore } from "./store";
import {
  AlertPanel,
  FleetPanel,
  MissionPanel,
  RecoveryPanel,
  RescuePanel,
  AnalyticsPanel,
  DataTable,
} from "./components/OperationsPanels";
import type {
  Alert,
  AnalyticsData,
  Drone,
  Incident,
  Mission,
  CameraStatus,
  RecoveryData,
  SimulationStatus,
  WeatherState,
} from "./types";

const World3D = React.lazy(async () => {
  const module = await import("./components/World3D");
  return { default: module.World3D };
});

const WEATHER_PRESETS: Record<WeatherState["condition"], WeatherState> = {
  clear: { condition: "clear", wind_speed_mps: 1, wind_direction_deg: 270, visibility_m: 10000, rainfall_mm_per_hour: 0 },
  cloudy: { condition: "cloudy", wind_speed_mps: 3, wind_direction_deg: 270, visibility_m: 8000, rainfall_mm_per_hour: 0 },
  rain: { condition: "rain", wind_speed_mps: 4, wind_direction_deg: 270, visibility_m: 5000, rainfall_mm_per_hour: 5 },
  heavy_rain: { condition: "heavy_rain", wind_speed_mps: 7, wind_direction_deg: 270, visibility_m: 1500, rainfall_mm_per_hour: 25 },
  fog: { condition: "fog", wind_speed_mps: 1, wind_direction_deg: 270, visibility_m: 400, rainfall_mm_per_hour: 0 },
  storm: { condition: "storm", wind_speed_mps: 12, wind_direction_deg: 270, visibility_m: 1000, rainfall_mm_per_hour: 40 },
};

async function responseError(response: Response, fallback: string) {
  try {
    const payload = await response.json();
    if (typeof payload.detail === "string") return payload.detail;
  } catch {
    // Non-JSON error responses use the HTTP status as the useful fallback.
  }
  return `${fallback} (HTTP ${response.status})`;
}

function usePolling<T>(path: string, interval = 1000) {
  return useQuery({
    queryKey: [path],
    queryFn: () => apiGet<T>(path),
    refetchInterval: interval,
  });
}

export function App() {
  const dronesQuery = usePolling<{ items: Drone[]; count: number }>("/api/v1/drones", 1000);
  const missionsQuery = usePolling<{ items: Mission[]; count: number }>("/api/v1/missions", 2000);
  const statusQuery = usePolling<SimulationStatus>("/api/v1/simulation/status", 2000);
  const alertsQuery = usePolling<{ items: Alert[]; count: number }>("/api/v1/alerts", 2000);
  const incidentsQuery = usePolling<{ items: Incident[]; count: number }>("/api/v1/incidents", 3000);
  const recoveryQuery = usePolling<RecoveryData>("/api/v1/recovery", 3000);
  const analyticsQuery = usePolling<AnalyticsData>("/api/v1/analytics", 5000);
  const [operatorToken, setOperatorToken] = React.useState<string | null>(
    () => sessionStorage.getItem("resq_operator_token"),
  );
  const [loginOpen, setLoginOpen] = React.useState(false);
  const [loginError, setLoginError] = React.useState("");
  const [collapsed, setCollapsed] = React.useState(false);
  const [sidebarMode, setSidebarMode] = React.useState<"auto" | "expanded" | "collapsed">("auto");
  const [socketConnected, setSocketConnected] = React.useState(false);
  const [activeSection, setActiveSection] = React.useState("Live Simulation");
  const [actionError, setActionError] = React.useState("");
  const [simulationMessage, setSimulationMessage] = React.useState("");
  const [simulationBusy, setSimulationBusy] = React.useState(false);
  const [soundEnabled, setSoundEnabled] = React.useState(
    () => localStorage.getItem("resq_sound_fx") !== "false",
  );
  const previousDroneStatuses = React.useRef(new Map<string, string>());

  const drones = dronesQuery.data?.items ?? [];
  const missions = missionsQuery.data?.items ?? [];
  const alerts = alertsQuery.data?.items ?? [];
  const incidents = incidentsQuery.data?.items ?? [];
  const status = statusQuery.data;
  const allowUnauthenticated = status?.operating_mode === "simulation";
  const dataError = dronesQuery.error ?? missionsQuery.error ?? statusQuery.error;
  const selectedDroneId = useViewStore((state) => state.selectedDroneId);
  const setSelectedDrone = useViewStore((state) => state.setSelectedDrone);
  const cameraMode = useViewStore((state) => state.cameraMode);
  const setCameraMode = useViewStore((state) => state.setCameraMode);
  const quality = useViewStore((state) => state.quality);
  const setQuality = useViewStore((state) => state.setQuality);
  const showFlood = useViewStore((state) => state.showFlood);
  const showRoutes = useViewStore((state) => state.showRoutes);
  const showRestricted = useViewStore((state) => state.showRestricted);
  const toggleFlood = useViewStore((state) => state.toggleFlood);
  const toggleRoutes = useViewStore((state) => state.toggleRoutes);
  const toggleRestricted = useViewStore((state) => state.toggleRestricted);
  const selectedDrone = drones.find((drone) => drone.drone_id === selectedDroneId);
  const activeTargetOperation = missions.find(
    (mission) =>
      mission.mission_id === selectedDrone?.current_mission_id &&
      mission.land_on_completion,
  );
  const averageIncidentConfidence = incidents.length > 0
    ? incidents.reduce((total, incident) => total + incident.confidence, 0) / incidents.length
    : null;
  const [selectedRooftopSiteId, setSelectedRooftopSiteId] = React.useState<string | null>(null);
  const selectedRooftopSite = ROOFTOP_LANDING_SITES.find(
    (site) => site.id === selectedRooftopSiteId,
  ) ?? null;
  const cameraQuery = usePolling<CameraStatus>(
    selectedDroneId
      ? `/api/v1/camera/${encodeURIComponent(selectedDroneId)}/status`
      : "/api/v1/camera/status",
    3000,
  );
  const camera = cameraQuery.data;
  const [cameraUrlOpen, setCameraUrlOpen] = React.useState(false);
  const [cameraError, setCameraError] = React.useState("");
  const [targetOperationBusy, setTargetOperationBusy] = React.useState(false);
  const [targetOperationError, setTargetOperationError] = React.useState("");
  const [targetOperationMessage, setTargetOperationMessage] = React.useState("");
  const [targetFormRevision, setTargetFormRevision] = React.useState(0);
  const [uploadedVideo, setUploadedVideo] = React.useState<{ file: File; url: string } | null>(null);
  const [videoUploadError, setVideoUploadError] = React.useState("");
  const videoInputRef = React.useRef<HTMLInputElement>(null);

  React.useEffect(() => {
    return () => {
      if (uploadedVideo) URL.revokeObjectURL(uploadedVideo.url);
    };
  }, [uploadedVideo]);

  React.useEffect(() => {
    if (!selectedDroneId && drones.length > 0) {
      setSelectedDrone(drones[0].drone_id);
    }
  }, [drones, selectedDroneId, setSelectedDrone]);

  React.useEffect(() => {
    const activeDroneIds = new Set<string>();
    for (const drone of drones) {
      const previousStatus = previousDroneStatuses.current.get(drone.drone_id);
      const inFlight = ["flying", "returning", "landing"].includes(drone.status);
      activeDroneIds.add(drone.drone_id);

      if (soundEnabled && inFlight) {
        startRotorSound(drone.drone_id);
      } else {
        stopRotorSound(drone.drone_id);
      }
      if (
        soundEnabled &&
        previousStatus === "landing" &&
        drone.status === "landed"
      ) {
        playLandingSound();
      }
      previousDroneStatuses.current.set(drone.drone_id, drone.status);
    }

    for (const droneId of previousDroneStatuses.current.keys()) {
      if (!activeDroneIds.has(droneId)) {
        stopRotorSound(droneId);
        previousDroneStatuses.current.delete(droneId);
      }
    }
  }, [drones, soundEnabled]);

  React.useEffect(() => () => stopAllRotorSounds(), []);

  React.useEffect(() => {
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let disposed = false;

    const connect = () => {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(`${protocol}//${window.location.host}/ws/operations`);
      socket.onopen = () => setSocketConnected(true);
      socket.onclose = () => {
        setSocketConnected(false);
        if (!disposed) retryTimer = window.setTimeout(connect, 3000);
      };
      socket.onerror = () => socket?.close();
    };
    connect();
    return () => {
      disposed = true;
      if (retryTimer) window.clearTimeout(retryTimer);
      socket?.close();
    };
  }, []);

  async function login(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoginError("");
    const form = new FormData(event.currentTarget);
    try {
      const response = await fetch("/api/v1/operators/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          operator_id: form.get("operator_id"),
          password: form.get("password"),
        }),
      });
      if (!response.ok) {
        setLoginError(await responseError(response, "Login failed."));
        return;
      }
      const data = await response.json();
      sessionStorage.setItem("resq_operator_token", data.access_token);
      setOperatorToken(data.access_token);
      setLoginOpen(false);
    } catch (caught) {
      setLoginError(caught instanceof Error ? caught.message : "Unable to contact the operator service.");
    }
  }

  async function logout() {
    if (!operatorToken) return;
    setActionError("");
    try {
      const response = await fetch("/api/v1/operators/logout", {
        method: "POST",
        headers: { "X-Operator-Token": operatorToken },
      });
      if (!response.ok) throw new Error(await responseError(response, "Sign out failed."));
      sessionStorage.removeItem("resq_operator_token");
      setOperatorToken(null);
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : "Sign out failed.");
    }
  }

  function invalidateOperations() {
    void dronesQuery.refetch();
    void missionsQuery.refetch();
    void incidentsQuery.refetch();
    void alertsQuery.refetch();
    void statusQuery.refetch();
  }

  function renderOperationsSection() {
    if (activeSection === "Fleet") {
      return (
        <FleetPanel
          drones={drones}
          token={operatorToken}
          allowUnauthenticated={allowUnauthenticated}
          onChanged={invalidateOperations}
        />
      );
    }
    if (activeSection === "Missions") {
      return (
        <MissionPanel
          missions={missions}
          drones={drones}
          token={operatorToken}
          allowUnauthenticated={allowUnauthenticated}
          onChanged={invalidateOperations}
        />
      );
    }
    if (activeSection === "Rescue") {
      return (
        <RescuePanel
          incidents={incidents}
          token={operatorToken}
          allowUnauthenticated={allowUnauthenticated}
          onChanged={invalidateOperations}
        />
      );
    }
    if (activeSection === "Intelligence") {
      return (
        <DataTable
          title="DISASTER INTELLIGENCE"
          columns={["SOURCE", "STATUS", "DATA AVAILABILITY"]}
          rows={[[<b key="px4">PX4 / ROS 2</b>, status?.px4_connected ? "CONNECTED" : "NOT CONNECTED", "No external perception stream confirmed"]]}
        />
      );
    }
    if (activeSection === "Recovery") {
      return <RecoveryPanel data={recoveryQuery.data} />;
    }
    if (activeSection === "Alerts") {
      return (
        <AlertPanel
          alerts={alerts}
          token={operatorToken}
          allowUnauthenticated={allowUnauthenticated}
          onChanged={invalidateOperations}
        />
      );
    }
    if (activeSection === "Analytics") {
      return <AnalyticsPanel data={analyticsQuery.data} />;
    }
    if (activeSection === "Settings") {
      return (
        <DataTable
          title="SYSTEM SETTINGS"
          columns={["SETTING", "CURRENT VALUE", "CAPABILITY"]}
          rows={[
            ["OPERATING MODE", status?.operating_mode ?? "unknown", "Configured by backend"],
            ["INTEGRATION", status?.integration_mode ?? "unknown", "Adapter status is explicit"],
            ["QUALITY", quality.toUpperCase(), "Presentation-only setting"],
            ["FLOOD LAYER", showFlood ? "ENABLED" : "DISABLED", "Visual representation only"],
            ["ROUTE LAYER", showRoutes ? "ENABLED" : "DISABLED", "Actual mission data"],
            ["RESTRICTED LAYER", showRestricted ? "ENABLED" : "DISABLED", "Visual representation only"],
          ]}
        />
      );
    }
    return null;
  }

  async function simulationAction(action: "start" | "pause" | "advance") {
    if (!operatorToken && !allowUnauthenticated) {
      setLoginOpen(true);
      return;
    }
    setActionError("");
    setSimulationMessage("");
    setSimulationBusy(true);
    try {
      const query = action === "start" ? "?confirm=true" : action === "advance" ? "?steps=1" : "";
      const response = await fetch(`/api/v1/simulation/${action}${query}`, {
        method: "POST",
        headers: operatorToken ? { "X-Operator-Token": operatorToken } : {},
      });
      if (!response.ok) throw new Error(await responseError(response, `Simulation ${action} failed.`));
      const result = await response.json() as Pick<SimulationStatus, "tick_count" | "simulation_time">;
      invalidateOperations();
      setSimulationMessage(
        action === "advance"
          ? `Advanced to tick ${result.tick_count}.`
          : `Simulation ${action === "start" ? "started" : "paused"}.`,
      );
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : `Simulation ${action} failed.`);
    } finally {
      setSimulationBusy(false);
    }
  }

  async function changeWeather(condition: WeatherState["condition"]) {
    if (!operatorToken && !allowUnauthenticated) {
      setLoginOpen(true);
      return;
    }
    setActionError("");
    setSimulationMessage("");
    try {
      const response = await fetch("/api/v1/simulation/weather", {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          ...(operatorToken ? { "X-Operator-Token": operatorToken } : {}),
        },
        body: JSON.stringify(WEATHER_PRESETS[condition]),
      });
      if (!response.ok) throw new Error(await responseError(response, "Weather update failed."));
      void statusQuery.refetch();
      setSimulationMessage(`Weather set to ${condition.replaceAll("_", " ")}.`);
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : "Weather update failed.");
    }
  }

  async function configureCamera(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if ((!operatorToken && !allowUnauthenticated) || !selectedDroneId) {
      setCameraError("Select a drone and authenticate when operating in hardware mode.");
      return;
    }
    const form = new FormData(event.currentTarget);
    try {
      const response = await fetch(
        `/api/v1/camera/${encodeURIComponent(selectedDroneId)}/configure`,
        {
          method: "POST",
          headers: operatorToken
            ? {
                "Content-Type": "application/json",
                "X-Operator-Token": operatorToken,
              }
            : { "Content-Type": "application/json" },
          body: JSON.stringify({
            stream_url: form.get("stream_url"),
            source_type: form.get("source_type") ?? "mjpeg",
          }),
        },
      );
      if (!response.ok) {
        setCameraError(await responseError(response, "Camera setup failed."));
        return;
      }
      setCameraError("");
      setUploadedVideo(null);
      setVideoUploadError("");
      setCameraUrlOpen(false);
      void cameraQuery.refetch();
    } catch (caught) {
      setCameraError(caught instanceof Error ? caught.message : "Camera setup failed.");
    }
  }

  async function startTargetOperation(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!allowUnauthenticated || !selectedDroneId) {
      setTargetOperationError("Target flight operations are available in simulation mode only.");
      return;
    }

    if (soundEnabled) unlockSoundEffects();
    const form = new FormData(event.currentTarget);
    setTargetOperationBusy(true);
    setTargetOperationError("");
    setTargetOperationMessage("");
    try {
      const response = await fetch(
        `/api/v1/drones/${encodeURIComponent(selectedDroneId)}/target-operation`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...(operatorToken ? { "X-Operator-Token": operatorToken } : {}),
          },
          body: JSON.stringify({
            target_x: Number(form.get("target_x")),
            target_y: Number(form.get("target_y")),
            target_altitude_m: Number(form.get("target_altitude_m")),
            ...(form.get("landing_altitude_m")
              ? { landing_altitude_m: Number(form.get("landing_altitude_m")) }
              : {}),
            confirm: form.get("confirm_operation") === "on",
          }),
        },
      );
      if (!response.ok) {
        throw new Error(await responseError(response, "Drone target operation failed."));
      }
      const operation = await response.json() as Mission;
      if (soundEnabled) playTakeoffSound();
      setTargetOperationMessage(
        `Flight ${operation.mission_id} started. Landing target: ${operation.target.x}, ${operation.target.y}.`,
      );
      invalidateOperations();
    } catch (caught) {
      setTargetOperationError(caught instanceof Error ? caught.message : "Drone target operation failed.");
    } finally {
      setTargetOperationBusy(false);
    }
  }

  async function resetSelectedDrone() {
    if (!allowUnauthenticated || !selectedDroneId) return;
    if (!window.confirm("Reset this drone to its registered home position? Battery will not be restored.")) {
      return;
    }

    setTargetOperationBusy(true);
    setTargetOperationError("");
    setTargetOperationMessage("");
    try {
      const response = await fetch(
        `/api/v1/drones/${encodeURIComponent(selectedDroneId)}/reset?confirm=true`,
        {
          method: "POST",
          headers: operatorToken ? { "X-Operator-Token": operatorToken } : {},
        },
      );
      if (!response.ok) {
        throw new Error(await responseError(response, "Drone reset failed."));
      }
      setTargetFormRevision((revision) => revision + 1);
      setTargetOperationMessage("Drone reset to its registered home position. Battery was not restored.");
      invalidateOperations();
    } catch (caught) {
      setTargetOperationError(caught instanceof Error ? caught.message : "Drone reset failed.");
    } finally {
      setTargetOperationBusy(false);
    }
  }

  function toggleSoundEffects() {
    const nextEnabled = !soundEnabled;
    setSoundEnabled(nextEnabled);
    localStorage.setItem("resq_sound_fx", String(nextEnabled));
    if (nextEnabled) {
      unlockSoundEffects();
    } else {
      stopAllRotorSounds();
    }
  }

  function handleVideoUpload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file) return;

    const supportedVideoExtension = /\.(mp4|m4v|mov|webm|ogv|ogg)$/i.test(file.name);
    if (!file.type.startsWith("video/") && !supportedVideoExtension) {
      setVideoUploadError("Choose a supported video file to play in the live feed.");
      return;
    }

    setVideoUploadError("");
    setUploadedVideo({ file, url: URL.createObjectURL(file) });
  }

  const sidebarExpanded =
    sidebarMode === "expanded" ||
    (sidebarMode === "auto" && window.innerWidth > 1100);

  return (
    <main className={`gcs-3d ${collapsed ? "collapsed" : ""} ${sidebarMode === "expanded" ? "sidebar-expanded" : sidebarMode === "collapsed" ? "sidebar-collapsed" : ""}`}>
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">R</span>
          <div><strong>RESQ</strong><small>AUTONOMOUS NETWORK</small></div>
        </div>
        <button
          type="button"
          className="sidebar-toggle"
          aria-label={sidebarExpanded ? "Collapse sidebar" : "Expand sidebar"}
          aria-expanded={sidebarExpanded}
          title={sidebarExpanded ? "Collapse sidebar" : "Expand sidebar"}
          onClick={() => setSidebarMode((mode) =>
            mode === "auto"
              ? window.innerWidth <= 1100 ? "expanded" : "collapsed"
              : mode === "expanded" ? "collapsed" : "expanded",
          )}
        >
          {sidebarExpanded ? "‹" : "›"}
        </button>
        <nav>
          {["Overview", "Live Simulation", "Fleet", "Missions", "Rescue", "Intelligence", "Recovery", "Analytics", "Settings"].map((item, index) => (
            <button
              className={activeSection === item || (activeSection === "Overview" && item === "Overview") ? "active" : ""}
              key={item}
              onClick={() => setActiveSection(item)}
            >
              <span className="nav-glyph">{item === "Live Simulation" ? "3D" : String(index + 1).padStart(2, "0")}</span>
              {item}
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <span className={status?.engine_connected && socketConnected ? "connection live" : "connection"} />
          <div><b>{status?.engine_connected ? "ENGINE LINKED" : "ENGINE UNAVAILABLE"}</b><small>{status?.simulation_status ?? "disconnected"}</small></div>
        </div>
      </aside>

      <section className="command-shell">
        <header className={`topbar ${operatorToken ? "operator-active" : ""}`}>
          <div className="scenario">
            <span>SCENARIO</span>
            <b>FLOOD RESPONSE · LIVE SITL</b>
          </div>
          <div className="status-strip">
            <div><span className={status?.engine_connected ? "live" : ""}>RESQ</span></div>
          </div>
          {operatorToken && (
            <button
              className="operator"
              title="Sign out"
              aria-label="Sign out"
              onClick={() => void logout()}
            >
              <span>SIGN OUT</span>
            </button>
          )}
        </header>

        <div className="viewport">
          {activeSection !== "Live Simulation" && activeSection !== "Overview" ? (
            renderOperationsSection()
          ) : dataError ? (
            <div className="view-error">
              <b>BACKEND CONNECTION UNAVAILABLE</b>
              <span>{dataError instanceof Error ? dataError.message : "Unable to load operational state."}</span>
            </div>
          ) : (
            <React.Suspense fallback={<div className="view-error"><b>LOADING 3D WORLD</b></div>}>
              <World3D
                drones={drones}
                missions={missions}
                weather={status?.weather ?? WEATHER_PRESETS.rain}
                selectedLandingSiteId={selectedRooftopSiteId}
                onSelectLandingSite={setSelectedRooftopSiteId}
              />
            </React.Suspense>
          )}

          <div className="view-toolbar">
            <button onClick={() => setCameraMode("orbit")} className={cameraMode === "orbit" ? "active" : ""}>ORBIT</button>
            <button onClick={() => setCameraMode("follow")} className={cameraMode === "follow" ? "active" : ""}>FOLLOW</button>
            <button onClick={() => setCameraMode("top")} className={cameraMode === "top" ? "active" : ""}>TOP</button>
            <button onClick={() => setCameraMode("overview")} className={cameraMode === "overview" ? "active" : ""}>OVERVIEW</button>
          </div>

          <div className="simulation-toolbar">
            <button onClick={() => void simulationAction("start")} disabled={!status?.engine_connected || simulationBusy || status.simulation_status === "running" || status.simulation_status === "stopped"}>START</button>
            <button onClick={() => void simulationAction("pause")} disabled={!status?.engine_connected || simulationBusy || status.simulation_status !== "running"}>PAUSE</button>
            <button onClick={() => void simulationAction("advance")} disabled={!status?.engine_connected || simulationBusy || status.simulation_status !== "running"}>ADVANCE</button>
            <span>
              {status?.simulation_status?.toUpperCase() ?? "DISCONNECTED"}
              {status && <small>TICK {status.tick_count} · {status.simulation_time.toFixed(1)} S</small>}
            </span>
          </div>
          {actionError && <div className="inline-error app-action-error" role="alert">{actionError}</div>}
          {simulationMessage && <div className="simulation-feedback" role="status">{simulationMessage}</div>}

          <div className="layer-menu">
            <button className={showFlood ? "active" : ""} onClick={toggleFlood}>FLOOD</button>
            <button className={showRoutes ? "active" : ""} onClick={toggleRoutes}>ROUTES</button>
            <button className={showRestricted ? "active" : ""} onClick={toggleRestricted}>RESTRICTED</button>
            <select
              aria-label="Weather"
              className="weather-select"
              value={status?.weather?.condition ?? "rain"}
              disabled={!allowUnauthenticated && !operatorToken}
              onChange={(event) => void changeWeather(event.target.value as WeatherState["condition"])}
            >
              {Object.keys(WEATHER_PRESETS).map((condition) => (
                <option key={condition} value={condition}>
                  WEATHER · {condition.replaceAll("_", " ").toUpperCase()}
                </option>
              ))}
            </select>
            <select value={quality} onChange={(event) => setQuality(event.target.value as "low" | "balanced" | "high")}>
              <option value="low">QUALITY · LOW</option>
              <option value="balanced">QUALITY · BALANCED</option>
              <option value="high">QUALITY · HIGH</option>
            </select>
          </div>

          {selectedDrone && (
            <div className="live-field-hud">
              <div className="field-hud-head">
                <span>FLIGHT TELEMETRY</span>
                <b>LIVE</b>
              </div>
              <div className="field-compass">
                <i />
                <div>
                  <span>N · GRID POSITION</span>
                  <small>{selectedDrone.position.x.toFixed(0)} / {selectedDrone.position.y.toFixed(0)}</small>
                </div>
              </div>
              <div
                className="battery-gauge"
                style={{
                  "--battery": `${Math.round(selectedDrone.battery_percent * 3.6)}deg`,
                } as React.CSSProperties}
              >
                <div>
                  <span>BATTERY</span>
                  <strong>{selectedDrone.battery_percent.toFixed(0)}</strong>
                  <small>% REMAINING</small>
                </div>
              </div>
              <div className="field-stat">
                <div><span>GROUND SPEED</span><b>{selectedDrone.speed_mps.toFixed(1)} m/s</b></div>
                <i><span style={{ width: `${Math.min(100, selectedDrone.speed_mps / 20 * 100)}%` }} /></i>
              </div>
              <div className="field-stat">
                <div><span>ALTITUDE</span><b>{selectedDrone.altitude_m.toFixed(1)} m</b></div>
                <i><span style={{ width: `${Math.min(100, selectedDrone.altitude_m / 120 * 100)}%` }} /></i>
              </div>
            </div>
          )}

          <div className="field-crosshair" aria-hidden="true">
            <i /><i /><span />
          </div>

          {cameraUrlOpen && (
            <div className="camera-modal" onMouseDown={() => setCameraUrlOpen(false)}>
              <form onSubmit={(event) => void configureCamera(event)} onMouseDown={(event) => event.stopPropagation()}>
                <span>EXTERNAL CAMERA SOURCE</span>
                <h3>{selectedDrone ? displayDroneName(selectedDrone.drone_id) : "Selected drone"}</h3>
                {cameraError && <div className="login-error">{cameraError}</div>}
                <label>STREAM URL
                  <input name="stream_url" type="url" placeholder="https://host/camera/feed" required />
                </label>
                <label>SOURCE TYPE
                  <select name="source_type" defaultValue="mjpeg">
                    <option value="mjpeg">MJPEG</option>
                    <option value="snapshot">SNAPSHOT</option>
                  </select>
                </label>
                <button type="submit">CONNECT SOURCE</button>
              </form>
            </div>
          )}

          <div className="mission-rail">
          <div className="live-feed-panel">
            <div className="live-feed-head">
              <div><span className={uploadedVideo || camera?.available ? "live" : ""} /> CAMERA FEED</div>
              <div className="live-feed-actions">
                <button onClick={() => videoInputRef.current?.click()}>UPLOAD VIDEO</button>
                <button onClick={() => setCameraUrlOpen(true)} disabled={(!operatorToken && !allowUnauthenticated) || !selectedDrone}>
                {camera?.available ? "CHANGE" : "CONNECT"}
                </button>
              </div>
            </div>
            <input
              ref={videoInputRef}
              className="video-upload-input"
              type="file"
              accept="video/*,.mp4,.m4v,.mov,.webm,.ogv,.ogg"
              aria-label="Upload a drone video"
              onChange={handleVideoUpload}
            />
            <div className="live-feed-image">
              {uploadedVideo ? (
                <>
                  <video
                    src={uploadedVideo.url}
                    controls
                    playsInline
                    preload="metadata"
                    aria-label={`Uploaded drone video: ${uploadedVideo.file.name}`}
                    onError={() => setVideoUploadError("This video cannot be played by the browser. Try an MP4 or WebM file.")}
                  />
                  <button
                    className="uploaded-video-clear"
                    aria-label="Return to camera feed"
                    title="Return to camera feed"
                    onClick={() => {
                      setUploadedVideo(null);
                      setVideoUploadError("");
                    }}
                  >×</button>
                </>
              ) : camera?.available && camera.stream_url ? (
                <img src={camera.stream_url} alt={`Live camera feed for ${displayDroneName(camera.drone_id)}`} />
              ) : (
                <div className="no-camera">
                  <span>NO LIVE CAMERA SIGNAL</span>
                  <small>Configure an authenticated camera stream for the selected drone.</small>
                </div>
              )}
              {camera?.available && camera.stream_url && (
                <div className="feed-corners"><i /><i /><i /><i /></div>
              )}
            </div>
            {videoUploadError && <div className="feed-upload-error" role="alert">{videoUploadError}</div>}
            <div className="live-feed-footer">
              <span>{uploadedVideo ? "UPLOADED VIDEO" : camera?.available ? "EXTERNAL STREAM" : "STREAM UNAVAILABLE"}</span>
              <b title={uploadedVideo?.file.name}>{uploadedVideo?.file.name ?? (selectedDrone ? displayDroneName(selectedDrone.drone_id) : "NO DRONE")}</b>
            </div>
          </div>

          <div className="assessment-cards">
            <section className="assessment-card">
              <div className="assessment-card-head"><span>DETECTION OVERVIEW</span><i className={incidents.length > 0 ? "has-detections" : ""} /></div>
              <div className="assessment-values">
                <div><b>{incidents.length}</b><span>CANDIDATES</span></div>
                <div><b>{averageIncidentConfidence === null ? "—" : `${(averageIncidentConfidence * 100).toFixed(1)}%`}</b><span>AVG CONFIDENCE</span></div>
              </div>
              <small>{incidents.length > 0 ? "REPORTED INCIDENT RECORDS" : "NO VERIFIED INCIDENTS REPORTED"}</small>
            </section>
            <section className="assessment-card">
              <div className="assessment-card-head"><span>LANDING ASSESSMENT</span><i className={activeTargetOperation || selectedRooftopSite ? "assessment-ready" : ""} /></div>
              <b className="assessment-state">
                {activeTargetOperation
                  ? "TARGET ASSIGNED"
                  : selectedRooftopSite
                    ? "ROOFTOP SELECTED"
                    : "ASSESSMENT INCOMPLETE"}
              </b>
              <small>
                {activeTargetOperation
                  ? `X ${activeTargetOperation.target.x.toFixed(0)} · Y ${activeTargetOperation.target.y.toFixed(0)} · ROOF ${activeTargetOperation.landing_altitude_m?.toFixed(1) ?? "0.0"} M · ${activeTargetOperation.status.toUpperCase()}`
                  : selectedRooftopSite
                    ? `${selectedRooftopSite.name} · ROOF ${selectedRooftopSite.landingAltitudeM.toFixed(1)} M`
                    : "SELECT A MARKED ROOFTOP OR SET A MANUAL TARGET"}
              </small>
            </section>
          </div>

          {selectedDrone && (
            <div className="telemetry-card">
              <div className="telemetry-head">
                <span className={`status-light ${selectedDrone.status}`} />
                <div><b>{displayDroneName(selectedDrone.drone_id)}</b><small>{selectedDrone.status.toUpperCase()}</small></div>
                <strong>{selectedDrone.battery_percent.toFixed(0)}%</strong>
              </div>
              <div className="telemetry-grid">
                <div><span>ALTITUDE</span><b>{selectedDrone.altitude_m.toFixed(1)} m</b></div>
                <div><span>GROUND SPEED</span><b>{selectedDrone.speed_mps.toFixed(1)} m/s</b></div>
                <div><span>POSITION X</span><b>{selectedDrone.position.x.toFixed(1)}</b></div>
                <div><span>POSITION Y</span><b>{selectedDrone.position.y.toFixed(1)}</b></div>
                <div><span>POSITION Z</span><b>{selectedDrone.position.z.toFixed(1)}</b></div>
              </div>
              {selectedDrone.last_telemetry_time === null && (
                <div className="stale-warning">NO LIVE TELEMETRY RECEIVED</div>
              )}
              {activeTargetOperation && (
                <div className="target-operation-status">
                  <span>LANDING TARGET · {activeTargetOperation.status.toUpperCase()}</span>
                  <b>
                    X {activeTargetOperation.target.x.toFixed(0)} · Y {activeTargetOperation.target.y.toFixed(0)}
                    {" · "}APPROACH {activeTargetOperation.target.z.toFixed(1)} M
                    {" · "}ROOF {(activeTargetOperation.landing_altitude_m ?? 0).toFixed(1)} M
                  </b>
                </div>
              )}
              <div className="drone-operation">
                <div className="drone-operation-heading">
                  <b>TAKE OFF · TARGET · LAND</b>
                  <div className="drone-operation-tools">
                    <span>SIMULATION ONLY</span>
                    <button
                      type="button"
                      className="sound-toggle"
                      aria-pressed={soundEnabled}
                      onClick={toggleSoundEffects}
                    >
                      SOUND {soundEnabled ? "ON" : "OFF"}
                    </button>
                  </div>
                </div>
                {selectedDrone.status === "emergency" && (
                  <div className="drone-emergency-recovery">
                    <small>EMERGENCY · FLIGHT CONTROLS LOCKED</small>
                    <button
                      type="button"
                      disabled={!allowUnauthenticated || !selectedDrone.connected || targetOperationBusy}
                      onClick={() => void resetSelectedDrone()}
                    >
                      {targetOperationBusy ? "RESETTING..." : "RESET TO HOME"}
                    </button>
                  </div>
                )}
                <form
                  key={`${selectedDrone.drone_id}-${targetFormRevision}-${selectedRooftopSite?.id ?? "ground"}`}
                  onSubmit={(event) => void startTargetOperation(event)}
                >
                  <label className="landing-site-select">LANDING SITE
                    <select
                      name="landing_site"
                      value={selectedRooftopSiteId ?? ""}
                      onChange={(event) => setSelectedRooftopSiteId(event.target.value || null)}
                      disabled={targetOperationBusy}
                    >
                      <option value="">GROUND / CUSTOM TARGET</option>
                      {ROOFTOP_LANDING_SITES.map((site) => (
                        <option key={site.id} value={site.id}>
                          {site.name} · X {site.x} / Y {site.y} · ROOF {site.landingAltitudeM.toFixed(1)} M
                        </option>
                      ))}
                    </select>
                  </label>
                  <div className="drone-target-fields">
                    <label>TARGET X
                      <input name="target_x" type="number" min="0" max="99" step="1" defaultValue={selectedRooftopSite?.x ?? Math.round(selectedDrone.position.x)} required disabled={targetOperationBusy} />
                    </label>
                    <label>TARGET Y
                      <input name="target_y" type="number" min="0" max="99" step="1" defaultValue={selectedRooftopSite?.y ?? Math.round(selectedDrone.position.y)} required disabled={targetOperationBusy} />
                    </label>
                    <label>APPROACH ALTITUDE
                      <input
                        name="target_altitude_m"
                        type="number"
                        min={selectedRooftopSite ? selectedRooftopSite.landingAltitudeM + 2 : 0.1}
                        max="120"
                        step="0.1"
                        defaultValue={selectedRooftopSite
                          ? Math.min(120, Math.max(selectedRooftopSite.approachAltitudeM, selectedDrone.altitude_m))
                          : Math.max(20, selectedDrone.altitude_m)}
                        required
                        disabled={targetOperationBusy}
                      />
                    </label>
                  </div>
                  {selectedRooftopSite && (
                    <input
                      name="landing_altitude_m"
                      type="hidden"
                      value={selectedRooftopSite.landingAltitudeM}
                    />
                  )}
                  <label className="operation-confirm">
                    <input name="confirm_operation" type="checkbox" required disabled={targetOperationBusy} />
                    Confirm simulated takeoff and landing at target
                  </label>
                  <button
                    type="submit"
                    disabled={
                      !allowUnauthenticated ||
                      status?.simulation_status !== "running" ||
                      !["ready", "landed"].includes(selectedDrone.status) ||
                      !selectedDrone.connected ||
                      targetOperationBusy
                    }
                  >
                    {targetOperationBusy
                      ? "STARTING..."
                      : selectedRooftopSite
                        ? "TAKE OFF & LAND ON ROOF"
                        : "TAKE OFF & LAND"}
                  </button>
                </form>
                {status?.simulation_status !== "running" && allowUnauthenticated && (
                  <small className="operation-hint">START THE SIMULATION TO ENABLE FLIGHT CONTROLS</small>
                )}
                <small className="operation-hint">
                  {selectedRooftopSite
                    ? "ROOF LANDING SELECTED · APPROACH MUST CLEAR ROOF BY 2 M"
                    : "SELECT A MARKED ROOFTOP OR USE A GROUND TARGET"}
                </small>
                <small className="operation-hint">TARGET X/Y MUST BE BETWEEN 0 AND 99</small>
                {!["ready", "landed", "emergency"].includes(selectedDrone.status) && (
                  <small className="operation-hint">
                    FLIGHT CONTROLS REQUIRE A READY OR LANDED DRONE
                  </small>
                )}
                {!allowUnauthenticated && (
                  <small className="operation-hint">HARDWARE FLIGHT CONTROL IS NOT AVAILABLE</small>
                )}
                {targetOperationError && <div className="inline-error" role="alert">{targetOperationError}</div>}
                {targetOperationMessage && <div className="operation-success" role="status">{targetOperationMessage}</div>}
              </div>
            </div>
          )}
          </div>

          <div className="field-assessment">
            <div>
              <span>LIVE FIELD ASSESSMENT</span>
              <b>{incidents.length > 0 ? `${incidents.length} INCIDENT${incidents.length === 1 ? "" : "S"}` : "NO VERIFIED INCIDENTS"}</b>
            </div>
            <div>
              <span>ACTIVE MISSION</span>
              <b>{selectedDrone?.current_mission_id ?? "NONE"}</b>
            </div>
            <div>
              <span>RESTRICTED AREA</span>
              <b>{showRestricted ? "VISIBLE" : "HIDDEN"}</b>
            </div>
          </div>
        </div>

        <footer className="operations-panel">
          <button className="collapse" onClick={() => setCollapsed((value) => !value)}>{collapsed ? "OPEN" : "CLOSE"}</button>
          <div className="fleet-strip">
            <span>FLEET</span>
            {drones.map((drone) => (
              <button
                key={drone.drone_id}
                className={selectedDroneId === drone.drone_id ? "selected" : ""}
                onClick={() => setSelectedDrone(drone.drone_id)}
              >
                <i className={drone.status} />
                <b>{displayDroneName(drone.drone_id)}</b>
                <small>{drone.battery_percent.toFixed(0)}%</small>
              </button>
            ))}
            {drones.length === 0 && <small>NO REGISTERED DRONES</small>}
          </div>
          <div className="event-strip">
            <span>OPERATIONS</span>
            {alerts.slice(-3).reverse().map((alert) => (
              <div key={alert.alert_id} className={alert.severity}>
                <b>{alert.category.replaceAll("_", " ").toUpperCase()}</b>
                <small>{alert.description}</small>
              </div>
            ))}
            {alerts.length === 0 && <small>NO ACTIVE ALERTS</small>}
          </div>
        </footer>
      </section>

      {loginOpen && (
        <div className="login-overlay" onMouseDown={() => setLoginOpen(false)}>
          <form onSubmit={(event) => void login(event)} onMouseDown={(event) => event.stopPropagation()}>
            <span>AUTHORIZED OPERATOR</span>
            <h2>ResQ command access</h2>
            {loginError && <div className="login-error">{loginError}</div>}
            <label>OPERATOR ID<input name="operator_id" required /></label>
            <label>PASSWORD<input name="password" type="password" minLength={12} required /></label>
            <button type="submit">AUTHENTICATE</button>
          </form>
        </div>
      )}
    </main>
  );
}
