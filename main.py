
import sys
import time
import asyncio
from datetime import datetime
from mavsdk.asyncio.plugins.telemetry import TelemetryAsync

from connection import connect_to_px4

from telemetry import (
    TelemetryState,
    monitor_velocity,
    monitor_attitude,
    monitor_battery,
    monitor_health,
)

from flight_controller import (
    FlightController,
    FlightControllerState,
)

from safety_monitor import SafetyMonitor


def format_value(value, suffix=""):
    if value is None:
        return "N/A"

    return f"{value:.2f}{suffix}"


def format_status(value):
    if value is None:
        return "WAITING"

    return "OK" if value else "NOT OK"


def format_freshness(last_update, timeout=5.0):
    if last_update is None:
        return "WAITING"

    age = time.monotonic() - last_update

    if age > timeout:
        return f"STALE ({age:.1f}s)"

    return f"FRESH ({age:.1f}s)"


def format_yes_no(value):
    if value is None:
        return "WAITING"

    return "YES" if value else "NO"


async def display_dashboard(
    state: TelemetryState,
    flight_state: FlightControllerState,
    safety_monitor: SafetyMonitor
):
    while True:
        timestamp = datetime.now().strftime("%H:%M:%S")

        safety_status = safety_monitor.evaluate(
            state,
            flight_state
        )

        safety_messages = "\n".join(
            f"- {message}"
            for message in safety_status.messages
        )

        dashboard = f"""
========== AUTONOMOUS DRONE SYSTEM ==========

PX4 SITL | MAVSDK | TELEMETRY MONITOR

Last update: {timestamp}

---------------- FLIGHT STATUS ----------------

Flight mode: {flight_state.flight_mode}
Armed:       {format_yes_no(flight_state.armed)}
In air:      {format_yes_no(flight_state.in_air)}

---------------- SAFETY MONITOR ----------------

Assessment: {safety_status.level}

{safety_messages}

---------------- DATA FRESHNESS ----------------

Velocity:   {format_freshness(state.last_velocity_update)}
Attitude:   {format_freshness(state.last_attitude_update)}
Battery:    {format_freshness(state.last_battery_update)}
Health:     {format_freshness(state.last_health_update, 10.0)}

Flight mode: {format_freshness(flight_state.last_flight_mode_update)}
Armed:       {format_freshness(flight_state.last_armed_update)}
In air:      {format_freshness(flight_state.last_in_air_update)}

---------------- FLIGHT DATA ----------------

Velocity NED:
North: {format_value(state.north, " m/s")}
East:  {format_value(state.east, " m/s")}
Down:  {format_value(state.down, " m/s")}

Attitude:
Roll:  {format_value(state.roll, " deg")}
Pitch: {format_value(state.pitch, " deg")}
Yaw:   {format_value(state.yaw, " deg")}

Battery:
Remaining: {format_value(state.battery_percent, "%")}
Voltage:   {format_value(state.battery_voltage, " V")}

---------------- SYSTEM HEALTH ---------------

Gyroscope:     {format_status(state.gyroscope_ok)}
Accelerometer: {format_status(state.accelerometer_ok)}
Magnetometer:  {format_status(state.magnetometer_ok)}

Local position:  {format_status(state.local_position_ok)}
Global position: {format_status(state.global_position_ok)}
Home position:   {format_status(state.home_position_ok)}

System armable:  {format_status(state.is_armable)}

==============================================
"""

        print("\033[2J\033[H", end="")
        print(dashboard, flush=True)

        await asyncio.sleep(1)


async def run_required_task(name, monitor_function, *args):
    await monitor_function(*args)

    raise RuntimeError(
        f"Nadzorni zadatak '{name}' završio je neočekivano."
    )


def print_exception(error, indent=0):
    prefix = " " * indent

    if isinstance(error, BaseExceptionGroup):
        print(f"{prefix}{type(error).__name__}:")

        for nested_error in error.exceptions:
            print_exception(nested_error, indent + 2)

    else:
        print(
            f"{prefix}{type(error).__name__}: {error}"
        )


async def main():

    # 1. Povezivanje s PX4 autopilotom
    mavsdk, drone, connection_handle = await connect_to_px4()

    if drone is None:
        if mavsdk is not None and connection_handle is not None:
            await mavsdk.remove_connection(connection_handle)
        raise RuntimeError(
            "Pokretanje sustava nije uspjelo: PX4 autopilot nije pronađen."
        )

    try:

        # 2. Inicijalizacija telemetrije
        telemetry = TelemetryAsync(drone)

        # 3. Zajedničko stanje telemetrije
        state = TelemetryState()

        # 4. Inicijalizacija nadzora leta
        flight_controller = FlightController(drone)

        # 5. Zajedničko stanje leta
        flight_state = FlightControllerState()

        # 6. Sigurnosni nadzor
        safety_monitor = SafetyMonitor()

        print("\nPokrećem Autonomous Drone System...\n")

        try:
            async with asyncio.TaskGroup() as task_group:

                task_group.create_task(
                    run_required_task(
                        "Velocity",
                        monitor_velocity,
                        telemetry,
                        state
                    ),
                    name="monitor_velocity"
                )

                task_group.create_task(
                    run_required_task(
                        "Attitude",
                        monitor_attitude,
                        telemetry,
                        state
                    ),
                    name="monitor_attitude"
                )

                task_group.create_task(
                    run_required_task(
                        "Battery",
                        monitor_battery,
                        telemetry,
                        state
                    ),
                    name="monitor_battery"
                )

                task_group.create_task(
                    run_required_task(
                        "Health",
                        monitor_health,
                        telemetry,
                        state
                    ),
                    name="monitor_health"
                )

                task_group.create_task(
                    run_required_task(
                        "Flight Controller",
                        flight_controller.monitor_state,
                        flight_state
                    ),
                    name="monitor_flight_state"
                )

                task_group.create_task(
                    run_required_task(
                        "Dashboard",
                        display_dashboard,
                        state,
                        flight_state,
                        safety_monitor
                    ),
                    name="display_dashboard"
                )

        except* Exception as errors:

            print("\nGREŠKA U AUTONOMOUS DRONE SYSTEM:")

            for error in errors.exceptions:
                print_exception(error)

            # Prosljeđujemo grešku dalje.
            raise

    finally:

        print("\nAutonomous Drone System se zaustavlja.")

        print("Uklanjam MAVSDK komunikacijsku vezu...")

        # Provjeravamo postoji li već aktivna greška.
        active_error = sys.exception()

        try:
            await mavsdk.remove_connection(connection_handle)

        except Exception as cleanup_error:

            print("\nGREŠKA TIJEKOM UKLANJANJA MAVSDK VEZE:")
            print_exception(cleanup_error)

            # Ako nije postojala prethodna greška,
            # prosljeđujemo grešku čišćenja.
            if active_error is None:
                raise

        else:
            print("MAVSDK komunikacijska veza je uklonjena.")

        print("Nadzorni zadaci su završeni.")



if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nAutonomous Drone System zaustavljen.")
