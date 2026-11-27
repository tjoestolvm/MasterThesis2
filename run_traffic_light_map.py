"""
Chapter 2 map: the 13 production areas and their traffic-light colours for 2026.

Sources (fetched once into data/maps/, then reused):
    Production areas, with the colour decided for 2026 in the field 'status':
        Fiskeridirektoratet, map layer "Produksjonsområder" (Yggdrasil), data owner
        Nærings- og fiskeridepartementet, Norwegian Licence for Open Government Data (NLOD).
    Country outlines: Natural Earth 1:50m admin-0 countries (public domain).
The colours were checked against the ministry's decision of 19 June 2026 (green PO1, PO12,
PO13; red PO3; yellow the rest).

Usage:  python run_traffic_light_map.py [--refresh]
Writes: results/background/traffic_light_2026.pdf|png
"""
from __future__ import annotations

import argparse
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
from shapely.geometry import box as bbox
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent
MAPS = ROOT / "data" / "maps"
OUT = ROOT / "results" / "background"
AREAS = MAPS / "produksjonsomrader.geojson"
COUNTRIES = MAPS / "ne_50m_admin_0_countries.zip"
AREAS_URL = ("https://gis.fiskeridir.no/server/rest/services/Yggdrasil/"
             + urllib.parse.quote("Produksjonsområder") + "/FeatureServer/0/query?"
             + urllib.parse.urlencode(dict(where="1=1", outFields="id,name,status", outSR=25833,
                                           maxAllowableOffset=250, f="geojson")))
COUNTRIES_URL = "https://naciscdn.org/naturalearth/50m/cultural/ne_50m_admin_0_countries.zip"
CRS = "EPSG:25833"  # UTM zone 33N, the national map projection
WIDTH, HEIGHT = 3.9, 4.7  # inches, printed at this size
INK, MUTED, SEA, NORWAY, ABROAD = "#0b0b0b", "#52514e", "#ffffff", "#e6e5e1", "#f1f0ed"
COLOUR = {"grønn": "#8cc98f", "gul": "#f3d76b", "rød": "#e07a6f"}
LEGEND = [("grønn", "Green: capacity may grow by 6%"), ("gul", "Yellow: capacity unchanged"),
          ("rød", "Red: capacity cut by 6%")]
# Label position as a shift from the area's representative point (metres), where needed.
NUDGE = {2: (-30_000, -10_000), 1: (0, -25_000), 10: (-15_000, 10_000), 13: (10_000, -10_000)}


def fetch(refresh: bool = False) -> None:
    """Download the two source layers once."""
    MAPS.mkdir(parents=True, exist_ok=True)
    for url, path in ((AREAS_URL, AREAS), (COUNTRIES_URL, COUNTRIES)):
        if refresh or not path.exists():
            urllib.request.urlretrieve(url, path)


def figure() -> None:
    """Draw the production areas coloured by their 2026 status, numbered, with a key."""
    areas = gpd.read_file(AREAS).to_crs(CRS).sort_values("id")
    areas["id"] = areas["id"].astype(int)
    assert len(areas) == 13 and set(areas.status) <= set(COLOUR), areas[["id", "status"]]
    x0, y0, x1, y1 = areas.total_bounds
    pad = 40_000
    box = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
    # clip in degrees before projecting, so that large countries do not fold over the map
    land = gpd.read_file(f"zip://{COUNTRIES}").clip(bbox(0, 55, 40, 73)).to_crs(CRS)

    fig, ax = plt.subplots(figsize=(WIDTH, HEIGHT))
    fig.patch.set_facecolor(SEA)
    land[land.ADM0_A3 != "NOR"].plot(ax=ax, color=ABROAD, edgecolor="#d3d2cc", linewidth=.4)
    land[land.ADM0_A3 == "NOR"].plot(ax=ax, color=NORWAY, edgecolor="#bdbcb5", linewidth=.4)
    areas.plot(ax=ax, color=areas.status.map(COLOUR), edgecolor="white", linewidth=.8, alpha=.95)
    for row in areas.itertuples():
        p = row.geometry.representative_point()
        dx, dy = NUDGE.get(row.id, (0, 0))
        ax.text(p.x + dx, p.y + dy, str(row.id), ha="center", va="center", fontsize=8,
                fontweight="bold", color=INK)
    style = dict(transform=ax.transAxes, va="bottom", fontsize=6.8, color=INK, linespacing=1.35)
    ax.text(.585, .015, "\n".join(str(i) for i in areas.id), ha="right", fontweight="bold", **style)
    ax.text(.605, .015, "\n".join(areas.name), ha="left", **style)
    ax.legend(handles=[Patch(facecolor=COLOUR[s], edgecolor="none", label=t) for s, t in LEGEND],
              loc="upper left", fontsize=6.8, frameon=False, handlelength=1.2, borderaxespad=.2)
    ax.set_xlim(box[0], box[2])
    ax.set_ylim(box[1], box[3])
    ax.set_aspect("equal")
    ax.set_axis_off()
    fig.subplots_adjust(0, 0, 1, 1)
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"traffic_light_2026.{ext}", dpi=300, facecolor=SEA)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--refresh", action="store_true", help="download the source layers again")
    fetch(parser.parse_args().refresh)
    figure()
    print(f"Wrote {OUT.relative_to(ROOT)}/traffic_light_2026.pdf|png")


if __name__ == "__main__":
    main()
