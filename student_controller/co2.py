# Owner: Max Bartolo

KP = 0.15
KI = 0.0005
KD = 0.02

INTEGRAL_LIMIT = 10

STUCK_TICKS = 3

MAX_SENSOR_DEVIATION = 45


def _select_co2(primary, backup, state) -> float | None:

    if primary is None:
        state["co2_primary_last"] = None
        state["co2_primary_same_count"] = 0
    else:
        if primary == state.get("co2_primary_last"):
            state["co2_primary_same_count"] = state.get("co2_primary_same_count", 0) + 1
        else:
            state["co2_primary_same_count"] = 1
        state["co2_primary_last"] = primary

    primary_stuck = (
        primary is not None
        and state["co2_primary_same_count"] > STUCK_TICKS
    )

    if primary is None and backup is None:
        return None
    if backup is None:
        return primary
    if primary is None:
        return backup

    if primary_stuck:
        return backup

    if abs(backup - primary) >= MAX_SENSOR_DEVIATION:
        return primary

    return (primary + backup) / 2


def control_co2(readings, setpoints, dt, state) -> float:
    from .helpers import _clamp

    co2 = _select_co2(readings.co2_ppm_primary, readings.co2_ppm_backup, state)
    if co2 is None:
        return 0.0

    target = setpoints.co2_ppm

    error = target - co2

    integral = state.get("co2_integral", 0.0)
    integral += error * dt
    integral = _clamp(integral, -INTEGRAL_LIMIT, INTEGRAL_LIMIT)

    previous_error = state.get("co2_previous_error", error)

    if dt > 0:
        derivative = (error - previous_error) / dt
    else:
        derivative = 0.0

    command = (
        KP * error
        + KI * integral
        + KD * derivative
    )

    command = _clamp(command, 0.0, 100.0)

    state["co2_integral"] = integral
    state["co2_previous_error"] = error
    state["co2_previous_u"] = command

    return command
