"""
Module 9 -- Possibilistic Compliance Analysis
Instead of assuming probability distributions (Gaussian/bell-curve, lognormal),
this module uses possibility distributions (trapezoidal) and computes possibility and necessity of compliance.
"""

import numpy as np
from decision import fast_lifetimes, sail_area_sweep


def trapezoidal(x, a, b, c, d):
    if x <= a or x >= d:
        return 0.0
    elif x < b:
        return (x - a) / (b - a)
    elif x <= c:
        return 1.0
    else:
        return (d - x) / (d - c)


def alpha_cut(a, b, c, d, alpha):
    lower = a + alpha * (b - a)
    upper = d - alpha * (d - c)
    return lower, upper


def possibilistic_compliance(
    altitude_km: float = 500.0,
    mass: float = 150.0,
    Cd_mean: float = 2.2,
    A_eff: float = 2.0,
    compliance_years: float = 5.0,
    n_alpha: int = 11,
    rho_a: float = 0.3,
    rho_b: float = 0.7,
    rho_c: float = 1.3,
    rho_d: float = 3.0,
    Cd_a: float = 1.5,
    Cd_b: float = 2.0,
    Cd_c: float = 2.4,
    Cd_d: float = 3.0,
    alt_a: float = -10.0,
    alt_b: float = -3.0,
    alt_c: float = 3.0,
    alt_d: float = 10.0,
):
    def lifetime_bounds(alpha):
        rho_lo, rho_hi = alpha_cut(rho_a, rho_b, rho_c, rho_d, alpha)
        Cd_lo, Cd_hi = alpha_cut(Cd_a, Cd_b, Cd_c, Cd_d, alpha)
        alt_lo, alt_hi = alpha_cut(alt_a, alt_b, alt_c, alt_d, alpha)
        best = float(fast_lifetimes(altitude_km + alt_lo, Cd_hi, A_eff, mass, rho_hi))
        worst = float(fast_lifetimes(altitude_km + alt_hi, Cd_lo, A_eff, mass, rho_lo))
        return best, worst

    results = []
    for alpha in np.linspace(0, 1, n_alpha):
        best_lifetime, worst_lifetime = lifetime_bounds(alpha)
        results.append({
            "alpha": round(float(alpha), 2),
            "best_lifetime": best_lifetime,
            "worst_lifetime": worst_lifetime,
            "best_complies": best_lifetime <= compliance_years,
            "worst_complies": worst_lifetime <= compliance_years,
        })

    def highest_alpha(condition):
        if condition(*lifetime_bounds(1.0)):
            return 1.0
        if not condition(*lifetime_bounds(0.0)):
            return 0.0
        low, high = 0.0, 1.0
        while high - low > 0.002:
            mid = (low + high) / 2.0
            if condition(*lifetime_bounds(mid)):
                low = mid
            else:
                high = mid
        return (low + high) / 2.0
    possibility = highest_alpha(lambda best, worst: best <= compliance_years)
    necessity = 1.0 - highest_alpha(lambda best, worst: worst > compliance_years)

    return {
        "possibility": round(possibility, 2),
        "necessity": round(necessity, 2),
        "epistemic_gap": round(possibility - necessity, 2),
        "alpha_results": results,
        "compliance_years": compliance_years,
    }


def print_possibilistic_report(result):
    print("=" * 55)
    print("  POSSIBILISTIC COMPLIANCE REPORT")
    print("=" * 55)
    print(f"\n  Possibility of compliance:  {result['possibility']:.2f}")
    print(f"  Necessity of compliance:   {result['necessity']:.2f}")
    print(f"  Epistemic gap:             {result['epistemic_gap']:.2f}")
    print(f"  Compliance window:         {result['compliance_years']} years")
    print(f"\n  Alpha    Best (yr)   Worst (yr)   Best OK?   Worst OK?")
    print(f"  -----    ---------   ----------   --------   ---------")
    for r in result["alpha_results"]:
        print(
            f"  {r['alpha']:.1f}      "
            f"{r['best_lifetime']:>8.2f}    "
            f"{r['worst_lifetime']:>9.2f}    "
            f"{'Yes' if r['best_complies'] else 'No':>6}     "
            f"{'Yes' if r['worst_complies'] else 'No':>6}"
        )
    print("=" * 55)


if __name__ == "__main__":
    print("Scenario: 150 kg satellite at 500 km, 2 m^2 sail\n")
    result = possibilistic_compliance(
        altitude_km=500, mass=150, A_eff=2.0, compliance_years=5.0
    )
    print_possibilistic_report(result)
    mc = sail_area_sweep(altitude_km=500, mass=150, compliance_years=5.0, areas=[2.0])[0]

    print("\nInterpretation:")
    print(f"  Monte Carlo compliance:     {mc['compliance_fraction']:.1%}")
    print(f"  Possibility of compliance:  {result['possibility']:.2f}")
    print(f"  Necessity of compliance:    {result['necessity']:.2f}")
    print(f"  Epistemic gap:              {result['epistemic_gap']:.2f}")