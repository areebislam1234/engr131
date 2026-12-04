
import math
import pandas as pd
import matplotlib.pyplot as plt

from martian_greenhouse_sim.constants import M4_SENSOR_FAULTS, SOL_SECONDS
from martian_greenhouse_sim.simulation import (
    load_student_controller,
    load_student_hardware,
    run_simulation,
)

SEEDS = (42, 7, 1234)
MISSION_DAYS = 30

DAY_SETPOINT_C = 23.0
NIGHT_SETPOINT_C = 18.0
TEMP_BAND_C = 2.0
CO2_LOW_PPM = 800.0
CO2_HIGH_PPM = 1000.0
JOULES_PER_KWH = 3_600_000.0
SECONDS_PER_MINUTE = 60.0

FLAG_COLUMNS = ("dust_storm_active", "co2_freeze_active", "scd41_drift_active")

METRIC_COLUMNS = [
    "seed", "sol", "mean_temp_error_c", "pct_temp_in_band",
    "pct_co2_in_band", "energy_kwh", "storm", "k30_frozen_min",
    "scd41_drift_min",
]

METRICS_FILE = "per_sol_metrics.csv"


def setpoint_c(time_s):
    is_day = math.sin(2 * math.pi * time_s / SOL_SECONDS - math.pi / 2) > 0

    if is_day:
        return DAY_SETPOINT_C
    return NIGHT_SETPOINT_C


def find_windows(flags, times):
    windows = []
    start = None
    last_time = None

    for flag, time in zip(flags, times):
        if flag and start is None:
            start = time
        elif not flag and start is not None:
            windows.append((start, time))
            start = None

        last_time = time

    if start is not None:
        windows.append((start, last_time))

    return windows


def summarize_sol(rows):
    n_rows = len(rows)
    interval_s = rows["interval_end_s"] - rows["interval_start_s"]

    total_error = 0.0
    in_band_count = 0

    for time_s, t_in_c in zip(rows["time_s"], rows["t_in_c"]):
        error = abs(t_in_c - setpoint_c(time_s))
        total_error += error

        if error <= TEMP_BAND_C:
            in_band_count += 1

    co2_in_band = rows["co2_ppm"].between(CO2_LOW_PPM, CO2_HIGH_PPM)
    energy_j = (rows["electrical_w"] * interval_s).sum()

    return {
        "mean_temp_error_c": total_error / n_rows,
        "pct_temp_in_band": 100.0 * in_band_count / n_rows,
        "pct_co2_in_band": 100.0 * co2_in_band.sum() / n_rows,
        "energy_kwh": energy_j / JOULES_PER_KWH,
        "storm": bool(rows["dust_storm_active"].any()),
        "k30_frozen_min": interval_s[rows["co2_freeze_active"]].sum() / SECONDS_PER_MINUTE,
        "scd41_drift_min": interval_s[rows["scd41_drift_active"]].sum() / SECONDS_PER_MINUTE,
    }


def is_complete_sol(rows):
    interval_s = rows["interval_end_s"] - rows["interval_start_s"]
    return interval_s.sum() >= SOL_SECONDS - interval_s.max()

def load_log(seed):
    filename = f"mission_log_{seed}.csv"
    log = pd.read_csv(filename)

    for column in FLAG_COLUMNS:
        log[column] = log[column].astype(str).str.lower() == "true"

    log["sol_number"] = log["sol"].astype(int)

    return log


def fly_missions(seeds):
    controller = load_student_controller(search_dirs=["."])
    hardware = load_student_hardware(search_dirs=["."])
    results = {}

    for seed in seeds:
        result = run_simulation(
            days=MISSION_DAYS,
            seed=seed,
            controller_cls=controller,
            hardware=hardware,
            log_records=True,
            sensor_overrides=M4_SENSOR_FAULTS
        )

        with open(f"mission_log_{seed}.csv", "w") as log_file:
            log_file.write(result.to_csv())

        results[seed] = result
        print(f"Saved mission_log_{seed}.csv")

    return results


def build_per_sol_table(seeds):
    table_rows = []

    for seed in seeds:
        log = load_log(seed)

        print(f"\nFault and storm windows, seed {seed} (from log, in sols):")

        for column in FLAG_COLUMNS:
            for start_s, end_s in find_windows(log[column], log["time_s"]):
                print(
                    f"  {column:<20} sol {start_s / SOL_SECONDS:6.2f}"
                    f" to {end_s / SOL_SECONDS:6.2f}"
                )

        last_sol = int(log["sol_number"].max())

        for sol in range(last_sol + 1):
            sol_rows = log[log["sol_number"] == sol]

            if sol_rows.empty or not is_complete_sol(sol_rows):
                continue

            row = {"seed": seed, "sol": sol}
            row.update(summarize_sol(sol_rows))
            table_rows.append(row)

    table = pd.DataFrame(table_rows, columns=METRIC_COLUMNS)
    table.to_csv(METRICS_FILE, index=False)

    print(f"\nWrote {METRICS_FILE} ({len(table)} rows, computed from logs)")

    return table


def print_scoreboard(results):
    print("\nScoreboard (headline metrics from result, not from the log)")

    header = (
        f"{'Seed':>6} {'TempErr C':>10} {'CO2 in %':>9} "
        f"{'RH in %':>8} {'Sols':>6} {'Mass kg':>8}"
    )

    print(header)
    print("-" * len(header))

    for seed, result in results.items():
        print(
            f"{seed:>6} "
            f"{result.mean_temp_error_c:>10.2f} "
            f"{100 * result.co2_in_range_fraction:>9.1f} "
            f"{100 * result.rh_in_range_fraction:>8.1f} "
            f"{result.sols_survived:>6.2f} "
            f"{result.launch_mass_kg:>8.0f}"
        )

    all_results = list(results.values())

    worst_temp = max(r.mean_temp_error_c for r in all_results)
    worst_co2 = min(r.co2_in_range_fraction for r in all_results)
    worst_rh = min(r.rh_in_range_fraction for r in all_results)
    worst_sols = min(r.sols_survived for r in all_results)
    worst_mass = max(r.launch_mass_kg for r in all_results)

    print("-" * len(header))

    print(
        f"{'Worst':>6} {worst_temp:>10.2f} "
        f"{100 * worst_co2:>9.1f} {100 * worst_rh:>8.1f} "
        f"{worst_sols:>6.2f} {worst_mass:>8.0f}"
    )


def mark_faults(log, column, label):
    start = None

    for i in range(len(log)):
        if log[column].iloc[i] and start is None:
            start = log["interval_start_s"].iloc[i] / SOL_SECONDS

        if start is not None:
            if not log[column].iloc[i]:
                end = log["interval_start_s"].iloc[i] / SOL_SECONDS
                plt.axvspan(start, end, alpha=0.2, label=label)
                label = None
                start = None

    if start is not None:
        end = log["interval_end_s"].iloc[-1] / SOL_SECONDS
        plt.axvspan(start, end, alpha=0.2, label=label)


def plot_temperature(log):
    sol = log["sol_number"]
    setpoints = [setpoint_c(time) for time in log["time_s"]]

    upper = [value + TEMP_BAND_C for value in setpoints]
    lower = [value - TEMP_BAND_C for value in setpoints]

    plt.figure()
    plt.plot(sol, log["t_in_c"], label="Actual Temperature")
    plt.plot(sol, setpoints, label="Day/Night Setpoint")
    plt.plot(sol, upper, "--", label="Setpoint +2 C")
    plt.plot(sol, lower, "--", label="Setpoint -2 C")

    mark_faults(log, "dust_storm_active", "Dust Storm")

    plt.title("Greenhouse Temperature Tracking")
    plt.xlabel("Mission Time (sols)")
    plt.ylabel("Temperature (degrees C)")
    plt.legend()
    plt.savefig("temperature_tracking.png")
    plt.close()


def plot_co2(log):
    sol = log["sol_number"]

    plt.figure()
    plt.plot(sol, log["co2_ppm"], label="Actual CO2")
    plt.plot(sol, log["co2_k30_reading"], label="K30 Reading")
    plt.plot(sol, log["co2_scd41_reading"], label="SCD41 Reading")

    mark_faults(log, "co2_freeze_active", "K30 Fault")
    mark_faults(log, "scd41_drift_active", "SCD41 Fault")

    plt.title("Greenhouse CO2 Tracking")
    plt.xlabel("Mission Time (sols)")
    plt.ylabel("CO2 Concentration (ppm)")
    plt.legend()
    plt.savefig("co2_tracking.png")
    plt.close()


def plot_actuators(log):
    sol = log["sol_number"]

    plt.figure()
    plt.plot(sol, log["led_pct"], label="LED Intensity")
    plt.plot(sol, log["heater_pct"], label="Heater Output")

    plt.title("Greenhouse Actuator Effort")
    plt.xlabel("Mission Time (sols)")
    plt.ylabel("Actuator Output (%)")
    plt.legend()
    plt.savefig("actuator_effort.png")
    plt.close()


def plot_per_sol():
    metrics = pd.read_csv(METRICS_FILE)

    plt.figure()

    for seed in metrics["seed"].unique():
        mission = metrics[metrics["seed"] == seed]
        plt.plot(
            mission["sol"],
            mission["energy_kwh"],
            label=f"Mission {seed}"
        )

    plt.title("Energy Consumption Per Sol")
    plt.xlabel("Mission Sol")
    plt.ylabel("Energy Consumption (kWh)")
    plt.legend()
    plt.savefig("per_sol_comparison.png")
    plt.close()


def main():
    results = fly_missions(SEEDS)

    build_per_sol_table(SEEDS)

    print_scoreboard(results)

    log = load_log(42)

    plot_temperature(log)
    plot_co2(log)
    plot_actuators(log)
    plot_per_sol()


if __name__ == "__main__":
    main()
