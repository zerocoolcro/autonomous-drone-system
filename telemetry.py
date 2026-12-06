
import time
from dataclasses import dataclass
from mavsdk.asyncio.plugins.telemetry import TelemetryAsync


@dataclass
class TelemetryState:
    # Velocity
    north: float | None = None
    east: float | None = None
    down: float | None = None

    # Attitude
    roll: float | None = None
    pitch: float | None = None
    yaw: float | None = None

    # Battery
    battery_percent: float | None = None
    battery_voltage: float | None = None

    # Health
    gyroscope_ok: bool | None = None
    accelerometer_ok: bool | None = None
    magnetometer_ok: bool | None = None
    local_position_ok: bool | None = None
    global_position_ok: bool | None = None
    home_position_ok: bool | None = None
    is_armable: bool | None = None

    # Time of last update
    last_velocity_update: float | None = None
    last_attitude_update: float | None = None
    last_battery_update: float | None = None
    last_health_update: float | None = None


async def monitor_velocity(telemetry: TelemetryAsync, state: TelemetryState):

    async for velocity in telemetry.subscribe_velocity_ned():

        state.north = velocity.north_m_s
        state.east = velocity.east_m_s
        state.down = velocity.down_m_s

        state.last_velocity_update = time.monotonic()


async def monitor_attitude(telemetry: TelemetryAsync, state: TelemetryState):

    async for attitude in telemetry.subscribe_attitude_euler():

        state.roll = attitude.roll_deg
        state.pitch = attitude.pitch_deg
        state.yaw = attitude.yaw_deg

        state.last_attitude_update = time.monotonic()


async def monitor_battery(telemetry: TelemetryAsync, state: TelemetryState):

    async for battery in telemetry.subscribe_battery():

        state.battery_percent = battery.remaining_percent
        state.battery_voltage = battery.voltage_v

        state.last_battery_update = time.monotonic()

async def monitor_health(telemetry: TelemetryAsync, state: TelemetryState):

    async for health in telemetry.subscribe_health():

        state.gyroscope_ok = health.is_gyrometer_calibration_ok
        state.accelerometer_ok = health.is_accelerometer_calibration_ok
        state.magnetometer_ok = health.is_magnetometer_calibration_ok

        state.local_position_ok = health.is_local_position_ok
        state.global_position_ok = health.is_global_position_ok
        state.home_position_ok = health.is_home_position_ok

        state.is_armable = health.is_armable

        state.last_health_update = time.monotonic()
