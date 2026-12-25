import numpy as np
from atmosphere import SolarAtmosphere, get_density

MU = 3.986004418e14      
R_EARTH = 6371.0          
RE_ENTRY_ALT = 120.0

def decay_rate(a_km, Cd, A_eff, mass, density_multiplier=1.0):
    altitude_km = a_km - R_EARTH
    if altitude_km <= RE_ENTRY_ALT:
        return 0.0
    rho = get_density(altitude_km) * density_multiplier
    a_m = a_km * 1000.0
    drag = -rho * np.sqrt(MU * a_m) * (Cd * A_eff) / mass
    return drag / 1000.0

def simulate_decay(altitude_km, Cd, A_eff, mass, dt_hours = 1.0, max_years = 30.0, density_multiplier=1.0):
    dt = dt_hours * 3600.0
    max_steps = int(max_years * 365.25 * 24 / dt_hours)
    a = altitude_km + R_EARTH
    t = 0.0
    altitudes = [altitude_km]
    times = [0.0]

    for _ in range(max_steps):
        alt = a - R_EARTH
        if alt <= RE_ENTRY_ALT:
            break
        k1 = decay_rate(a, Cd, A_eff, mass, density_multiplier)
        k2 = decay_rate(a + 0.5 * dt * k1, Cd, A_eff, mass, density_multiplier)
        k3 = decay_rate(a + 0.5 * dt * k2, Cd, A_eff, mass, density_multiplier)
        k4 = decay_rate(a + dt * k3, Cd, A_eff, mass, density_multiplier)
        a += (dt / 6.0) * (k1 + 2*k2 + 2*k3 + k4)
        t += dt
        altitudes.append(a - R_EARTH)
        times.append(t / (365.25 * 24 * 3600))
    return {
        "lifetime_years": t / (365.25 * 24 * 3600),
        "altitudes": np.array(altitudes),
        "times_years": np.array(times),
    }


def solar_lifetimes(start_date, altitude_km, Cd, A_eff, mass, density_multiplier=1.0,
                    inclination=51.6, max_years=30.0):
    """
    Deorbit lifetime in years with real solar activity, starting on start_date.

    Accepts single numbers or numpy arrays. We step down in altitude and add up
    the time each step takes. Stepping in altitude instead of time keeps the
    last few days before re-entry accurate, when the satellite falls fastest.
    """
    altitude, Cd, A_eff, mass, density_multiplier = np.broadcast_arrays(
        *(np.atleast_1d(np.asarray(x, dtype=float))
          for x in (altitude_km, Cd, A_eff, mass, density_multiplier)))
    drag_factor = Cd * A_eff / mass * density_multiplier
    n_steps = max(int((altitude.max() - RE_ENTRY_ALT) / 2.0), 50)
    step = (altitude - RE_ENTRY_ALT) / n_steps       # km, about 2 or less

    years = 3.0
    while True:
        air = SolarAtmosphere(start_date, years, inclination)

        def days_per_km(alt, day):
            a_m = (alt + R_EARTH) * 1000.0
            speed = air.density(alt, day) * np.sqrt(MU * a_m) * drag_factor / 1000.0
            return 1.0 / (speed * 86400.0)

        day = np.zeros_like(altitude)
        for i in range(n_steps):
            top = altitude - i * step
            k1 = days_per_km(top, day)
            k2 = days_per_km(top - 0.5 * step, day + 0.5 * step * k1)
            k3 = days_per_km(top - 0.5 * step, day + 0.5 * step * k2)
            k4 = days_per_km(top - step, day + step * k3)
            day = day + step / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
        # If some satellites are still up when the density table ends, make it longer
        if day.max() < air.max_days or years >= max_years or air.max_days < years * 365:
            break
        years = min(years * 2, max_years)
    lifetimes = np.minimum(day / 365.25, max_years)
    return lifetimes if lifetimes.size > 1 else float(lifetimes[0])


if __name__ == "__main__":
    result = simulate_decay(altitude_km=400,Cd=2.2,A_eff=10.0,mass=150,)
    print(f"Deorbit lifetime:  {result['lifetime_years']:.2f} years")
    print(f"Final altitude:  {result['altitudes'][-1]:.1f} km")
    print(f"Data points:  {len(result['altitudes'])}")
    result2 = simulate_decay(altitude_km=600, Cd=2.2, A_eff=10.0, mass=150)
    print(f"\n600 km test:")
    print(f"Deorbit lifetime: {result2['lifetime_years']:.2f} years")