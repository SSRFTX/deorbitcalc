"""
Validation: compare DeorbitCalc predictions with satellites that really re-entered.

Reads satellites.csv, one row per satellite, with these columns:
name, norad_id, start_date, start_altitude_km, decay_date, mass_kg, area_m2, source
Dates are YYYY-MM-DD. start_altitude_km is the mean altitude on start_date.
An inclination_deg column is optional. Without it, 51.6 degrees is used.

    python validate.py            fixed atmosphere table
    python validate.py --solar    NRLMSIS atmosphere with real solar activity
    python validate.py satellites_high.csv --solar    a different list
"""

import csv
import re
import sys
from datetime import date

import numpy as np
from decay import solar_lifetimes
from decision import MAX_YEARS, _draw_samples, fast_lifetimes
from possibility import possibilistic_compliance

CD_MEAN = 2.2
N_RUNS = 5000


def validate(row, solar=False):
    altitude = float(row["start_altitude_km"])
    mass = float(row["mass_kg"])
    area = float(row["area_m2"])
    start = date.fromisoformat(row["start_date"].strip())
    decay = date.fromisoformat(row["decay_date"].strip())
    inclination = float(row.get("inclination_deg") or 51.6)
    group = re.search(r"\((.+)\)", row["source"])
    actual = (decay - start).days / 365.25
    if actual <= 0:
        raise ValueError(f"{row['name']}: decay_date must be after start_date")

    alt, Cd, density = _draw_samples(altitude, CD_MEAN, N_RUNS, seed=42)
    if solar:
        lifetimes = solar_lifetimes(start, alt, Cd, area, mass, density, inclination)
        # The same alpha = 0 extremes as possibility.py: best case, then worst case
        shortest, longest = solar_lifetimes(
            start, [altitude - 10, altitude + 10], [3.0, 1.5], area, mass, [3.0, 0.3], inclination
        )
    else:
        lifetimes = fast_lifetimes(alt, Cd, area, mass, density)
        widest = possibilistic_compliance(altitude_km=altitude, mass=mass, A_eff=area)
        widest = widest["alpha_results"][0]
        shortest, longest = widest["best_lifetime"], widest["worst_lifetime"]
    p5, median, p95 = np.percentile(lifetimes, [5, 50, 95])
    return {
        "name": row["name"],
        "actual": actual,
        "p5": p5,
        "median": median,
        "p95": p95,
        "ratio": median / actual,
        "capped": median >= MAX_YEARS,
        "in_mc": p5 <= actual <= p95,
        "in_poss": shortest <= actual <= longest,
        "group": group.group(1) if group else "other",
    }


def main(path="satellites.csv", solar=False):
    with open(path, newline="", encoding="utf-8-sig") as f:
        results = [validate(row, solar) for row in csv.DictReader(f) if row["name"].strip()]
    if not results:
        print("No satellites found in", path)
        return

    print("Atmosphere:", "NRLMSIS with real solar activity" if solar else "fixed table", "\n")
    print(f"{'Satellite':<20}{'Actual':>8}{'Predicted':>11}{'P5 - P95':>16}"
          f"{'Ratio':>8}{'In MC?':>8}{'In Poss?':>10}")
    for r in results:
        print(f"{r['name'][:19]:<20}{r['actual']:>8.2f}{r['median']:>11.2f}"
              f"{r['p5']:>8.2f} -{r['p95']:>6.2f}{r['ratio']:>8.2f}"
              f"{'Yes' if r['in_mc'] else 'No':>8}{'Yes' if r['in_poss'] else 'No':>10}"
              f"{'  (hit 30-year cap)' if r['capped'] else ''}")

    n = len(results)
    ratios = np.array([r["ratio"] for r in results])
    print(f"\nSatellites tested:                 {n}")
    print(f"Typical ratio (predicted/actual):  {np.exp(np.mean(np.log(ratios))):.2f}")
    print(f"Typical size of error:             {np.exp(np.mean(np.abs(np.log(ratios)))):.2f}x")
    print(f"Inside Monte Carlo P5-P95:         {sum(r['in_mc'] for r in results)}/{n} (about 90% expected)")
    print(f"Inside widest possibility range:   {sum(r['in_poss'] for r in results)}/{n}")
    for group in dict.fromkeys(r["group"] for r in results):
        ratio = np.array([r["ratio"] for r in results if r["group"] == group])
        if len(ratio):
            print(f"{group[0].upper() + group[1:] + ' ratio:':<35}{np.exp(np.mean(np.log(ratio))):.2f}"
                  f"  ({len(ratio)} satellites, {ratio.min():.2f} to {ratio.max():.2f})")


if __name__ == "__main__":
    files = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    main(*files[:1], solar="--solar" in sys.argv)