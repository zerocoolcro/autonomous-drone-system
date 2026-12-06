
import asyncio

from connection import connect_to_px4
from flight_controller import (
    FlightController,
    FlightControllerState
)


def format_status(value):

    if value is None:
        return "WAITING"

    return "YES" if value else "NO"


async def display_status(state: FlightControllerState):

    while True:

        print("\033[2J\033[H", end="")

        print("========== FLIGHT CONTROLLER ==========")
        print()
        print("PX4 COMMUNICATION MONITOR")
        print("---------------------------------------")

        print(f"Flight mode: {state.flight_mode}")
        print(f"Armed:       {format_status(state.armed)}")
        print(f"In air:      {format_status(state.in_air)}")

        print("---------------------------------------")

        await asyncio.sleep(1)



async def main():

    mavsdk, drone = await connect_to_px4()

    if drone is None:
        print("Flight Controller nije pronađen.")
        return

    print("Flight Controller pronađen!")

    controller = FlightController(drone)

    state = FlightControllerState()

    print("Pokrećem praćenje stanja PX4-a...")

    await asyncio.gather(
        controller.monitor_state(state),
        display_status(state)
    )


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nCommunication Monitor zaustavljen.")
