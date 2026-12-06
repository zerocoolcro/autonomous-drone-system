
import time
from types import SimpleNamespace

from safety_monitor import SafetyMonitor


def create_test_state():
    now = time.monotonic()

    # Simulirani podaci telemetrije
    telemetry = SimpleNamespace(
        last_velocity_update=now,
        last_attitude_update=now,
        last_battery_update=now,
        last_health_update=now,

        north=0.0,
        east=0.0,
        down=0.0,

        battery_percent=100.0,

        gyroscope_ok=True,
        accelerometer_ok=True,
        magnetometer_ok=True,
        local_position_ok=True,
        global_position_ok=True,
        home_position_ok=True,

        is_armable=True,
    )

    # Simulirano stanje autopilota
    flight_state = SimpleNamespace(
        last_flight_mode_update=now,
        last_armed_update=now,
        last_in_air_update=now,

        flight_mode="HOLD",
        armed=False,
        in_air=False,
    )

    return telemetry, flight_state


def run_test(test_name, telemetry, flight_state, expected_level,  monitor=None,):
    if monitor is None:
        monitor = SafetyMonitor()

    result = monitor.evaluate(telemetry, flight_state)

    print(f"\nTEST: {test_name}")
    print(f"Expected: {expected_level}")
    print(f"Actual:   {result.level}")

    for message in result.messages:
        print(f"- {message}")

    assert result.level == expected_level, (
        f"Test failed: expected {expected_level}, "
        f"got {result.level}"
    )

    print("RESULT: PASS")


def main():
    # TEST 1: Normalno stanje
    telemetry, flight_state = create_test_state()

    run_test(
        "Normal state",
        telemetry,
        flight_state,
        "OK",
    )

    # TEST 2: Kritično niska baterija
    telemetry, flight_state = create_test_state()
    telemetry.battery_percent = 8.0

    run_test(
        "Critical battery",
        telemetry,
        flight_state,
        "CRITICAL",
    )

    # TEST 3: Zastarjela telemetrija brzine
    telemetry, flight_state = create_test_state()
    telemetry.last_velocity_update = time.monotonic() - 10

    run_test(
        "Stale velocity data",
        telemetry,
        flight_state,
        "WARNING",
    )

    # TEST 4: Greška gyroscope senzora
    telemetry, flight_state = create_test_state()
    telemetry.gyroscope_ok = False

    run_test(
        "Gyroscope health failure",
        telemetry,
        flight_state,
        "WARNING",
    )


    # TEST 5: Kritična baterija + dodatne greške
    telemetry, flight_state = create_test_state()

    telemetry.battery_percent = 8.0
    telemetry.gyroscope_ok = False
    telemetry.last_velocity_update = time.monotonic() - 10

    run_test(
        "Critical battery with additional warnings",
        telemetry,
        flight_state,
        "CRITICAL",
    )

    # TEST 6: Nekonzistentno stanje leta
    telemetry, flight_state = create_test_state()

    flight_state.armed = False
    flight_state.in_air = True

    run_test(
        "Flight state inconsistency",
        telemetry,
        flight_state,
        "WARNING",
    )

    # TEST 7: Dron lebdi u HOLD modu
    telemetry, flight_state = create_test_state()

    flight_state.flight_mode = "HOLD"
    flight_state.in_air = True
    flight_state.armed = True

    telemetry.north = 0.0
    telemetry.east = 0.0
    telemetry.down = 0.0

    run_test(
        "Hovering in HOLD mode",
        telemetry,
        flight_state,
        "OK",
    )


    # TEST 8: Kratkotrajno prekoračenje brzine
    telemetry, flight_state = create_test_state()

    flight_state.flight_mode = "HOLD"
    flight_state.armed = True
    flight_state.in_air = True

    telemetry.north = 3.0
    telemetry.east = 0.0
    telemetry.down = 0.0

    monitor = SafetyMonitor()

    run_test(
        "High speed begins - timer starts",
        telemetry,
        flight_state,
        "OK",
        monitor=monitor,
    )

    # TEST 9: Brzina se vraća ispod praga.
    # Brojač mora biti resetiran.
    telemetry.north = 0.0

    run_test(
        "Speed returns below threshold",
        telemetry,
        flight_state,
        "OK",
        monitor=monitor,
    )

    # Ponovno povećavamo brzinu.
    # To mora pokrenuti novi vremenski brojač.
    telemetry.north = 3.0

    run_test(
        "High speed starts a new timer",
        telemetry,
        flight_state,
        "OK",
        monitor=monitor,
    )

    # TEST 10: Prekoračenje traje dulje od dopuštenog vremena.
    time.sleep(monitor.hold_motion_duration + 0.1)

    run_test(
        "Persistent movement in HOLD mode",
        telemetry,
        flight_state,
        "WARNING",
        monitor=monitor,
    )


    # Test 12: Velocity spike detection

    telemetry, flight_state = create_test_state()
    monitor = SafetyMonitor()

    # Prvi uzorak: normalna brzina.
    telemetry.north = 0.2
    telemetry.east = 0.0
    telemetry.down = 0.0

    run_test(
        "Velocity spike - initial sample",
         telemetry,
         flight_state,
         "OK",
         monitor,
    )

    # Drugi uzorak: nagli skok brzine.
    telemetry.north = 8.0
    telemetry.last_velocity_update = time.monotonic()

    run_test(
        "Velocity spike detected",
         telemetry,
         flight_state,
         "WARNING",
         monitor,
    )


    # TEST 13: Izračun ubrzanja - 8 m/s²

    telemetry, flight_state = create_test_state()
    monitor = SafetyMonitor()

    base_time = time.monotonic() - 3.0

    # Prvi uzorak: 2 m/s.
    telemetry.north = 2.0
    telemetry.last_velocity_update = base_time

    monitor.evaluate(telemetry, flight_state)

    # Drugi uzorak: 6 m/s nakon 0.5 sekundi.
    telemetry.north = 6.0
    telemetry.last_velocity_update = base_time + 0.5

    result = monitor.evaluate(telemetry, flight_state)

    print("\nTEST: Acceleration calculation - 8 m/s²")
    print(f"Expected: 8.00 m/s²")
    print(f"Actual:   {monitor.last_acceleration:.2f} m/s²")

    assert abs(monitor.last_acceleration - 8.0) < 0.01
    print("RESULT: PASS")


    # TEST 14: Izračun ubrzanja - 2 m/s²

    telemetry, flight_state = create_test_state()
    monitor = SafetyMonitor()

    base_time = time.monotonic() - 3.0

    # Prvi uzorak: 2 m/s.
    telemetry.north = 2.0
    telemetry.last_velocity_update = base_time

    monitor.evaluate(telemetry, flight_state)

    # Drugi uzorak: 6 m/s nakon 2 sekunde.
    telemetry.north = 6.0
    telemetry.last_velocity_update = base_time + 2.0

    result = monitor.evaluate(telemetry, flight_state)

    print("\nTEST: Acceleration calculation - 2 m/s²")
    print(f"Expected: 2.00 m/s²")
    print(f"Actual:   {monitor.last_acceleration:.2f} m/s²")

    assert abs(monitor.last_acceleration - 2.0) < 0.01
    print("RESULT: PASS")


    # TEST 15: Prevelik vremenski razmak između uzoraka

    telemetry, flight_state = create_test_state()
    monitor = SafetyMonitor()

    # Namjerno smanjujemo dopušteni interval
    # kako bismo mogli testirati bez čekanja.
    monitor.max_velocity_sample_interval = 0.5

    base_time = time.monotonic() - 3.0

    # Prvi uzorak.
    telemetry.north = 2.0
    telemetry.last_velocity_update = base_time

    monitor.evaluate(telemetry, flight_state)

    # Drugi uzorak dolazi nakon 1 sekunde.
    telemetry.north = 6.0
    telemetry.last_velocity_update = base_time + 1.0

    result = monitor.evaluate(telemetry, flight_state)

    print("\nTEST: Velocity sample gap too large")
    print("Expected: WARNING")
    print(f"Actual:   {result.level}")

    assert result.level == "WARNING"
    assert monitor.last_acceleration is None

    # Provjeravamo je li novi uzorak postao nova referenca.
    assert monitor.previous_velocity == (6.0, 0.0, 0.0)

    print("RESULT: PASS")

    print("\nAll tests passed!")


if __name__ == "__main__":
    main()
