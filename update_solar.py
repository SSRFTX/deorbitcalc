"""
Rebuild solar_activity.csv from CelesTrak's space weather file.

1. Download "CSV starting 1957 Oct 01" (SW-All.csv) from celestrak.org/SpaceData
2. Put it in this folder
3. Run: python update_solar.py
"""
import csv
import sys

FIRST_DATE = "2005-01-01"
MEASURED = ("OBS", "INT") 

source = sys.argv[1] if len(sys.argv) > 1 else "SW-All.csv"
with open(source, newline="") as f:
    rows = [r for r in csv.DictReader(f)
            if r["DATE"] >= FIRST_DATE and r["F10.7_OBS"] and r["F10.7_OBS_CENTER81"]]

with open("solar_activity.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow(["date", "f107", "f107_81day", "ap", "type"])
    for r in rows:
        kind = "observed" if r["F10.7_DATA_TYPE"] in MEASURED else "predicted"
        out.writerow([r["DATE"], r["F10.7_OBS"], r["F10.7_OBS_CENTER81"], r["AP_AVG"], kind])

measured = [r["DATE"] for r in rows if r["F10.7_DATA_TYPE"] in MEASURED]
print(f"Saved {len(rows)} rows, {rows[0]['DATE']} to {rows[-1]['DATE']}")
print(f"Measured up to {measured[-1]}, forecast after that")