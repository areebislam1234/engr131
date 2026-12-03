
# Owner: Max Bartolo


def control_co2(readings, setpoints, dt, state) -> float:
    from .helpers import _clamp

    primary = readings.co2_ppm_primary
    backup = readings.co2_ppm_backup

    if primary is not None and backup is not None:
        co2 = (primary + backup)/2
    elif primary is not None:
        co2 = primary
    elif backup is not None:
        co2 = backup
    else:
        return 0.0

    CO2_ON = 800.0
    CO2_OFF = 850.0

    co2_enabled = state.get("co2_enabled", 0.0)

    if co2 >= CO2_OFF:
        co2_enabled = False
    elif co2 <= CO2_ON:
        co2_enabled = True

    state["co2_enabled"] = co2_enabled


    if co2_enabled:
        command = 10.0
    else:
        command = 0.0

    state["co2_previous_u"] = command

    return _clamp(command, 0.0, 100.0)
