
import subprocess
import sys
import textwrap
from pathlib import Path


# Python kod koji će se izvršiti u zasebnom procesu.
CHILD_SCRIPT = textwrap.dedent("""
    import asyncio
    import main as app

    # Spremamo originalni baterijski monitor.
    original_monitor_battery = app.monitor_battery


    async def failing_battery_monitor(telemetry, state):

        # Pokrećemo stvarni baterijski monitor.
        battery_task = asyncio.create_task(
            original_monitor_battery(telemetry, state)
        )

        try:
            print(
                "\\\\nTEST: Čekam prvu baterijsku telemetriju...",
                flush=True
            )

            # Čekamo da stignu stvarni podaci o bateriji.
            for _ in range(100):

                if state.last_battery_update is not None:

                    print(
                        "\\\\nTEST: Baterijska telemetrija primljena.",
                        flush=True
                    )

                    print(
                        "TEST: Izazivam kontroliranu RuntimeError pogrešku.",
                        flush=True
                    )

                    raise RuntimeError(
                        "TEST: Namjerno izazvan prekid baterijskog nadzora."
                    )

                await asyncio.sleep(0.1)

            raise RuntimeError(
                "TEST: Baterijska telemetrija nije primljena."
            )

        finally:

            # Uklanjamo stvarni baterijski monitor.
            if not battery_task.done():
                battery_task.cancel()

            await asyncio.gather(
                battery_task,
                return_exceptions=True
            )


    # Privremeno zamjenjujemo baterijski monitor.
    app.monitor_battery = failing_battery_monitor

    print("\\\\nTEST: Pokrećem stvarni main.py...", flush=True)

    # Greška iz main.py mora završiti kao neuspjeh procesa.
    asyncio.run(app.main())
""")


def test_main_failure_exit_code():

    # Određujemo korijenski direktorij projekta.
    project_root = Path(__file__).resolve().parents[1]

    print("\\nPOKREĆEM TEST IZLAZNOG STATUSA MAIN.PY...\\n")

    # Pokrećemo zaseban Python proces.
    result = subprocess.run(
        [
            sys.executable,
            "-u",
            "-c",
            CHILD_SCRIPT
        ],
        cwd=project_root,
        capture_output=True,
        text=True,
        timeout=60
    )

    # Spajamo standardni izlaz i izlaz za greške.
    output = result.stdout + result.stderr

    print(output)

    # Provjeravamo je li PX4 stvarno pronađen.
    assert "PX4 je uspješno povezan!" in output, (
        "PX4 veza nije uspješno uspostavljena."
    )

    # Provjeravamo je li test namjerno izazvao grešku.
    assert "Namjerno izazvan prekid baterijskog nadzora." in output, (
        "Očekivana testna greška nije pronađena."
    )

    # Provjeravamo je li main.py prijavio grešku.
    assert "GREŠKA U AUTONOMOUS DRONE SYSTEM" in output, (
        "main.py nije prijavio grešku."
    )

    # Provjeravamo je li MAVSDK veza uklonjena.
    assert "MAVSDK komunikacijska veza je uklonjena." in output, (
        "MAVSDK komunikacijska veza nije potvrđeno uklonjena."
    )

    # Provjeravamo je li proces završio neuspješno.
    assert result.returncode != 0, (
        f"Proces je završio s neočekivanim statusom "
        f"{result.returncode}."
    )

    print("\\nUSPJEH: Sve provjere su prošle.")
    print(f"Potvrđeni izlazni status: {result.returncode}")


if __name__ == "__main__":
    test_main_failure_exit_code()
