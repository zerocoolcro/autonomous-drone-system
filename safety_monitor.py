
from dataclasses import dataclass, field
import time
import math
from telemetry import TelemetryState
from flight_controller import FlightControllerState


@dataclass
class SafetyStatus:
    level: str = "OK"
    messages: list[str] = field(default_factory=list)


class SafetyMonitor:

    def __init__(self):
        # Koliko dugo čekamo podatke prije nego ih smatramo zastarjelima
        self.velocity_timeout = 5.0
        self.attitude_timeout = 5.0
        self.battery_timeout = 5.0
        self.health_timeout = 10.0
        self.hold_velocity_threshold = 2.0
        self.hold_motion_duration = 2.0
        self.hold_motion_started_at = None

        # Velocity spike detection
        self.velocity_spike_threshold = 5.0
        self.previous_velocity = None
        self.previous_velocity_update = None

        self.max_velocity_sample_interval = self.velocity_timeout
        self.last_acceleration = None

        self.flight_mode_timeout = 5.0
        self.armed_timeout = 5.0
        self.in_air_timeout = 5.0

        # Edukacijski pragovi, nisu certificirane sigurnosne vrijednosti
        self.low_battery_threshold = 20.0
        self.critical_battery_threshold = 10.0

        # Brojčani prioritet razina ozbiljnosti
        self.severity = {
            "OK": 0,
            "WARNING": 1,
            "CRITICAL": 2,
        }

    def _is_stale(self, last_update, timeout):
        if last_update is None:
            return True

        age = time.monotonic() - last_update
        return age > timeout

    def _add_issue(self, issues, level, message):
        """
        Dodaje pronađeni problem u listu.

        Svaki problem ima:
        - razinu ozbiljnosti
        - tekstualnu poruku
        """
        issues.append((level, message))

    def evaluate(
        self,
        state: TelemetryState,
        flight_state: FlightControllerState,
    ) -> SafetyStatus:

        issues = []

        # 1. Provjera svježine telemetrije i stanja autopilota
        streams = [
            ("Velocity", state.last_velocity_update, self.velocity_timeout),
            ("Attitude", state.last_attitude_update, self.attitude_timeout),
            ("Battery", state.last_battery_update, self.battery_timeout),
            ("Health", state.last_health_update, self.health_timeout),
            (
                "Flight mode",
                flight_state.last_flight_mode_update,
                self.flight_mode_timeout,
            ),
            (
                "Armed state",
                flight_state.last_armed_update,
                self.armed_timeout,
            ),
            (
                "In-air state",
                flight_state.last_in_air_update,
                self.in_air_timeout,
            ),
        ]

        for name, last_update, timeout in streams:
            if self._is_stale(last_update, timeout):
                self._add_issue(
                    issues,
                    "WARNING",
                    f"{name} data is stale or unavailable",
                )

        # 2. Provjera baterije
        if state.battery_percent is not None:

            if state.battery_percent <= self.critical_battery_threshold:
                self._add_issue(
                    issues,
                    "CRITICAL",
                    f"Battery critically low: "
                    f"{state.battery_percent:.1f}%",
                )

            elif state.battery_percent <= self.low_battery_threshold:
                self._add_issue(
                    issues,
                    "WARNING",
                    f"Battery low: {state.battery_percent:.1f}%",
                )

        # 3. Provjera zdravlja sustava
        health_checks = [
            ("Gyroscope", state.gyroscope_ok),
            ("Accelerometer", state.accelerometer_ok),
            ("Magnetometer", state.magnetometer_ok),
            ("Local position", state.local_position_ok),
            ("Global position", state.global_position_ok),
            ("Home position", state.home_position_ok),
        ]

        for name, value in health_checks:
            if value is False:
                self._add_issue(
                    issues,
                    "WARNING",
                    f"{name} health check failed",
                )

        # 4. Provjera mogućnosti armiranja
        if flight_state.armed is False and state.is_armable is False:
            self._add_issue(
                issues,
                "WARNING",
                "PX4 reports system not armable",
            )

        # 5. Provjera logičke dosljednosti stanja leta

        armed_data_fresh = not self._is_stale(
            flight_state.last_armed_update,
            self.armed_timeout,
        )

        in_air_data_fresh = not self._is_stale(
            flight_state.last_in_air_update,
            self.in_air_timeout,
        )

        if (
            armed_data_fresh
            and in_air_data_fresh
            and flight_state.armed is False
            and flight_state.in_air is True
        ):
            self._add_issue(
                issues,
                "WARNING",
                "Flight state inconsistency: "
                "drone is reported in air but not armed",
            )



        # 6. Provjera brzine u HOLD modu
        # Upozorenje se aktivira tek ako prekoračenje traje dovoljno dugo.

        velocity_data_fresh = not self._is_stale(
            state.last_velocity_update,
            self.velocity_timeout
        )

        flight_mode_data_fresh = not self._is_stale(
            flight_state.last_flight_mode_update,
            self.flight_mode_timeout
        )

        in_air_data_fresh = not self._is_stale(
            flight_state.last_in_air_update,
            self.in_air_timeout
        )

        # Provjeravamo postoje li sve tri komponente brzine.
        velocity_components_available = all(
            value is not None
            for value in (state.north, state.east, state.down)
        )

        hold_condition_valid = (
            velocity_data_fresh
            and velocity_components_available
            and flight_mode_data_fresh
            and in_air_data_fresh
            and flight_state.armed is True
            and flight_state.in_air is True
            and flight_state.flight_mode == "HOLD"
        )

        if hold_condition_valid:

            speed = math.sqrt(
                state.north ** 2
                + state.east ** 2
                + state.down ** 2
            )

            if speed > self.hold_velocity_threshold:

                now = time.monotonic()

                if self.hold_motion_started_at is None:
                    self.hold_motion_started_at = now

                elapsed = now - self.hold_motion_started_at

                if elapsed >= self.hold_motion_duration:
                    self._add_issue(
                        issues,
                        "WARNING",
                        f"Unexpected movement in HOLD mode: "
                        f"{speed:.2f} m/s for {elapsed:.1f}s",
                    )

            else:
                # Brzina se vratila ispod praga.
                # Resetiramo brojač.
                self.hold_motion_started_at = None

        else:
            # Uvjeti za praćenje više nisu valjani.
            self.hold_motion_started_at = None


        # 7. Velocity spike detection

        velocity_is_fresh = not self._is_stale(
            state.last_velocity_update,
            self.velocity_timeout
        )


        if velocity_is_fresh:
            current_velocity = (
                state.north,
                state.east,
                state.down,
            )

            current_velocity_update = state.last_velocity_update

            # Provjeravamo jesu li sve komponente brzine dostupne.
            if any(value is None for value in current_velocity):
                self._add_issue(
                    issues,
                    "WARNING",
                    "Velocity data is incomplete",
                )

                self.previous_velocity = None
                self.previous_velocity_update = None
                self.last_acceleration = None

            # Prvi valjani uzorak koristimo za inicijalizaciju.
            elif self.previous_velocity is None:
                self.previous_velocity = current_velocity
                self.previous_velocity_update = current_velocity_update
                self.last_acceleration = None

            # Analiziramo samo novi telemetrijski uzorak.
            elif current_velocity_update != self.previous_velocity_update:

                previous_north, previous_east, previous_down = (
                    self.previous_velocity
                )

                current_north, current_east, current_down = (
                    current_velocity
                )

                # Vrijeme između dva telemetrijska uzorka.
                delta_time = (
                    current_velocity_update
                    - self.previous_velocity_update
                )

                # Vremenski interval mora biti pozitivan.
                if delta_time <= 0:
                    self._add_issue(
                        issues,
                        "WARNING",
                        "Invalid velocity sample time interval",
                    )

                    self.last_acceleration = None

                # Ako je razmak prevelik, ne uspoređujemo uzorke.
                elif delta_time > self.max_velocity_sample_interval:
                    self._add_issue(
                        issues,
                        "WARNING",
                        "Velocity sample gap too large; baseline reset",
                    )

                    self.last_acceleration = None

                else:
                    # Promjena vektora brzine.
                    delta_velocity = math.sqrt(
                        (current_north - previous_north) ** 2
                        + (current_east - previous_east) ** 2
                        + (current_down - previous_down) ** 2
                    )

                    # Veličina ubrzanja u m/s².
                    acceleration = delta_velocity / delta_time

                    self.last_acceleration = acceleration

                    # Postojeća detekcija nagle promjene brzine.
                    if delta_velocity > self.velocity_spike_threshold:
                        self._add_issue(
                            issues,
                            "WARNING",
                            (
                                "Velocity spike detected: "
                                f"{delta_velocity:.2f} m/s change"
                            ),
                        )

                # Ažuriramo referencu za sljedeći uzorak.
                self.previous_velocity = current_velocity
                self.previous_velocity_update = current_velocity_update


        # 8. Određivanje ukupne razine ozbiljnosti
        if not issues:
            return SafetyStatus(
                level="OK",
                messages=["No active warnings"],
            )

        highest_level = max(
            (level for level, message in issues),
            key=lambda level: self.severity[level],
        )

        messages = [
            message
            for level, message in issues
        ]

        return SafetyStatus(
            level=highest_level,
            messages=messages,
        )
