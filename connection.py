
import asyncio

from mavsdk.asyncio import Mavsdk, Configuration, ComponentType


async def connect_to_px4():

    configuration = Configuration.create_with_component_type(
        ComponentType.GROUND_STATION
    )

    mavsdk = Mavsdk(configuration)

    print("Povezivanje s PX4-om...")

    connection_handle = await mavsdk.add_any_connection(
        "udpin://0.0.0.0:14540"
    )

    max_attempts = 3

    for attempt in range(1, max_attempts + 1):

        print(
            f"Tražim PX4 autopilot "
            f"(pokušaj {attempt}/{max_attempts})..."
        )

        drone = await mavsdk.first_autopilot(10.0)

        if drone is not None:
            print("PX4 je uspješno povezan!")
            return mavsdk, drone, connection_handle

        print("PX4 nije pronađen.")

        if attempt < max_attempts:
            print("Ponovni pokušaj za 3 sekunde...")
            await asyncio.sleep(3)

    print("Povezivanje s PX4-om nije uspjelo.")

    return mavsdk, None, connection_handle
