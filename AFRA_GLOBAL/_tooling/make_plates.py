#!/usr/bin/env python3
"""Render Atlas infographic plates from licensed data.

Every chart is produced through brand.chart(), which refuses to render without a
complete Source (publisher, series, vintage, licence). The provenance is read
from the ingested payload, not supplied by hand - so a plate cannot be produced
from data that did not come through the licensed ingest.

Usage:
    python AFRA_GLOBAL/_tooling/make_plates.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "34_Data" / "licensed"
OUT = ROOT / "18_Atlas" / "plates"

AFRICA = {
    "DZA", "AGO", "BEN", "BWA", "BFA", "BDI", "CPV", "CMR", "CAF", "TCD", "COM",
    "COD", "COG", "CIV", "DJI", "EGY", "GNQ", "ERI", "SWZ", "ETH", "GAB", "GMB",
    "GHA", "GIN", "GNB", "KEN", "LSO", "LBR", "LBY", "MDG", "MWI", "MLI", "MRT",
    "MUS", "MAR", "MOZ", "NAM", "NER", "NGA", "RWA", "STP", "SEN", "SYC", "SLE",
    "SOM", "ZAF", "SSD", "SDN", "TZA", "TGO", "TUN", "UGA", "ZMB", "ZWE",
}


def load(series: str) -> dict:
    p = STORE / f"{series}.json"
    if not p.exists():
        raise FileNotFoundError(
            f"{series} not ingested. Run ingest_atlas.py first - a plate may not "
            f"be built from data that did not come through the licensed ingest."
        )
    return json.loads(p.read_text(encoding="utf-8"))


def source_of(payload: dict) -> brand.Source:
    """Provenance comes from the payload; it is never hand-written here."""
    return brand.Source(
        publisher=payload["publisher"],
        series=payload["series_id"],
        vintage=payload["vintage"],
        licence=payload["licence"],
    )


def latest_by_country(payload: dict, iso_filter: set[str] | None = None
                      ) -> dict[str, tuple[int, float]]:
    best: dict[str, tuple[int, float]] = {}
    for r in payload["data"]:
        iso, yr, val = r["iso3"], r["year"], r["value"]
        if not iso or yr is None or val is None:
            continue
        if iso_filter and iso not in iso_filter:
            continue
        if iso not in best or yr > best[iso][0]:
            best[iso] = (yr, val)
    return best


def _finish(fig, ax, title: str, subtitle: str, src: brand.Source, name: str) -> Path:
    # Subtitle sits above the axes, so the title must clear it as well as itself.
    ax.set_title(title, fontsize=13, fontweight="bold", loc="left",
                 pad=34 if subtitle else 14)
    if subtitle:
        ax.text(0, 1.028, subtitle, transform=ax.transAxes, fontsize=8.5,
                color=brand.HEX["muted"], style="italic", va="bottom")
    fig.text(0.005, -0.012, src.caption(), fontsize=6.4,
             color=brand.HEX["muted"], ha="left", va="top")
    fig.text(0.005, -0.045,
             "Missing data shown as missing; no value interpolated or estimated.",
             fontsize=6.4, color=brand.HEX["muted"], ha="left", va="top")
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f"{name}.png"
    fig.savefig(p, bbox_inches="tight", pad_inches=0.34)
    plt.close(fig)
    return p


@brand.chart
def plate_population(payload: dict, *, source: brand.Source, top: int = 20) -> Path:
    """Most populous African countries, latest available year per country."""
    data = latest_by_country(payload, AFRICA)
    rows = sorted(data.items(), key=lambda kv: kv[1][1], reverse=True)[:top]
    names = _names(payload)

    fig, ax = plt.subplots(figsize=(9.2, 6.4))
    labels = [f"{names.get(i, i)}" for i, _ in rows]
    vals = [v for _, (_, v) in rows]
    years = {y for _, (y, _) in rows}

    bars = ax.barh(range(len(rows)), vals, color=brand.HEX["forest"], height=0.72)
    bars[0].set_color(brand.HEX["gold"])
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(labels, fontsize=8.2)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x / 1e6:,.0f}M"))
    ax.set_xlabel("Population", fontsize=8.5)
    ax.grid(axis="y", visible=False)

    yr = f"{min(years)}\u2013{max(years)}" if len(years) > 1 else str(next(iter(years)))
    return _finish(fig, ax, f"Africa \u2014 {top} most populous countries",
                   f"Latest available year per country ({yr}). "
                   f"{len(data)} African countries with data.",
                   source, "africa_population")


@brand.chart
def plate_life_expectancy(payload: dict, *, source: brand.Source) -> Path:
    """Distribution of life expectancy, Africa against the rest of the world."""
    data = latest_by_country(payload)
    afr = [v for i, (_, v) in data.items() if i in AFRICA]
    row = [v for i, (_, v) in data.items() if i not in AFRICA]

    fig, ax = plt.subplots(figsize=(9.2, 5.0))
    ax.hist([row, afr], bins=18, stacked=False,
            color=[brand.HEX["line"], brand.HEX["forest"]],
            label=[f"Rest of world (n={len(row)})", f"Africa (n={len(afr)})"])
    ax.set_xlabel("Life expectancy at birth (years)", fontsize=8.5)
    ax.set_ylabel("Countries", fontsize=8.5)
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="x", visible=False)

    return _finish(fig, ax, "Life expectancy at birth",
                   "Latest available year per country. Countries without data are "
                   "excluded, not imputed.",
                   source, "life_expectancy")


@brand.chart
def plate_gdp_per_capita(payload: dict, *, source: brand.Source, top: int = 20) -> Path:
    """GDP per capita, lowest-ranked countries with data."""
    data = latest_by_country(payload)
    rows = sorted(data.items(), key=lambda kv: kv[1][1])[:top]
    names = _names(payload)

    fig, ax = plt.subplots(figsize=(9.2, 6.4))
    labels = [names.get(i, i) for i, _ in rows]
    vals = [v for _, (_, v) in rows]
    ax.barh(range(len(rows)), vals, color=brand.HEX["copper"], height=0.72)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(labels, fontsize=8.2)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"${x:,.0f}"))
    ax.set_xlabel("GDP per capita (current US$)", fontsize=8.5)
    ax.grid(axis="y", visible=False)

    return _finish(fig, ax, f"Lowest GDP per capita \u2014 {top} countries",
                   f"Latest available year per country. {len(data)} countries with "
                   f"data; the remainder are not shown rather than shown as zero.",
                   source, "gdp_per_capita_lowest")


@brand.chart
def plate_coverage(payload: dict, *, source: brand.Source) -> Path:
    """Honest coverage plate: what the licensed data does and does not reach."""
    have = {i for i in latest_by_country(payload)}
    afr_have = len(have & AFRICA)
    afr_missing = len(AFRICA) - afr_have

    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    cats = ["African countries\nwith data", "African countries\nwithout data"]
    vals = [afr_have, afr_missing]
    bars = ax.bar(cats, vals, color=[brand.HEX["forest"], brand.MISSING_FILL],
                  width=0.52, edgecolor=brand.HEX["line"])
    bars[1].set_hatch(brand.MISSING_HATCH)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.6, str(v),
                ha="center", fontsize=10, fontweight="bold",
                color=brand.HEX["ink"])
    ax.set_ylabel("Countries", fontsize=8.5)
    ax.set_ylim(0, max(vals) * 1.2)
    ax.grid(axis="x", visible=False)

    return _finish(fig, ax, "Data coverage \u2014 Africa",
                   f"Series {payload['series_id']}. Absence is shown as absence, "
                   f"never as zero (Charter ATL-08).",
                   source, "coverage_africa")


def _names(payload: dict) -> dict[str, str]:
    return {r["iso3"]: r["country"] for r in payload["data"] if r["iso3"]}


def main() -> int:
    brand.apply_mpl_theme()
    built, failed = [], []

    jobs = [
        ("SP.POP.TOTL", plate_population),
        ("SP.DYN.LE00.IN", plate_life_expectancy),
        ("NY.GDP.PCAP.CD", plate_gdp_per_capita),
        ("SP.POP.TOTL", plate_coverage),
    ]
    for series, fn in jobs:
        try:
            payload = load(series)
            p = fn(payload, source=source_of(payload))
            built.append(p)
            print(f"OK   {p.name:<28} from {series}")
        except brand.UnsourcedChartError as e:
            failed.append((fn.__name__, str(e)))
            print(f"FAIL {fn.__name__}: refused - {e}")
        except (FileNotFoundError, KeyError) as e:
            failed.append((fn.__name__, str(e)))
            print(f"FAIL {fn.__name__}: {e}")

    print(f"\nplates: {len(built)} built, {len(failed)} failed")
    print(f"output: {OUT.relative_to(ROOT.parent)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
