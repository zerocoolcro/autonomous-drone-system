import asyncio


async def test_monitor(name, failure_after):
    try:
        print(f"{name}: zadatak pokrenut.")

        await asyncio.sleep(failure_after)

        if name == "Armed":
            raise RuntimeError(
                "Simulirana greska u Armed monitoru."
            )

        print(f"{name}: zadatak zavrsio.")

    except asyncio.CancelledError:
        print(f"{name}: zadatak automatski otkazan.")
        raise


async def test_task_failure():
    try:
        async with asyncio.TaskGroup() as task_group:

            task_group.create_task(
                test_monitor("Flight mode", 10),
                name="test_flight_mode"
            )

            task_group.create_task(
                test_monitor("Armed", 2),
                name="test_armed"
            )

            task_group.create_task(
                test_monitor("In air", 10),
                name="test_in_air"
            )

    except* RuntimeError as errors:
        print("\nTaskGroup je prepoznao pogrešku:")

        for error in errors.exceptions:
            print(f"- {error}")


if __name__ == "__main__":
    asyncio.run(test_task_failure())
