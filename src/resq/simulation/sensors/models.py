"""Data models for simulated ResQ drone sensors."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from resq.simulation.drones.state import Vector3D


class SensorStatus(StrEnum):
    OPERATIONAL = "operational"
    DEGRADED = "degraded"
    OFFLINE = "offline"


class GPSReading(BaseModel):
    model_config = ConfigDict(frozen=True)

    latitude: float
    longitude: float
    altitude_m: float
    status: SensorStatus = SensorStatus.OPERATIONAL


class IMUReading(BaseModel):
    model_config = ConfigDict(frozen=True)

    acceleration: Vector3D
    angular_velocity: Vector3D
    status: SensorStatus = SensorStatus.OPERATIONAL


class AltitudeReading(BaseModel):
    model_config = ConfigDict(frozen=True)

    altitude_m: float = Field(ge=0)
    status: SensorStatus = SensorStatus.OPERATIONAL


class BatteryReading(BaseModel):
    model_config = ConfigDict(frozen=True)

    battery_percent: float = Field(ge=0, le=100)
    status: SensorStatus = SensorStatus.OPERATIONAL


class SensorTelemetry(BaseModel):
    model_config = ConfigDict(frozen=True)

    drone_id: str
    simulation_time: float = Field(ge=0)
    gps: GPSReading
    imu: IMUReading
    altitude: AltitudeReading
    battery: BatteryReading
