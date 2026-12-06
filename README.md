# Autonomous Drone System

A Python-based drone telemetry monitoring and safety assessment application built with PX4 SITL and MAVSDK.

## Overview

Autonomous Drone System is a modular Python application designed to communicate with a PX4 autopilot through MAVSDK and monitor essential flight telemetry.

The current implementation focuses on telemetry acquisition, flight-state monitoring, safety assessment, and reliable asynchronous task management.

The project is being developed incrementally in a simulated environment using PX4 SITL.

## Features

- MAVSDK communication with PX4 autopilot
- Automatic autopilot discovery with connection retries
- Real-time velocity monitoring in NED coordinates
- Attitude monitoring (roll, pitch, yaw)
- Battery monitoring (remaining percentage and voltage)
- Sensor and position health monitoring
- Flight-state monitoring (flight mode, armed, in-air)
- Telemetry freshness monitoring
- Safety assessment with warning and critical states
- Live terminal dashboard
- Asynchronous task supervision using asyncio.TaskGroup
- Controlled task cancellation and MAVSDK connection cleanup

## Architecture

The application is organized into separate modules:

| Module | Responsibility |
|---|---|
| `main.py` | Application entry point, dashboard and task supervision |
| `connection.py` | MAVSDK connection and PX4 autopilot discovery |
| `telemetry.py` | Telemetry state and telemetry monitoring |
| `flight_controller.py` | Flight mode, armed and in-air state monitoring |
| `safety_monitor.py` | Safety assessment based on telemetry and flight state |
| `test/` | Unit, integration and diagnostic tests |

## Technology Stack

- Python 3.12
- MAVSDK 4.2.1
- PX4 Autopilot
- PX4 SITL
- asyncio
- Gazebo
- QGroundControl

## Requirements

- Python 3.12
- PX4 SITL environment
- MAVSDK Python package
- QGroundControl (optional, for monitoring the simulated vehicle)

## Installation

Clone the repository:

```bash
git clone https://github.com/zerocoolcro/autonomous-drone-system.git
cd autonomous-drone-system
```

Create a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Running the Application

Start PX4 SITL in a separate terminal:

```bash
make px4_sitl gz_x500
```

Activate the Python virtual environment and start the application:

```bash
source venv/bin/activate
python main.py
```

The application connects to PX4 through the configured MAVSDK UDP endpoint.

## Running Tests

Run the safety monitor tests:

```bash
python -m test.test_safety_monitor
```

Run the Flight Controller diagnostic test when PX4 SITL is running:

```bash
python -m test.test_flight_controller
```

Additional task-group and application failure tests are included in the `test/` directory.

## Current Limitations

- The application currently monitors telemetry and evaluates safety conditions.
- It does not issue autonomous flight commands.
- The Python Safety Monitor does not activate PX4 failsafe mechanisms.
- Flight stabilization and configured failsafe behavior remain the responsibility of PX4.
- The project is intended for development and simulation, not safety-certified real-world flight operations.

## Project Status

**Phase 1: Python and MAVSDK communication — in development.**

The current focus is on reliable telemetry monitoring, safety assessment, asynchronous task supervision, and application lifecycle management.

## License

License not yet selected.
