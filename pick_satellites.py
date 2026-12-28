"""
Pick real, re-entered CubeSats from GCAT and write them to satellites.csv.

Data from GCAT (J. McDowell, planet4589.org/space/gcat), CC-BY licence.
The rules below are fixed before any prediction is run, and the final choice is
random with a fixed seed, so nobody can pick only satellites that fit the model.

    python pick_satellites.py           380 to 430 km  -> satellites.csv
    python pick_satellites.py --high    450 to 550 km  -> satellites_high.csv
"""

import csv
import os
import random
import re
import sys
import urllib.request
from datetime import date

URL = "https://planet4589.org/space/gcat/tsv/cat/satcat.tsv"
CATALOG = "satcat.tsv"
PER_GROUP = 15
SEED = 42
HIGH = "--high" in sys.argv
if HIGH:
    OUTPUT = "satellites_high.csv"
    LOWEST, HIGHEST = 450, 550
    # Released by the end of 2018, so nearly all have had time to come down.
    # Picking recent ones would only find those that fell unusually fast.
    FIRST, LAST = date(2006, 1, 1), date(2018, 12, 31)
    GROUPS = {
        "450-500 km": lambda c: c["start_altitude_km"] < 500,
        "500-550 km": lambda c: c["start_altitude_km"] >= 500,
    }
else:
    OUTPUT = "satellites.csv"
    LOWEST, HIGHEST = 380, 430
    FIRST, LAST = date(2017, 1, 1), date(2025, 12, 31)
    GROUPS = {
        "quiet Sun": lambda c: c["_decay"] <= date(2020, 12, 31),
        "active Sun": lambda c: c["_start"] >= date(2022, 1, 1) and c["_decay"] <= date(2025, 12, 31),
    }
MONTHS = {m: i + 1 for i, m in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
NEEDED = ["Satcat", "Launch_Tag", "Type", "Name", "SDate", "DDate", "Status", "Motor",
          "Mass", "MassFlag", "Length", "Diameter", "Span", "ODate", "Perigee", "Apogee", "Inc"]


def parse_date(text):
    match = re.match(r"(\d{4}) ([A-Z][a-z]{2})\s+(\d{1,2})(?!\d)", text.strip())
    if not match or match.group(2) not in MONTHS:
        return None
    return date(int(match.group(1)), MONTHS[match.group(2)], int(match.group(3)))


def number(text):
    try:
        return float(text)
    except ValueError:
        return None


def read_catalog():
    if not os.path.exists(CATALOG):
        print("Downloading the GCAT catalog (once)...")
        request = urllib.request.Request(URL, headers={"User-Agent": "DeorbitCalc student project"})
        with urllib.request.urlopen(request, timeout=120) as response:
            data = response.read()
        with open(CATALOG, "wb") as f:
            f.write(data)
    with open(CATALOG, encoding="utf-8", errors="replace") as f:
        header = [h.strip() for h in f.readline().lstrip("#").rstrip("\n").split("\t")]
        missing = [c for c in NEEDED if c not in header]
        if missing:
            raise SystemExit(f"Columns not found: {missing}\nColumns in file: {header}")
        for line in f:
            if not line.startswith("#"):
                yield dict(zip(header, (v.strip() for v in line.rstrip("\n").split("\t"))))


def candidate(row):
    """The satellite's details if it passes every rule, otherwise None."""
    if not row.get("Type", "").startswith("P"):
        return None
    in_orbit = row["Status"].rstrip("?") == "O"
    if row["Status"].rstrip("?") != "R" and not in_orbit:
        return None
    if row["Motor"] not in ("", "-"):           
        return None
    if "?" in row["MassFlag"]:                 
        return None
    mass, length, width = number(row["Mass"]), number(row["Length"]), number(row["Diameter"])
    perigee, apogee = number(row["Perigee"]), number(row["Apogee"])
    inclination = number(row["Inc"])
    if None in (mass, length, width, perigee, apogee) or (HIGH and inclination is None):
        return None
    if not (0.7 <= mass <= 15 and 0.08 <= width <= 0.25 and 0.08 <= length <= 0.4):
        return None
    span = number(row["Span"])
    if span and span > 1.5 * length:          
        return None
    if not row["Satcat"].isdigit():                
        return None
    if perigee < LOWEST or apogee > HIGHEST or apogee - perigee > 40: 
        return None
    released, start, decay = (parse_date(row[c]) for c in ("SDate", "ODate", "DDate"))
    if None in (released, start) or not FIRST <= start <= LAST:
        return None
    if not 0 <= (start - released).days <= 60:
        return None
    if not in_orbit and (decay is None or (decay - start).days < 60):
        return None
    area = (2 * width * width + 4 * width * length) / 4
    return {
        "name": row["Name"], "norad_id": row["Satcat"], "start_date": start.isoformat(),
        "start_altitude_km": round((perigee + apogee) / 2, 1), "decay_date": "" if in_orbit else decay.isoformat(),
        "mass_kg": mass, "area_m2": round(area, 4), "source": "GCAT",
        "inclination_deg": "" if inclination is None else inclination, "_in_orbit": in_orbit,
        "_batch": (row["Launch_Tag"], released), "_start": start, "_decay": decay,
    }


def main():
    if os.path.exists(OUTPUT):
        with open(OUTPUT, encoding="utf-8-sig") as f:
            if sum(1 for line in f if line.strip()) > 1:
                raise SystemExit(f"{OUTPUT} already has satellites. Rename it first to pick again.")

    passed = [c for c in map(candidate, read_catalog()) if c]
    found = [c for c in passed if not c["_in_orbit"]]
    print(f"{len(found)} satellites pass every rule and have re-entered")
    print(f"{len(passed) - len(found)} more pass every other rule but are still in orbit")
    rng = random.Random(SEED)
    chosen = []
    for group, belongs in GROUPS.items():
        pool = [c for c in found if belongs(c)]
        rng.shuffle(pool)
        batches, picks = set(), []
        for c in pool:                             
            if c["_batch"] not in batches and len(picks) < PER_GROUP:
                batches.add(c["_batch"])
                picks.append(c)
        print(f"\n{group}: {len(pool)} available, {len(picks)} chosen")
        for c in picks:
            c["source"] = f"GCAT ({group})"
            print(f"  {c['norad_id']:<7}{c['name'][:24]:<26}{c['start_altitude_km']:>6} km"
                  f"  {c['start_date']} to {c['decay_date']}")
        chosen += picks

    fields = [k for k in found[0] if not k.startswith("_")] if found else []
    if not chosen:
        raise SystemExit("Nothing chosen, so no file was written.")
    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(chosen)
    print(f"\nWrote {len(chosen)} satellites to {OUTPUT}")


if __name__ == "__main__":
    main()