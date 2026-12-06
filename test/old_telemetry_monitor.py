import asyncio

from mavsdk.asyncio import Mavsdk, Configuration, ComponentType
from mavsdk.asyncio.plugins.telemetry import TelemetryAsync


async def main():

    # 1. Konfiguracija MAVSDK-a
    configuration = Configuration.create_with_component_type(
        ComponentType.GROUND_STATION
    )

    mavsdk = Mavsdk(configuration)

    # 2. Povezivanje s PX4 SITL-om
    print("Povezivanje s PX4-om...")

    await mavsdk.add_any_connection(
        "udpin://0.0.0.0:14540"
    )

    print("Čekam PX4 autopilot...")

    drone = await mavsdk.first_autopilot(10.0)

    if drone is None:
        print("PX4 nije pronađen.")
        return

    print("PX4 je povezan!")

    # 3. Inicijalizacija telemetrije
    telemetry = TelemetryAsync(drone)

    print("Pokrećem nadzor sustava...\n")

    # 4. Praćenje brzine
    async def read_velocity():

        async for velocity in telemetry.subscribe_velocity_ned():

            print(
                f"Brzina: "
                f"N={velocity.north_m_s:.2f} m/s | "
                f"E={velocity.east_m_s:.2f} m/s | "
                f"D={velocity.down_m_s:.2f} m/s"
            )

    # 5. Praćenje orijentacije
    async def read_attitude():

        async for attitude in telemetry.subscribe_attitude_euler():

            print(
                f"Orijentacija: "
                f"Roll={attitude.roll_deg:.2f}° | "
                f"Pitch={attitude.pitch_deg:.2f}° | "
                f"Yaw={attitude.yaw_deg:.2f}°"
            )

    # 6. Praćenje baterije
    async def read_battery():

        async for battery in telemetry.subscribe_battery():

            print(
                f"Baterija: "
                f"{battery.remaining_percent:.1f}% | "
                f"Napon: {battery.voltage_v:.2f} V"
            )

    # 7. Praćenje zdravlja sustava
    async def read_health():

        async for health in telemetry.subscribe_health():

            print("\n========== HEALTH MONITOR ==========")

            print(
                f"Gyroscope calibration: "
                f"{'OK' if health.is_gyrometer_calibration_ok else 'NOT OK'}"
            )

            print(
                f"Accelerometer calibration: "
                f"{'OK' if health.is_accelerometer_calibration_ok else 'NOT OK'}"
            )

            print(
                f"Magnetometer calibration: "
                f"{'OK' if health.is_magnetometer_calibration_ok else 'NOT OK'}"
            )

            print(
                f"Local position: "
                f"{'OK' if health.is_local_position_ok else 'NOT OK'}"
            )

            print(
                f"Global position: "
                f"{'OK' if health.is_global_position_ok else 'NOT OK'}"
            )

            print(
                f"Home position: "
                f"{'OK' if health.is_home_position_ok else 'NOT OK'}"
            )

            print(
                f"System armable: "
                f"{'YES' if health.is_armable else 'NO'}"
            )

            print("====================================\n")

    # 8. Istodobno pokretanje svih telemetrijskih tokova
    await asyncio.gather(
        read_velocity(),
        read_attitude(),
        read_battery(),
        read_health()
    )


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nTelemetry Monitor zaustavljen.")
