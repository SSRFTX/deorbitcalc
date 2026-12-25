import csv
import os
from datetime import date, timedelta
from functools import lru_cache

import numpy as np

ATMOSPHERE_TABLE = [
    (0,    1.225,         7.249),
    (100,  5.297e-7,      5.877),
    (150,  2.070e-9,      7.263),
    (200,  2.789e-10,    11.397),
    (250,  7.248e-11,    16.045),
    (300,  2.418e-11,    22.523),
    (350,  9.518e-12,    29.740),
    (400,  3.725e-12,    37.105),
    (450,  1.585e-12,    45.546),
    (500,  6.967e-13,    53.628),
    (600,  1.454e-13,    53.298),
    (700,  3.614e-14,    58.515),
    (800,  1.170e-14,    60.828),
    (900,  5.245e-15,    63.822),
    (1000, 3.019e-15,    71.835),
]

def get_density(altitude_km):
    if altitude_km < 0:
        raise ValueError("Altitude cannot be negative")
    if altitude_km > 1000:
        return 0.0
    for i in range(len(ATMOSPHERE_TABLE) - 1):
        alt_base, rho_base, H = ATMOSPHERE_TABLE[i]
        alt_next = ATMOSPHERE_TABLE[i+1][0]
        if altitude_km < alt_next:
            return rho_base * np.exp(-(altitude_km - alt_base) / H)
    alt_base, rho_base, H = ATMOSPHERE_TABLE[-1]
    return rho_base


# ---------------------------------------------------------------------------
# Solar activity
#
# The table above never changes, but the real upper atmosphere does. An active
# Sun heats it, it expands, and drag at a given altitude goes up. The functions
# below use NRLMSIS 2.1, a standard atmosphere model, with real solar data.
#
# solar_activity.csv comes from CelesTrak (celestrak.org/SpaceData):
#   f107        solar radio flux, the usual measure of how active the Sun is
#   f107_81day  the same, averaged over 81 days
#   ap          geomagnetic activity (solar storms)
# ---------------------------------------------------------------------------

SOLAR_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "solar_activity.csv")
SOLAR_ALTITUDES = np.arange(120.0, 1001.0, 10.0)
DAYS_PER_BIN = 3        # one density profile for every 3 days
EQUATOR_BULGE = 21.4    # km: Earth is this much wider at the equator than the poles
DEFAULT_AP = 10.0       # used for future months, where no ap forecast is given


@lru_cache(maxsize=1)
def load_solar_activity():
    """Daily f107, f107_81day and ap. Gaps between monthly forecasts are filled in."""
    with open(SOLAR_FILE, newline="") as f:
        rows = list(csv.DictReader(f))
    first = date.fromisoformat(rows[0]["date"])
    day = np.array([(date.fromisoformat(r["date"]) - first).days for r in rows])
    every_day = np.arange(day[-1] + 1)
    observed = [r["date"] for r in rows if r["type"] == "observed"]
    return {
        "first": first,
        "last": first + timedelta(days=int(day[-1])),
        "last_observed": date.fromisoformat(observed[-1]),
        "f107": np.interp(every_day, day, [float(r["f107"]) for r in rows]),
        "f107a": np.interp(every_day, day, [float(r["f107_81day"]) for r in rows]),
        "ap": np.interp(every_day, day, [float(r["ap"] or DEFAULT_AP) for r in rows]),
    }


@lru_cache(maxsize=64)
def _density_for_year(year, inclination):
    """
    Log density for one year: one row per 3-day bin, one column per altitude.

    Density also depends on latitude and time of day, so we average over 48
    points: 8 places around the orbit at 6 local times.
    """
    import pymsis    # only needed here, so the rest of the app runs without it

    solar = load_solar_activity()
    bins = range(0, 366, DAYS_PER_BIN)
    angle = np.radians(np.arange(8) * 45.0 + 22.5)
    latitude = np.degrees(np.arcsin(np.sin(np.radians(inclination)) * np.sin(angle)))
    local_time = np.arange(6) * 4.0 + 2.0
    lat, lst = (x.ravel() for x in np.meshgrid(latitude, local_time))

    dates, f107, f107a, ap = [], [], [], []
    for b in bins:
        middle = date(year, 1, 1) + timedelta(days=b + DAYS_PER_BIN // 2)
        i = (middle - solar["first"]).days
        if i < 2 or middle >= solar["last"]:
            raise ValueError(f"No solar data for {middle}")
        window = slice(i - 1, i + 2)
        dates.append(np.datetime64(middle, "h"))
        f107.append(solar["f107"][i - 2:i + 1].mean())    # the model wants the day before
        f107a.append(solar["f107a"][window].mean())
        ap.append(solar["ap"][window].mean())

    # Order the points so altitude changes fastest. The model reuses its work
    # between points at the same time and place, which makes this much faster.
    n_alt, n_place = len(SOLAR_ALTITUDES), len(lat)
    # Height above the ground is larger away from the equator
    bulge = EQUATOR_BULGE * np.sin(np.radians(lat)) ** 2
    heights = (bulge[:, None] + SOLAR_ALTITUDES[None, :]).ravel()
    per_bin = n_place * n_alt
    out = pymsis.calculate(
        np.repeat(np.array(dates), per_bin),
        np.tile(np.repeat(lst * 15.0, n_alt), len(bins)),        # at 00:00 UTC
        np.tile(np.repeat(lat, n_alt), len(bins)),
        np.tile(heights, len(bins)),
        np.repeat(f107, per_bin), np.repeat(f107a, per_bin),
        np.repeat(np.array(ap)[:, None], 7, axis=1).repeat(per_bin, axis=0),
        version=2.1, geomagnetic_activity=1,
    )
    density = np.asarray(out)[..., 0].reshape(len(bins), n_place, n_alt).mean(axis=1)
    return np.log(density)


class SolarAtmosphere:
    """Air density by altitude and by days since start_date."""

    def __init__(self, start_date, years, inclination=51.6):
        self.start = start_date
        end = start_date + timedelta(days=int(years * 365.25) + 5)
        self.end = min(end, date(load_solar_activity()["last"].year, 1, 1) - timedelta(days=8))
        days, tables = [], []
        for year in range(start_date.year, self.end.year + 1):
            offset = (date(year, 1, 1) - start_date).days + DAYS_PER_BIN / 2
            n_days = (date(year + 1, 1, 1) - date(year, 1, 1)).days
            keep = [b for b in range(0, 366, DAYS_PER_BIN) if b + 1 < n_days
                    and date(year, 1, 1) + timedelta(days=b) <= self.end + timedelta(days=6)]
            table = _density_for_year(year, inclination) if len(keep) else None
            days.append(offset + np.array(keep, dtype=float))
            tables.append(table[: len(keep)])
        self.days = np.concatenate(days)
        self.log_density = np.vstack(tables)
        self.max_days = (self.end - start_date).days

    def density(self, altitude_km, day):
        """kg/m^3. Both inputs can be numpy arrays of the same shape."""
        h = np.clip((np.asarray(altitude_km) - 120.0) / 10.0, 0, len(SOLAR_ALTITUDES) - 1.001)
        t = np.clip(np.interp(day, self.days, np.arange(len(self.days))), 0, len(self.days) - 1.001)
        i, j = t.astype(int), h.astype(int)
        u, v = t - i, h - j
        L = self.log_density
        return np.exp((1 - u) * ((1 - v) * L[i, j] + v * L[i, j + 1])
                      + u * ((1 - v) * L[i + 1, j] + v * L[i + 1, j + 1]))


if __name__ == "__main__":
    print("Altitude (km) | Fixed table | Quiet Sun (Jul 2019) | Active Sun (Oct 2024)")
    print("-" * 76)
    quiet = SolarAtmosphere(date(2019, 7, 1), 0.1)
    active = SolarAtmosphere(date(2024, 10, 1), 0.1)
    for alt in [200, 300, 400, 500, 600]:
        q, a = (float(x.density(np.array([alt]), np.array([15.0]))[0]) for x in (quiet, active))
        print(f"    {alt:>6}    | {get_density(alt):.3e}   | {q:.3e}            | {a:.3e}")