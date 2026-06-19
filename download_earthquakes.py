"""
Download earthquake data from the USGS Search Earthquake Catalog (FDSNws event service)
for all earthquakes within Myanmar from 2025-03-28 to present, and export as GeoJSON.

API: https://earthquake.usgs.gov/fdsnws/event/1/query
"""

import json
import time
import sys
import requests

# --- Configuration ----------------------------------------------------------

# Search bounding box covering Myanmar (approximate national extent).
# lon/lat taken to comfortably enclose the country so no events are missed.
MIN_LON, MAX_LON = 92.0, 102.0
MIN_LAT, MAX_LAT = 9.0,  29.0

START_TIME = "2025-03-28T00:00:00"     # 2025-03-28 onward (Sagaing M7.7 event day)
END_TIME   = "2026-06-19T23:59:59"     # present date (today)

OUTPUT_FILE = "myanmar_earthquakes_usgs.geojson"

USGS_QUERY_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"


def fetch_earthquakes():
    """Query the USGS FDSN event service and return the parsed GeoJSON dict."""
    params = {
        "format": "geojson",
        "starttime": START_TIME,
        "endtime": END_TIME,
        "minlongitude": MIN_LON,
        "maxlongitude": MAX_LON,
        "minlatitude": MIN_LAT,
        "maxlatitude": MAX_LAT,
        "minmagnitude": 2.5,   # catalog completeness threshold for the region
        "orderby": "time-asc",
    }

    headers = {
        "User-Agent": "EarthquakeDashboard/1.0 (educational GIS project)"
    }

    print("Querying USGS Search Earthquake Catalog (FDSNws) ...")
    print("  URL    :", USGS_QUERY_URL)
    print("  Window :", START_TIME, "->", END_TIME)
    print("  Bounds : lon[%.1f, %.1f] lat[%.1f, %.1f]"
          % (MIN_LON, MAX_LON, MIN_LAT, MAX_LAT))

    attempt = 0
    while True:
        attempt += 1
        try:
            resp = requests.get(USGS_QUERY_URL, params=params,
                                headers=headers, timeout=120)
            resp.raise_for_status()
            data = resp.json()
            return data
        except requests.exceptions.HTTPError as e:
            # USGS may return 503 / rate-limit on rare occasions -> back off
            if resp.status_code in (429, 500, 502, 503, 504) and attempt <= 6:
                wait = 10 * attempt
                print(f"  HTTP {resp.status_code} - retrying in {wait}s "
                      f"(attempt {attempt}/6)")
                time.sleep(wait)
                continue
            print("HTTP error:", e, file=sys.stderr)
            print("Response body:", resp.text[:500], file=sys.stderr)
            raise
        except requests.exceptions.RequestException as e:
            if attempt <= 6:
                wait = 10 * attempt
                print(f"  Network error - retrying in {wait}s "
                      f"(attempt {attempt}/6): {e}")
                time.sleep(wait)
                continue
            raise


def main():
    data = fetch_earthquakes()

    feats = data.get("features", [])
    print(f"\nRetrieved {len(feats)} earthquake features from USGS.")

    # Sanity-check the geometry of each feature (must be a Point for events).
    valid = []
    bad = 0
    for f in feats:
        g = f.get("geometry")
        if (g and isinstance(g, dict)
                and g.get("type") == "Point"
                and isinstance(g.get("coordinates"), list)
                and len(g["coordinates"]) >= 2):
            # Normalise coords to [lon, lat, depth]
            c = g["coordinates"]
            if len(c) == 2:
                c = [float(c[0]), float(c[1]), 0.0]
            else:
                c = [float(c[0]), float(c[1]), float(c[2])]
            g["coordinates"] = c
            valid.append(f)
        else:
            bad += 1
    if bad:
        print(f"Skipped {bad} feature(s) with non-Point/invalid geometry.")

    # Pull a couple of quick stats for the console log.
    mags = [f["properties"].get("mag")
            for f in valid
            if f.get("properties", {}).get("mag") is not None]
    if mags:
        print(f"  Magnitude range: {min(mags):.1f} - {max(mags):.1f}")
        print(f"  Largest event  : M{max(mags):.1f}")

    out = {
        "type": "FeatureCollection",
        "metadata": {
            "title": "Myanmar Earthquakes (USGS Search Earthquake Catalog)",
            "source": "USGS Earthquake Hazards Program - FDSNws event service",
            "url": USGS_QUERY_URL,
            "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "start": START_TIME,
            "end": END_TIME,
            "count": len(valid),
        },
        "features": valid,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))

    print(f"\nWrote {len(valid)} features to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
