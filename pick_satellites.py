"""
Pick real, re-entered CubeSats from GCAT and write them to satellites.csv.

Data from GCAT (J. McDowell, planet4589.org/space/gcat), CC-BY licence.
The rules below are fixed before any prediction is run, and the final choice is
random with a fixed seed, so nobody can pick only satellites that fit the model.
"""

import csv
import os
import random
import re
import urllib.request
from datetime import date

URL = "https://planet4589.org/space/gcat/tsv/cat/satcat.tsv"
CATALOG = "satcat.tsv"
OUTPUT = "satellites.csv"
PER_GROUP = 15
SEED = 42

# The whole flight must fit inside the window. Both windows are 4 years long.
GROUPS = {
    "quiet Sun": (date(2017, 1, 1), date(2020, 12, 31)),
    "active Sun": (date(2022, 1, 1), date(2025, 12, 31)),
}
MONTHS = {m: i + 1 for i, m in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}
NEEDED = ["Satcat", "Launch_Tag", "Type", "Name", "SDate", "DDate", "Status", "Motor",
          "Mass", "MassFlag", "Length", "Diameter", "Span", "ODate", "Perigee", "Apogee"]


def parse_date(text):
    """GCAT dates look like '2019 Mar  4 1210?'. Returns None if the day is missing."""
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
    """Return a satellites.csv row if this satellite passes every rule, else None."""
    if not row.get("Type", "").startswith("P"):       # payloads only
        return None
    if row["Status"].rstrip("?") != "R":              # R = natural decay, no deorbit burn
        return None
    if row["Motor"] not in ("", "-"):                 # no thrusters listed
        return None
    if "?" in row["MassFlag"]:                        # skip estimated masses
        return None
    mass, length, width = number(row["Mass"]), number(row["Length"]), number(row["Diameter"])
    perigee, apogee = number(row["Perigee"]), number(row["Apogee"])
    if None in (mass, length, width, perigee, apogee):
        return None
    if not (0.7 <= mass <= 15 and 0.08 <= width <= 0.25 and 0.08 <= length <= 0.4):
        return None
    span = number(row["Span"])
    if span and span > 1.5 * length:                  # fold-out parts make area uncertain
        return None
    if not row["Satcat"].isdigit():                   # must have a real tracking number
        return None
    if perigee < 380 or apogee > 430 or apogee - perigee > 40:   # same altitude band, nearly circular
        return None
    released, start, decay = (parse_date(row[c]) for c in ("SDate", "ODate", "DDate"))
    if None in (released, start, decay):
        return None
    if not 0 <= (start - released).days <= 60 or (decay - start).days < 60:
        return None
    # Average shadow of a tumbling box = surface area / 4
    area = (2 * width * width + 4 * width * length) / 4
    return {
        "name": row["Name"], "norad_id": row["Satcat"], "start_date": start.isoformat(),
        "start_altitude_km": round((perigee + apogee) / 2, 1), "decay_date": decay.isoformat(),
        "mass_kg": mass, "area_m2": round(area, 4), "source": "GCAT",
        "_batch": (row["Launch_Tag"], released), "_start": start, "_decay": decay,
    }


def main():
    if os.path.exists(OUTPUT):
        with open(OUTPUT, encoding="utf-8-sig") as f:
            if sum(1 for line in f if line.strip()) > 1:
                raise SystemExit(f"{OUTPUT} already has satellites. Rename it first to pick again.")

    found = [c for c in map(candidate, read_catalog()) if c]
    print(f"{len(found)} satellites pass every rule")
    rng = random.Random(SEED)
    chosen = []
    for group, (first, last) in GROUPS.items():
        pool = [c for c in found if c["_start"] >= first and c["_decay"] <= last]
        rng.shuffle(pool)
        batches, picks = set(), []
        for c in pool:                                # one satellite per release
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