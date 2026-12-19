"""
Decision Intelligence: This class helps calculate the minimum drag-sail area that meets the FCC 5 year rule at a chosen confidence level.
Given variables: satellite's mass, altitude, and compliance target.
"""

import numpy as np
from montecarlo import run_monte_carlo

def find_minimum_sail_area(altitude_km: float, mass: float, Cd_mean: float = 2.2, compliance_years: float = 5.0, confidence: float = 0.95, n_runs: int = 500, area_min: float = 0.5, area_max: float = 50.0, tolerance: float = 0.1):
    low = area_min
    high = area_max
    mc = run_monte_carlo(altitude_km=altitude_km,Cd_mean=Cd_mean,A_eff=high,mass=mass,n_runs=n_runs)
    best_compliance = np.mean(np.array(mc["lifetimes"]) <= compliance_years)
    if best_compliance < confidence:
         return {
            "feasible": False,
            "message": (
                f"Even with {high:.1f} m^2 sail area, compliance is only "
                f"{best_compliance:.1%}. Consider a lower orbit or lighter satellite."
            ),
            "max_area_tested": high,
            "max_area_compliance": best_compliance,
        }
    mc = run_monte_carlo(altitude_km=altitude_km, Cd_mean=Cd_mean, A_eff=low, mass=mass, n_runs=n_runs)
    min_compliance = np.mean(np.array(mc["lifetimes"] <= compliance_years))
    if min_compliance >= confidence:
        return {
            "feasible": True,
            "recommended_area_m2": low,
            "compliance_fraction": min_compliance,
            "confidence_target": confidence,
            "compliance_years": compliance_years,
            "mean_lifetime": np.mean(mc["lifetimes"]),
            "p95_lifetime": np.percentile(mc["lifetimes"], 95),
            "lifetimes": mc["lifetimes"],
            "message": (
                f"Even the minimum sail area of {low:.1f} m^2 meets "
                f"{confidence:.0%} compliance."
            ),
        }  
    result_area = high
    result_mc = None
    result_compliance = best_compliance
    while (high - low) > tolerance:
        mid = (low + high) / 2.0
        mc = run_monte_carlo(altitude_km=altitude_km, Cd_mean=Cd_mean, A_eff=mid, mass=mass, n_runs=n_runs)
        comp = np.mean(np.array(mc["lifetimes"]) <= compliance_years)
        if comp >= confidence:
            high = mid
            result_area = mid
            result_mc = mc
            result_compliance = comp
        else:
            low = mid
    if result_mc is None:
        result_mc = mc
    return {
        "feasible": True,
        "recommended_area_m2": round(result_area, 1),
        "compliance_fraction": result_compliance,
        "confidence_target": confidence,
        "compliance_years": compliance_years,
        "mean_lifetime": np.mean(result_mc["lifetimes"]),
        "p95_lifetime": np.percentile(result_mc["lifetimes"], 95),
        "lifetimes": result_mc["lifetimes"],
        "message": (
            f"Minimum sail area: {result_area:.1f} m^2 to achieve "
            f"{confidence:.0%} compliance within {compliance_years} years."
        ),
    }

def sail_area_sweep(altitude_km: float, mass: float, Cd_mean: float = 2.2, compliance_years: float = 5.0, n_runs: int = 500, areas: list = None):
    if areas is None:
        areas = [1, 2, 5, 8, 10, 15, 20, 30, 40, 50]
    results = []
    for a in areas:
        mc = run_monte_carlo(altitude_km=altitude_km, Cd_mean=Cd_mean, A_eff=a, mass=mass, n_runs=n_runs)
        lifetimes = np.array(mc["lifetimes"])
        comp = np.mean(lifetimes <= compliance_years)
        results.append({
            "area_m2": a, 
            "compliance_fraction": comp,
            "mean_lifetime": np.mean(lifetimes),
            "p95_lifetime": np.percentile(lifetimes, 95),
        })
    return results

def print_decision_report(result):
    """Print a formatted decision report to the console."""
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
    print("Goal: 95% confidence of deobit within 5 years\n")
    print("Step 1: Finding minimum sail area...")
    result = find_minimum_sail_area(altitude_km=500,mass=150,Cd_mean=2.2,compliance_years=5.0,confidence=0.95,n_runs=500,)
    print_decision_report(result)
    print("\nStep2: Compliance vs sail area sweep...")
    sweep = sail_area_sweep(altitude_km=500, mass=150, Cd_mean=2.2, compliance_years=5.0,n_runs=500,)
    print(f"\n  {'Area (m^2)':>12}  {'Compliance':>12}  {'Mean Life (yr)':>15}")
    print(f"  {'-'*12}  {'-'*12}  {'-'*15}")
    for s in sweep:
        print(
            f"  {s['area_m2']:>12.1f}  {s['compliance_fraction']:>11.1%}"
            f"  {s['mean_lifetime']:>15.2f}"
        )