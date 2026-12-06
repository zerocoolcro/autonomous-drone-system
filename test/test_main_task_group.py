
import asyncio


async def simulated_monitor(name, failure_after=None):
    try:
        print(f"{name}: nadzor pokrenut.")

        if failure_after is None:
            while True:
                await asyncio.sleep(1)

        await asyncio.sleep(failure_after)

        raise RuntimeError(
            f"Simulirana greska u zadatku {name}."
        )

    except asyncio.CancelledError:
        print(f"{name}: automatski otkazan.")
        raise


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


async def test_main_task_group():

    print("\nPokrecem simulaciju glavnog sustava...\n")

    try:
        async with asyncio.TaskGroup() as task_group:

            task_group.create_task(
                simulated_monitor("Velocity"),
                name="monitor_velocity"
            )

            task_group.create_task(
                simulated_monitor("Attitude"),
                name="monitor_attitude"
            )

            task_group.create_task(
                simulated_monitor("Battery"),
                name="monitor_battery"
            )

            task_group.create_task(
                simulated_monitor("Health"),
                name="monitor_health"
            )

            task_group.create_task(
                simulated_monitor(
                    "Flight Controller",
                    failure_after=2
                ),
                name="monitor_flight_state"
            )

            task_group.create_task(
                simulated_monitor("Dashboard"),
                name="display_dashboard"
            )

    except* Exception as errors:

        print("\nGREŠKA U GLAVNOM SUSTAVU:")

        for error in errors.exceptions:
            print_exception(error)

    print("\nSimulacija glavnog sustava završena.")


if __name__ == "__main__":
    asyncio.run(test_main_task_group())
