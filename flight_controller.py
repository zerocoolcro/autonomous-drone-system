
import asyncio
import time
from dataclasses import dataclass
from mavsdk.asyncio.plugins.telemetry import TelemetryAsync


@dataclass
class FlightControllerState:
    flight_mode: str = "UNKNOWN"
    armed: bool | None = None
    in_air: bool | None = None

    last_flight_mode_update: float | None = None
    last_armed_update: float | None = None
    last_in_air_update: float | None = None


class FlightController:

    def __init__(self, drone):
        self.drone = drone
        self.telemetry = TelemetryAsync(drone)

    async def monitor_flight_mode(self, state: FlightControllerState):
        async for flight_mode in self.telemetry.subscribe_flight_mode():
            state.flight_mode = getattr(
                flight_mode,
                "name",
                str(flight_mode)
            )

            state.last_flight_mode_update = time.monotonic()

    async def monitor_armed(self, state: FlightControllerState):
        async for armed in self.telemetry.subscribe_armed():
            state.armed = armed
            state.last_armed_update = time.monotonic()

    async def monitor_in_air(self, state: FlightControllerState):
        async for in_air in self.telemetry.subscribe_in_air():
            state.in_air = in_air
            state.last_in_air_update = time.monotonic()

    async def _monitor_or_fail(self, monitor, state, monitor_name):
        await monitor(state)

        raise RuntimeError(
            f"{monitor_name} telemetry stream ended unexpectedly."
        )

    async def monitor_state(self, state: FlightControllerState):

        async with asyncio.TaskGroup() as task_group:

            task_group.create_task(
                self._monitor_or_fail(
                    self.monitor_flight_mode,
                    state,
                    "Flight mode"
                ),
                name="monitor_flight_mode"
            )

            task_group.create_task(
                self._monitor_or_fail(
                    self.monitor_armed,
                    state,
                    "Armed"
                ),
                name="monitor_armed"
            )

            task_group.create_task(
                self._monitor_or_fail(
                    self.monitor_in_air,
                    state,
                    "In air"
                ),
                name="monitor_in_air"
            )
