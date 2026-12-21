"""
Module 9 -- Possibilistic Compliance Analysis
Instead of assuming probability distributions (Gaussian/bell-curve, lognormal),
this module uses possibility distributions (trapezoidal) and computes possibility and necesssity of compliance.
"""

import numpy as np
from decay import simulate_decay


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
    alpha_levels = np.linspace(0, 1, n_alpha)
    results = []

    for alpha in alpha_levels:
        rho_lo, rho_hi = alpha_cut(rho_a, rho_b, rho_c, rho_d, alpha)
        Cd_lo, Cd_hi = alpha_cut(Cd_a, Cd_b, Cd_c, Cd_d, alpha)
        alt_lo, alt_hi = alpha_cut(alt_a, alt_b, alt_c, alt_d, alpha)
        worst_result = simulate_decay(
            altitude_km + alt_hi,
            Cd_lo,
            A_eff,
            mass,
            density_multiplier=rho_lo
        )
        worst_lifetime = worst_result["lifetime_years"] if isinstance(worst_result, dict) else worst_result
        best_result = simulate_decay(
            altitude_km + alt_lo,
            Cd_hi,
            A_eff,
            mass,
            density_multiplier=rho_hi
        )
        best_lifetime = best_result["lifetime_years"] if isinstance(best_result, dict) else best_result

        results.append({
            "alpha": round(alpha, 2),
            "best_lifetime": best_lifetime,
            "worst_lifetime": worst_lifetime,
            "best_complies": best_lifetime <= compliance_years,
            "worst_complies": worst_lifetime <= compliance_years,
        })
    if all(r["best_complies"] for r in results):
        possibility = 1.0
    else:
        possibility = 0.0
        for r in results:
            if r["best_complies"]:
                possibility = r["alpha"]
    necessity = 0.0
    for r in reversed(results):
        if not r["worst_complies"]:
            break
        necessity = r["alpha"]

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
    print("Scenario: 150 kg satellite at 500 km, 2 m² sail")
    print("Compare this to the probabilistic result of 98.4% compliance\n")

    result = possibilistic_compliance(
        altitude_km=500,
        mass=150,
        A_eff=2.0,
        compliance_years=5.0,
    )
    print_possibilistic_report(result)

    print("\nInterpretation:")
    print(f"  Probabilistic Monte Carlo says: 98.4% compliance")
    print(f"  Possibilistic analysis says:")
    print(f"    - Possibility of compliance: {result['possibility']}")
    print(f"      (compliance IS possible at this level)")
    print(f"    - Necessity of compliance: {result['necessity']}")
    print(f"      (compliance is GUARANTEED only at this level)")
    print(f"    - The gap of {result['epistemic_gap']} is epistemic uncertainty")
    print(f"      that the 98.4% number hides from you")