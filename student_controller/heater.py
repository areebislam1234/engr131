"""Heater control for the GHU-2 greenhouse (percent power, 0 to 100).

Owner: Abdu Askar
"""
from .helpers import _clamp

def control_heater(readings, setpoints, dt, state) -> float:
    """Return the heater power for this tick, a number in [0, 100].

    Parameters
    ----------
    readings : SensorReadings
        temperature_c, rh_pct, co2_ppm_primary (K30), co2_ppm_backup (SCD41),
        soil_vwc, par_umol_m2_s.
    setpoints : Setpoints
        temperature_c (day and night aware), co2_ppm, rh_pct, soil_vwc,
        is_daytime.
    dt : float
        The length of this tick in seconds (60 by default).
    state : dict
        A plain dictionary you may use to remember values between ticks. To
        keep a running total, read and write it like this:
        state["heater_total"] = state.get("heater_total", 0.0) + value.
        All four actuator files share this one dictionary, so start every key
        you use with this file's name, as "heater_total" does. Two files that
        both write state["total"] overwrite each other.

    Returns
    -------
    float
        Heater power percent, from 0 to 100.
    """
    # Defines temperature, setpoint, and PID constants
    t = readings.temperature_c
    t_setpoint = setpoints.temperature_c
    p = 8.0
    i = 0.02 # Tuning cycle (Abdu): was 0.05
    d = 2.0

    # Calculates previous integral, error, and derivative values
    error = t_setpoint - t
    prev_err_t = state.get("heater_prev_err_t", error)
    heater_prev = state.get("heater_prev", 0.0)
    i_prev_t = state.get("heater_i_prev_t", 0.0)

    # Calculates integral and derivative
    if heater_prev <= 0.0 or heater_prev >= 100.0:
        integral = i_prev_t
    else:
        integral = i_prev_t + error * dt
    if dt > 0:
        derivative = (error - prev_err_t) / dt
    else:
        derivative = 0.0

    # Calculates output and clamps
    output = p * error + i * integral + d * derivative
    output = _clamp(output, 0.0, 100.0)

    # Updates state for next tick and returns output
    state["heater_prev_err_t"] = error
    state["heater_prev"] = output
    state["heater_i_prev_t"] = integral
    return output
