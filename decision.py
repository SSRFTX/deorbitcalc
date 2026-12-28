"""
Decision Intelligence: This class helps calculate the minimum drag-sail area that meets the FCC 5 year rule at a chosen confidence level.
Given variables: satellite's mass, altitude, and compliance target.
"""

from functools import lru_cache

import numpy as np
from decay import decay_rate, solar_lifetimes, R_EARTH, RE_ENTRY_ALT
MAX_YEARS = 30.0
SECONDS_PER_YEAR = 365.25 * 24 * 3600
@lru_cache(maxsize=1)
def _reference_table():
    altitudes = np.linspace(RE_ENTRY_ALT, 1000.0, 44001)
    seconds_per_km = np.array(
        [-1.0 / decay_rate(R_EARTH + h, 1.0, 1.0, 1.0) for h in altitudes[1:]]
    )
    seconds_per_km = np.concatenate([[seconds_per_km[0]], seconds_per_km])
    steps = np.diff(altitudes) * 0.5 * (seconds_per_km[1:] + seconds_per_km[:-1])
    years = np.concatenate([[0.0], np.cumsum(steps)]) / SECONDS_PER_YEAR
    return altitudes, years

def fast_lifetimes(altitude_km, Cd, A_eff, mass, density_multiplier=1.0):
    altitudes, years = _reference_table()
    reference = np.interp(altitude_km, altitudes, years, right=np.inf)
    return np.minimum(reference * mass / (Cd * A_eff * density_multiplier), MAX_YEARS)


def _draw_samples(altitude_km, Cd_mean, n_runs, seed):
    rng = np.random.default_rng(seed)
    density = rng.lognormal(mean=0.0, sigma=0.3, size=n_runs)
    Cd = np.maximum(rng.normal(Cd_mean, 0.3, n_runs), 0.5)
    altitude = np.maximum(rng.normal(altitude_km, 5.0, n_runs), 150.0)
    return altitude, Cd, density


def _lifetimes(altitude, Cd, area, mass, density, start_date, inclination, max_years):
    """Solar model if there is a start date, otherwise the fixed atmosphere."""
    if start_date is None:
        return fast_lifetimes(altitude, Cd, area, mass, density)
    return solar_lifetimes(start_date, altitude, Cd, area, mass, density,
                           inclination=inclination, max_years=max_years)


def find_minimum_sail_area(altitude_km: float, mass: float, Cd_mean: float = 2.2, compliance_years: float = 5.0, confidence: float = 0.95, n_runs: int = 5000, area_min: float = 0.5, area_max: float = 50.0, tolerance: float = 0.01, seed: int = 42, start_date=None, inclination: float = 51.6, max_years: float = MAX_YEARS):
    altitude, Cd, density = _draw_samples(altitude_km, Cd_mean, n_runs, seed)

    def evaluate(area, stop_after=compliance_years + 0.5):
        # The search only needs to know if each run meets the limit, so it can
        # stop just after it. The final answer uses max_years instead.
        lifetimes = _lifetimes(altitude, Cd, area, mass, density,
                               start_date, inclination, min(stop_after, max_years))
        return lifetimes, np.mean(lifetimes <= compliance_years)

    _, best_compliance = evaluate(area_max)
    if best_compliance < confidence:
        return {
            "feasible": False,
            "message": (
                f"Even with {area_max:.1f} m^2 sail area, compliance is only "
                f"{best_compliance:.1%}. Consider a lower orbit or lighter satellite."
            ),
            "max_area_tested": area_max,
            "max_area_compliance": best_compliance,
        }

    _, min_compliance = evaluate(area_min)
    if min_compliance >= confidence:
        area = area_min
        message = (
            f"Even the minimum sail area of {area:.1f} m^2 meets "
            f"{confidence:.0%} compliance."
        )
    else:
        low, high = area_min, area_max
        while (high - low) > tolerance:
            mid = (low + high) / 2.0
            if evaluate(mid)[1] >= confidence:
                high = mid
            else:
                low = mid
        area = min(np.ceil(high * 10) / 10, area_max)
        message = (
            f"Minimum sail area: {area:.1f} m^2 to achieve "
            f"{confidence:.0%} compliance within {compliance_years} years."
        )

    lifetimes, compliance = evaluate(area, max_years)
    return {
        "feasible": True,
        "recommended_area_m2": float(area),
        "compliance_fraction": compliance,
        "confidence_target": confidence,
        "compliance_years": compliance_years,
        "mean_lifetime": np.mean(lifetimes),
        "p95_lifetime": np.percentile(lifetimes, 95),
        "lifetimes": lifetimes,
        "message": message,
    }


def sail_area_sweep(altitude_km: float, mass: float, Cd_mean: float = 2.2, compliance_years: float = 5.0, n_runs: int = 5000, areas: list = None, seed: int = 42, start_date=None, inclination: float = 51.6, max_years: float = MAX_YEARS):
    if areas is None:
        areas = [1, 2, 5, 8, 10, 15, 20, 30, 40, 50]
    altitude, Cd, density = _draw_samples(altitude_km, Cd_mean, n_runs, seed)
    results = []
    for a in areas:
        lifetimes = _lifetimes(altitude, Cd, a, mass, density,
                               start_date, inclination, max_years)
        results.append({
            "area_m2": a,
            "compliance_fraction": np.mean(lifetimes <= compliance_years),
            "mean_lifetime": np.mean(lifetimes),
            "p95_lifetime": np.percentile(lifetimes, 95),
        })
    return results


def print_decision_report(result):
    print("=" * 55)
    print("  DECISION INTELLIGENCE REPORT")
    print("=" * 55)

    if not result["feasible"]:
        print(f"\n  Result: NOT FEASIBLE")
        print(f"  {result['message']}")
        print("=" * 55)
        return

    print(f"\n  Recommended sail area:  {result['recommended_area_m2']:.1f} m^2")
    print(f"  Compliance target:      {result['confidence_target']:.0%} of runs")
    print(f"                          within {result['compliance_years']} years")
    print(f"  Achieved compliance:    {result['compliance_fraction']:.1%}")
    print(f"  Mean lifetime:          {result['mean_lifetime']:.2f} years")
    print(f"  95th percentile:        {result['p95_lifetime']:.2f} years")
    print(f"\n  {result['message']}")
    print("=" * 55)

if __name__ == "__main__":
    print("Scenario: 150 kg satellite at 500 km altitude")
    print("Goal: 95% confidence of deorbit within 5 years\n")
    print("Step 1: Finding minimum sail area...")
    result = find_minimum_sail_area(altitude_km=500,mass=150,Cd_mean=2.2,compliance_years=5.0,confidence=0.95,n_runs=5000,)
    print_decision_report(result)
    print("\nStep2: Compliance vs sail area sweep...")
    sweep = sail_area_sweep(altitude_km=500, mass=150, Cd_mean=2.2, compliance_years=5.0,n_runs=5000,)
    print(f"\n  {'Area (m^2)':>12}  {'Compliance':>12}  {'Mean Life (yr)':>15}")
    print(f"  {'-'*12}  {'-'*12}  {'-'*15}")
    for s in sweep:
        print(
            f"  {s['area_m2']:>12.1f}  {s['compliance_fraction']:>11.1%}"
            f"  {s['mean_lifetime']:>15.2f}"
        )