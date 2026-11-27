"""
Chapter 2 map: the 13 production areas and their traffic-light colours for 2026.

Sources (fetched once into data/maps/, then reused):
    Production areas, with the colour decided for 2026 in the field 'status':
        Fiskeridirektoratet, map layer "Produksjonsområder" (Yggdrasil), data owner
        Nærings- og fiskeridepartementet, Norwegian Licence for Open Government Data (NLOD).
    Country outline of Norway: Natural Earth 1:10m admin-0 countries (public domain).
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
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent
MAPS = ROOT / "data" / "maps"
OUT = ROOT / "results" / "background"
AREAS = MAPS / "produksjonsomrader.geojson"
COUNTRIES = MAPS / "ne_10m_admin_0_countries.zip"
AREAS_URL = ("https://gis.fiskeridir.no/server/rest/services/Yggdrasil/"
             + urllib.parse.quote("Produksjonsområder") + "/FeatureServer/0/query?"
             + urllib.parse.urlencode(dict(where="1=1", outFields="id,name,status", outSR=25833,
                                           maxAllowableOffset=250, f="geojson")))
COUNTRIES_URL = "https://naturalearth.s3.amazonaws.com/10m_cultural/ne_10m_admin_0_countries.zip"
CRS = "EPSG:3035"  # Lambert azimuthal equal-area, Europe
WIDTH = 2.85  # inches: the printed width, set beside the text in Chapter 2
SEA, LAND, COAST = "#e4ecf1", "#ffffff", "#7a7f85"
COLOUR = {"grønn": "#6fae7b", "gul": "#e8c95a", "rød": "#d36b6b"}
LEGEND = [("grønn", "Green: may be offered growth"), ("gul", "Yellow: capacity unchanged"),
          ("rød", "Red: capacity cut by 6%")]


def fetch(refresh: bool = False) -> None:
    """Download the two source layers once."""
    MAPS.mkdir(parents=True, exist_ok=True)
    for url, path in ((AREAS_URL, AREAS), (COUNTRIES_URL, COUNTRIES)):
        if refresh or not path.exists():
            urllib.request.urlretrieve(url, path)


def figure() -> None:
    """Production areas in the colour of their 2026 status, land shaded over them, numbered."""
    areas = gpd.read_file(AREAS).to_crs(CRS).sort_values("id")
    areas["id"] = areas["id"].astype(int)
    assert len(areas) == 13 and set(areas.status) <= set(COLOUR), areas[["id", "status"]]
    world = gpd.read_file(f"zip://{COUNTRIES}")
    norway = world[world.ADMIN.eq("Norway")].to_crs(CRS)
    x0, y0, x1, y1 = areas.total_bounds
    xlim, ylim = (x0 - 120_000, x1 + 80_000), (y0 - 80_000, y1 + 80_000)
    height = WIDTH * (ylim[1] - ylim[0]) / (xlim[1] - xlim[0])

    with plt.rc_context({"font.family": "serif", "font.size": 7}):
        fig, ax = plt.subplots(figsize=(WIDTH, height))
        ax.set_facecolor(SEA)
        areas.plot(ax=ax, color=areas.status.map(COLOUR), edgecolor="none")
        norway.plot(ax=ax, color=LAND, alpha=.55, edgecolor="none")  # land paler than the sea
        norway.boundary.plot(ax=ax, color=COAST, linewidth=.2)
        areas.boundary.plot(ax=ax, color="white", linewidth=.7)
        for row in areas.itertuples():
            p = row.geometry.representative_point()
            ax.text(p.x, p.y, str(row.id), ha="center", va="center", fontsize=7.5, fontweight="bold")
        ax.legend(handles=[Patch(color=COLOUR[s], label=label) for s, label in LEGEND],
                  loc="upper left", frameon=True, facecolor="white", edgecolor="#cccccc",
                  fontsize=6, title="Traffic light 2026", title_fontsize=6.5, handlelength=1.2)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_edgecolor("#bbbbbb")
            spine.set_linewidth(.6)
        fig.subplots_adjust(0, 0, 1, 1)
        OUT.mkdir(parents=True, exist_ok=True)
        for ext in ("pdf", "png"):
            fig.savefig(OUT / f"traffic_light_2026.{ext}", dpi=300)
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--refresh", action="store_true", help="download the source layers again")
    fetch(parser.parse_args().refresh)
    figure()
    print(f"Wrote {OUT.relative_to(ROOT)}/traffic_light_2026.pdf|png")


if __name__ == "__main__":
    main()
