# Owner: Areeb Islam

VWC_KEY = "soil_vwc"
VWC_SETPOINT_KEY = "soil_vwc"

DEFAULT_SETPOINT_VWC = 0.35
DRY_LIMIT_VWC = 0.15
WET_LIMIT_VWC = 0.60

KP = 400.0
KI = 0.05
KD = 0.0

I_TERM_MAX_PCT = 40.0
INTEGRAL_MAX = I_TERM_MAX_PCT / KI if KI > 0 else 0.0

CMD_MIN = 0.0
CMD_MAX = 100.0
DRY_CMD_PCT = 40.0  # Tuning cycle 1 (Areeb): was 100% (CMD_MAX)


def _clamp(value, low, high):
    return max(low, min(high, value))


def control_pump(readings, setpoints, dt, state):
    vwc = readings.soil_vwc
    if vwc is None:
        return state.get("pump_last_cmd", CMD_MIN)
    if vwc > 1.0:
        vwc = vwc / 100.0

    target = setpoints.soil_vwc
    rh = readings.rh_pct

    # Keep rh between the bands
    if rh is not None:
        if rh > 55.0:
            # do not make rh go to high
            cmd = CMD_MIN
            state["pump_integral"] = 0.0
            state["pump_prev_vwc"] = vwc
            state["pump_last_cmd"] = cmd
            return cmd
        elif rh < 45.0:
            target = 0.55
    # the rest of soil vwc

    error = target - vwc

    integral = state.get("pump_integral", 0.0)
    prev_vwc = state.get("pump_prev_vwc", 0.0)

    if vwc >= WET_LIMIT_VWC:
        cmd = CMD_MIN
        integral = 0.0
    elif vwc <= DRY_LIMIT_VWC:
        cmd = DRY_CMD_PCT
    else:
        p_term = KP * error

        if dt > 0:
            d_term = -KD * (vwc - prev_vwc) / dt
        else:
            d_term = 0.0

        candidate = _clamp(integral + error * dt, 0.0, INTEGRAL_MAX)
        raw_cmd = p_term + KI * candidate + d_term
        saturated_high = raw_cmd > CMD_MAX and error > 0
        saturated_low = raw_cmd < CMD_MIN and error < 0
        if not (saturated_high or saturated_low):
            integral = candidate

        cmd = _clamp(p_term + KI * integral + d_term, CMD_MIN, CMD_MAX)

    state["pump_integral"] = integral
    state["pump_prev_vwc"] = vwc
    state["pump_last_cmd"] = cmd
    return cmd