export type Drone = {
  drone_id: string;
  status: string;
  availability: string;
  battery_percent: number;
  altitude_m: number;
  speed_mps: number;
  position: {
    x: number;
    y: number;
    z: number;
    gps_available: boolean;
  };
  connected: boolean;
  current_mission_id: string | null;
  last_telemetry_time: number | null;
};

export type Mission = {
  mission_id: string;
  description: string;
  target: { x: number; y: number; z: number };
  priority: number;
  status: string;
  assigned_drone_id: string | null;
  navigation_path: unknown;
  land_on_completion?: boolean;
  landing_altitude_m?: number;
};

export type SimulationStatus = {
  operating_mode: string;
  integration_mode: string;
  engine_connected: boolean;
  simulation_status: string;
  simulation_time: number;
  tick_count: number;
  ros2_connected: boolean;
  px4_connected: boolean;
  gazebo_connected: boolean;
  registered_drones: number;
  weather: WeatherState | null;
  disclaimer: string;
};

export type WeatherState = {
  condition: "clear" | "cloudy" | "rain" | "heavy_rain" | "fog" | "storm";
  wind_speed_mps: number;
  wind_direction_deg: number;
  visibility_m: number;
  rainfall_mm_per_hour: number;
};

export type Alert = {
  alert_id: string;
  category: string;
  severity: string;
  description: string;
  acknowledged: boolean;
  timestamp: string;
};

export type Incident = {
  incident_id: string;
  incident_type: string;
  status: string;
  priority: string;
  confidence: number;
  latitude: number | null;
  longitude: number | null;
  source_drone_ids: string[];
  observation_ids: string[];
};

export type RecoveryData = {
  events: Array<Record<string, unknown>>;
  statistics: Record<string, unknown>;
};

export type AnalyticsData = Record<string, unknown>;

export type CameraStatus = {
  drone_id: string;
  available: boolean;
  stream_url: string | null;
  source_type: string | null;
  message?: string;
};
