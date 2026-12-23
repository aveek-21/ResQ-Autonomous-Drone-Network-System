import React from "react";
import { apiGet } from "../api";
import { displayDroneName } from "../formatters";
import type {
  Alert,
  AnalyticsData,
  Drone,
  Incident,
  Mission,
  RecoveryData,
} from "../types";

async function apiPost<T>(
  path: string,
  token: string | null,
  body?: Record<string, unknown>,
): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers["X-Operator-Token"] = token;
  const response = await fetch(path, {
    method: "POST",
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(typeof payload.detail === "string" ? payload.detail : "Request failed");
  }
  return response.json() as Promise<T>;
}

export function DataTable({
  title,
  error,
  columns,
  rows,
}: {
  title: React.ReactNode | null;
  error?: string;
  columns: string[];
  rows: Array<Array<React.ReactNode>>;
}) {
  return (
    <section className="operations-view">
      {title !== null && <div className="operations-title">{title}</div>}
      {error && <div className="inline-error" role="alert">{error}</div>}
      {rows.length === 0 ? (
        <div className="operations-empty">NO RECORDS AVAILABLE</div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead><tr>{columns.map((column) => <th key={column}>{column}</th>)}</tr></thead>
            <tbody>
              {rows.map((row, index) => (
                <tr key={index}>{row.map((value, column) => <td key={column}>{value}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function FleetPanel({
  drones,
  token,
  allowUnauthenticated,
  onChanged,
}: {
  drones: Drone[];
  token: string | null;
  allowUnauthenticated: boolean;
  onChanged: () => void;
}) {
  const [error, setError] = React.useState("");
  const canOperate = Boolean(token) || allowUnauthenticated;

  async function addSimulatedDrone() {
    if (!canOperate) {
      setError("Operator authentication is required in hardware mode.");
      return;
    }
    const suffix = drones.filter((drone) => drone.drone_id.startsWith("RESQ-DEMO-")).length + 1;
    try {
      await apiPost(
        "/api/v1/drones/register",
        token,
        {
          drone_id: `RESQ-DEMO-${String(suffix).padStart(3, "0")}`,
          x: 45 + suffix * 4,
          y: -45 - suffix * 3,
          z: 20,
          battery_percent: 100,
        },
      );
      setError("");
      onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Drone registration failed.");
    }
  }

  return (
    <section className="operations-view">
      <div className="operations-title">
        FLEET MANAGEMENT
        <button onClick={() => void addSimulatedDrone()} disabled={!canOperate}>ADD SIMULATED DRONE</button>
      </div>
      {error && <div className="inline-error">{error}</div>}
      {drones.length === 0 ? (
        <div className="operations-empty">NO DRONES REGISTERED</div>
      ) : (
        <DataTable
          title={null}
      columns={["DRONE", "STATUS", "BATTERY", "ALTITUDE", "MISSION", "CONNECTION"]}
      rows={drones.map((drone) => [
        <b key="id">{displayDroneName(drone.drone_id)}</b>,
        drone.status.toUpperCase(),
        `${drone.battery_percent.toFixed(1)}%`,
        `${drone.altitude_m.toFixed(1)} m`,
        drone.current_mission_id ?? "UNASSIGNED",
        drone.connected ? "CONNECTED" : "OFFLINE",
      ])}
        />
      )}
    </section>
  );
}

export function MissionPanel({
  missions,
  drones,
  token,
  allowUnauthenticated,
  onChanged,
}: {
  missions: Mission[];
  drones: Drone[];
  token: string | null;
  allowUnauthenticated: boolean;
  onChanged: () => void;
}) {
  const [formOpen, setFormOpen] = React.useState(false);
  const [error, setError] = React.useState("");
  const canOperate = Boolean(token) || allowUnauthenticated;

  async function createMission(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canOperate) {
      setError("Operator authentication is required in hardware mode.");
      return;
    }
    const form = new FormData(event.currentTarget);
    try {
      await apiPost<Mission>(
        "/api/v1/missions",
        token,
        {
          mission_id: form.get("mission_id"),
          description: form.get("description"),
          target_x: Number(form.get("target_x")),
          target_y: Number(form.get("target_y")),
          target_z: Number(form.get("target_z")),
          priority: Number(form.get("priority")),
          drone_id: form.get("drone_id") || null,
          confirm: true,
        },
      );
      setFormOpen(false);
      setError("");
      onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Mission creation failed.");
    }
  }

  async function missionAction(missionId: string, action: "start" | "cancel") {
    if (!canOperate) {
      setError("Operator authentication is required in hardware mode.");
      return;
    }
    try {
      await apiPost<Mission>(
        `/api/v1/missions/${encodeURIComponent(missionId)}/${action}?confirm=true`,
        token,
      );
      setError("");
      onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Mission action failed.");
    }
  }

  return (
    <section className="operations-view">
      <div className="operations-title">
        MISSION CONTROL
        <button onClick={() => setFormOpen(true)} disabled={!canOperate}>NEW MISSION</button>
      </div>
      {error && <div className="inline-error">{error}</div>}
      {missions.length === 0 ? (
        <div className="operations-empty">NO MISSIONS CREATED</div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>MISSION</th><th>STATUS</th><th>DRONE</th><th>PRIORITY</th><th>TARGET</th><th>ACTIONS</th></tr></thead>
            <tbody>
              {missions.map((mission) => (
                <tr key={mission.mission_id}>
                  <td><b>{mission.mission_id}</b><small>{mission.description}</small></td>
                  <td>{mission.status.toUpperCase()}</td>
                  <td>{mission.assigned_drone_id ?? "UNASSIGNED"}</td>
                  <td>{mission.priority}</td>
                  <td>{mission.target.x.toFixed(1)}, {mission.target.y.toFixed(1)}, {mission.target.z.toFixed(1)}</td>
                  <td className="row-actions">
                    {mission.status === "assigned" && (
                      <button disabled={!canOperate} onClick={() => void missionAction(mission.mission_id, "start")}>START</button>
                    )}
                    {(mission.status === "pending" || mission.status === "assigned" || mission.status === "in_progress") && (
                      <button disabled={!canOperate} onClick={() => void missionAction(mission.mission_id, "cancel")}>CANCEL</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {formOpen && (
        <div className="inline-modal">
          <form onSubmit={(event) => void createMission(event)}>
            <b>CREATE CONFIRMED MISSION</b>
            <label>MISSION ID<input name="mission_id" required /></label>
            <label>DESCRIPTION<input name="description" required /></label>
            <label>ASSIGNED DRONE
              <select name="drone_id" defaultValue="">
                <option value="">UNASSIGNED</option>
                {drones.filter((drone) => drone.connected).map((drone) => (
                  <option value={drone.drone_id} key={drone.drone_id}>{displayDroneName(drone.drone_id)}</option>
                ))}
              </select>
            </label>
            <div className="form-grid">
              <label>TARGET X<input name="target_x" type="number" step="0.1" defaultValue="50" required /></label>
              <label>TARGET Y<input name="target_y" type="number" step="0.1" defaultValue="-50" required /></label>
              <label>TARGET Z<input name="target_z" type="number" step="0.1" defaultValue="20" required /></label>
              <label>PRIORITY<select name="priority" defaultValue="3"><option value="1">1</option><option value="2">2</option><option value="3">3</option><option value="4">4</option><option value="5">5</option></select></label>
            </div>
            <div className="modal-actions"><button type="button" onClick={() => setFormOpen(false)}>CLOSE</button><button type="submit">CREATE</button></div>
          </form>
        </div>
      )}
    </section>
  );
}

export function RescuePanel({
  incidents,
  token,
  allowUnauthenticated,
  onChanged,
}: {
  incidents: Incident[];
  token: string | null;
  allowUnauthenticated: boolean;
  onChanged: () => void;
}) {
  const [error, setError] = React.useState("");
  const canOperate = Boolean(token) || allowUnauthenticated;

  async function action(id: string, action: "verify" | "reject") {
    if (!canOperate) {
      setError("Operator authentication is required in hardware mode.");
      return;
    }
    try {
      await apiPost<Incident>(`/api/v1/incidents/${encodeURIComponent(id)}/${action}`, token);
      setError("");
      onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Incident action failed.");
    }
  }

  return (
    <DataTable
      title="SEARCH & RESCUE"
      error={error}
      columns={["INCIDENT", "TYPE", "STATUS", "PRIORITY", "CONFIDENCE", "LOCATION", "ACTION"]}
      rows={incidents.map((incident) => [
        <b key="id">{incident.incident_id}</b>,
        incident.incident_type,
        incident.status,
        incident.priority,
        `${(incident.confidence * 100).toFixed(0)}%`,
        incident.latitude === null || incident.longitude === null
          ? "SIMULATION POSITION / GPS UNAVAILABLE"
          : `${incident.latitude.toFixed(5)}, ${incident.longitude.toFixed(5)}`,
        <span className="row-actions" key="actions">
          <button disabled={!canOperate || incident.status === "confirmed"} onClick={() => void action(incident.incident_id, "verify")}>CONFIRM</button>
          <button disabled={!canOperate || incident.status === "rejected"} onClick={() => void action(incident.incident_id, "reject")}>REJECT</button>
        </span>,
      ])}
    />
  );
}

export function RecoveryPanel({ data }: { data: RecoveryData | undefined }) {
  const events = data?.events ?? [];
  return (
    <section className="operations-view">
      <div className="operations-title">RECOVERY & SAFETY</div>
      {events.length === 0 ? (
        <div className="operations-empty">NO RECOVERY EVENTS RECORDED</div>
      ) : (
        <div className="timeline">
          {events.slice(-30).reverse().map((event, index) => (
            <article key={String(event.event_id ?? index)}>
              <time>{String(event.timestamp ?? event.simulation_time ?? "")}</time>
              <b>{String(event.event_type ?? "RECOVERY EVENT")}</b>
              <p>{String(event.message ?? "")}</p>
              {String(event.drone_id ?? "") && <small>{displayDroneName(String(event.drone_id))}</small>}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

export function AlertPanel({
  alerts,
  token,
  allowUnauthenticated,
  onChanged,
}: {
  alerts: Alert[];
  token: string | null;
  allowUnauthenticated: boolean;
  onChanged: () => void;
}) {
  const [error, setError] = React.useState("");
  const canOperate = Boolean(token) || allowUnauthenticated;

  async function acknowledge(alertId: string) {
    if (!canOperate) {
      setError("Operator authentication is required in hardware mode.");
      return;
    }
    try {
      await apiPost(`/api/v1/alerts/${encodeURIComponent(alertId)}/acknowledge`, token);
      setError("");
      onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Alert acknowledgement failed.");
    }
  }
  return (
    <DataTable
      title="ALERT CENTER"
      error={error}
      columns={["ALERT", "SEVERITY", "CATEGORY", "DESCRIPTION", "STATUS", "ACTION"]}
      rows={alerts.map((alert) => [
        alert.alert_id,
        alert.severity.toUpperCase(),
        alert.category,
        alert.description,
        alert.acknowledged ? "ACKNOWLEDGED" : "ACTIVE",
        <button key="ack" disabled={!canOperate || alert.acknowledged} onClick={() => void acknowledge(alert.alert_id)}>ACKNOWLEDGE</button>,
      ])}
    />
  );
}

export function AnalyticsPanel({ data }: { data: AnalyticsData | undefined }) {
  const analytics = data ?? {};
  const entries = Object.entries(analytics).filter(([, value]) => typeof value !== "object");
  return (
    <section className="operations-view">
      <div className="operations-title">OPERATIONAL ANALYTICS</div>
      <div className="analytics-grid">
        {entries.length === 0 ? (
          <div className="operations-empty">NO ANALYTICS AVAILABLE</div>
        ) : entries.map(([key, value]) => (
          <article key={key}><span>{key.replaceAll("_", " ").toUpperCase()}</span><b>{String(value)}</b></article>
        ))}
      </div>
    </section>
  );
}
