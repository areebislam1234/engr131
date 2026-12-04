"""LED control for the GHU-2 greenhouse (percent intensity, 0 to 100).

Owner: Derek Tseng
"""


def control_leds(readings, setpoints, dt, state) -> float:
    """Return the LED intensity for this tick, a number in [0, 100].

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
        A plain dictionary you may use to remember values between ticks.
        All four actuator files share this one dictionary, so start every
        key you use with this file's name (for example, state["leds_total"]).
        Two files that both write state["total"] overwrite each other.

    Returns
    -------
    float
        LED intensity percent, from 0 to 100.
    """
    # TODO: Replace this stub with your Milestone 3 LED design.
    # Your M3 flowchart is the specification. Keep each command in range
    # before you return it:
    #   1. At the top of this file, add "from .helpers import _clamp".
    #   2. Return "_clamp(u, 0.0, 100.0)", where u is your command.
    from .helpers import _clamp
    

    v = readings.par_umol_m2_s
    

    # PAR setpoint from design memo parameters
    v_bound = 175

    # Values specified from our design memo parameters 0.001
    Kp = 0.02
    Ki = 0.1
    Kd = 0.005


    error = v_bound - v

    # sets the previous variables up
    previous_error = state.get("led_previous_error", 0.0)
    previous_integral = state.get("led_previous_integral", 0.0)
    previous_u = state.get("led_previous_u", 0.0)

    # updates if there is error
    if (previous_u >= 100 and error > 0 ) or (previous_u <= 0 and error < 0 ):
        integral = previous_integral
    else:
        integral = previous_integral + error * dt

    derivative = (error - previous_error) / dt

    u = Kp * error + Ki * integral + Kd * derivative

    # store the new variables
    state["led_previous_error"] = error
    state["led_previous_integral"] = integral
    state["led_previous_u"] = u

    return _clamp(u, 0.0, 100.0)

    


