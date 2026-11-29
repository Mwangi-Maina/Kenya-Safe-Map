"""Data loading and aggregation for the KenyaSafeMap public-data dashboard.

These figures represent recorded reports, not true crime prevalence or safety risk.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd
import requests

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
COUNTY_DATA = "knbs_kenya_county_reported_crime_2021_2025.csv"
NATIONAL_TOTALS = "knbs_kenya_national_crime_totals_2021_2025.csv"
NATIONAL_CATEGORIES = "knbs_kenya_national_crime_categories_2021_2025.csv"
SPECIAL_COMMANDS = "knbs_kenya_special_police_commands_2021_2025.csv"

BOUNDARY_SOURCE = (
    "https://wwfke-giscoe.wwfkenya.org/arcgis/rest/services/"
    "Basedata_Kenya/KenyaCountyBoundary/MapServer/0/query"
)


def county_key(name: Any) -> str:
    """Normalise county naming variants used by KNBS and boundary suppliers."""
    txt = unicodedata.normalize("NFKD", str(name))
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    txt = txt.lower().replace("&", "and")
    txt = re.sub(r"[^a-z0-9]", "", txt)
    aliases = {
        "nairobicity": "nairobi", "taitataveta": "taitataveta",
        "elgeyomarakwet": "elgeyomarakwet", "tharakanithi": "tharakanithi",
        "homabay": "homabay", "muranga": "muranga",
    }
    return aliases.get(txt, txt)


def load_tables() -> dict[str, pd.DataFrame]:
    tables = {
        "counties": pd.read_csv(DATA / COUNTY_DATA),
        "totals": pd.read_csv(DATA / NATIONAL_TOTALS),
        "categories": pd.read_csv(DATA / NATIONAL_CATEGORIES),
        "special": pd.read_csv(DATA / SPECIAL_COMMANDS),
    }
    tables["counties"]["county_key"] = tables["counties"]["county"].map(county_key)
    for df in tables.values():
        for column in ("year", "incidents"):
            values = pd.to_numeric(df[column], errors="raise")
            if values.isna().any() or values.mod(1).ne(0).any():
                raise ValueError(f"{column} must contain finite whole numbers")
            df[column] = values.astype(int)
        if df["incidents"].lt(0).any():
            raise ValueError("Negative incident count found")
    validate_tables(tables)
    return tables


def validate_tables(tables: dict[str, pd.DataFrame]) -> None:
    """Stop if records or reconciled annual totals appear corrupted."""
    counties = tables["counties"]
    totals = tables["totals"]
    categories = tables["categories"]
    special = tables["special"]
    years = sorted(totals.year.unique())
    if years != [2021, 2022, 2023, 2024, 2025]:
        raise ValueError(f"Unexpected years: {years}")
    if len(counties) != 235 or counties.county_key.nunique() != 47:
        raise ValueError("Expected 47 county command labels x 5 years = 235 rows")
    if counties.groupby(["year", "county_key"]).size().ne(1).any():
        raise ValueError("Expected exactly one row per county and year")
    for name, label in (("counties", "county_key"), ("categories", "category"),
                        ("special", "command_station")):
        frame = tables[name]
        if frame[label].isna().any() or frame[label].astype(str).str.strip().eq("").any():
            raise ValueError(f"Missing labels in {name}")
        if frame.duplicated(["year", label]).any():
            raise ValueError(f"Duplicate annual records in {name}")
        expected_labels = set(frame[label])
        if set(frame.year) != set(years) or any(
            set(group[label]) != expected_labels for _, group in frame.groupby("year")
        ):
            raise ValueError(f"Incomplete annual coverage in {name}")
    if totals.year.duplicated().any():
        raise ValueError("Duplicate national annual totals")
    national = totals.set_index("year")["incidents"].sort_index()
    from_categories = categories.groupby("year")["incidents"].sum().sort_index()
    from_counties = counties.groupby("year")["incidents"].sum().sort_index()
    from_special = special.groupby("year")["incidents"].sum().sort_index()
    if not national.equals(from_categories):
        raise ValueError("National categories do not reconcile to annual totals")
    if not national.equals(from_counties.add(from_special)):
        raise ValueError("County commands + specialist commands do not reconcile to national totals")


def get_remote_boundaries(timeout: int = 25) -> dict:
    """Query public county polygons. Called at runtime, not for live incidents."""
    response = requests.get(
        BOUNDARY_SOURCE,
        params={
            "where": "1=1", "outFields": "county", "returnGeometry": "true",
            "outSR": "4326", "f": "geojson"
        },
        timeout=timeout,
        headers={"User-Agent": "KenyaSafeMap/0.1 (public aggregated research dashboard)"},
    )
    response.raise_for_status()
    return response.json()


def prepare_geojson(raw: dict, county_df: pd.DataFrame) -> tuple[dict, list[str]]:
    """Match geometry names to KNBS names; do not invent or approximate polygons."""
    if not isinstance(raw, dict) or raw.get("type") != "FeatureCollection" or not isinstance(raw.get("features"), list):
        raise ValueError("Expected a GeoJSON FeatureCollection")
    fields = ["county", "COUNTY", "County", "name", "NAME", "Name", "COUNTY_NAM", "county_name", "name_1", "ADM1_EN"]
    if not raw["features"]:
        raise ValueError("No geometries in GeoJSON")
    expected = set(county_df["county_key"].unique())
    by_key = dict(zip(county_df["county_key"], county_df["county"]))
    valid_features = []
    for feature in raw["features"]:
        if not isinstance(feature, dict) or feature.get("type") != "Feature":
            raise ValueError("Expected GeoJSON Feature objects")
        properties = feature.get("properties") or {}
        if not isinstance(properties, dict):
            raise ValueError("Feature properties must be an object")
        source_name = next((properties[col] for col in fields if properties.get(col)), "")
        key = county_key(source_name)
        if key not in expected or feature.get("geometry") is None:
            continue
        geometry = feature["geometry"]
        if (not isinstance(geometry, dict) or
                geometry.get("type") not in {"Polygon", "MultiPolygon"} or
                not geometry.get("coordinates")):
            raise ValueError("County boundaries must be non-empty Polygon or MultiPolygon geometries")
        copy = json.loads(json.dumps(feature))
        copy["properties"]["county_key"] = key
        copy["properties"]["county_label"] = by_key[key]
        valid_features.append(copy)
    matched = {f["properties"]["county_key"] for f in valid_features}
    missing = sorted(by_key[key] for key in expected - matched)
    return {"type": "FeatureCollection", "features": valid_features}, missing


def year_summary(tables: dict[str, pd.DataFrame], year: int) -> dict[str, int | float]:
    totals = tables["totals"].set_index("year")["incidents"]
    total = int(totals.loc[year])
    previous = int(totals.loc[year-1]) if year-1 in totals.index else None
    county_total = int(tables["counties"].query("year == @year")["incidents"].sum())
    return {
        "national_total": total,
        "county_total": county_total,
        "special_total": total - county_total,
        "yoy_change_pct": (total-previous)/previous*100 if previous else None,
    }
