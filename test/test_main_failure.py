
import asyncio
import main as app


# Spremamo originalnu funkciju prije privremene zamjene.
original_monitor_battery = app.monitor_battery


async def failing_battery_monitor(telemetry, state):

    # Pokrećemo stvarni baterijski nadzor.
    battery_task = asyncio.create_task(
        original_monitor_battery(telemetry, state)
    )

    try:
        print(
            "\nTEST: Čekam prvu baterijsku telemetriju..."
        )

        # Čekamo da stvarni monitor primi prve podatke.
        for _ in range(100):

            if state.last_battery_update is not None:

                print(
                    "\nTEST: Baterijska telemetrija primljena."
                )

                print(
                    "TEST: Izazivam kontroliranu RuntimeError pogrešku."
                )

                raise RuntimeError(
                    "TEST: Namjerno izazvan prekid baterijskog nadzora."
                )

            await asyncio.sleep(0.1)

        raise RuntimeError(
            "TEST: Baterijska telemetrija nije primljena."
        )

    finally:

        # Čistimo stvarni baterijski monitor.
        if not battery_task.done():
            battery_task.cancel()

        await asyncio.gather(
            battery_task,
            return_exceptions=True
        )


async def test_main_failure():

    # Privremeno zamjenjujemo funkciju koju main.py koristi.
    app.monitor_battery = failing_battery_monitor

    print("\nPOKREĆEM TEST STVARNOG MAIN.PY...\n")

    await app.main()


if __name__ == "__main__":
    asyncio.run(test_main_failure())
