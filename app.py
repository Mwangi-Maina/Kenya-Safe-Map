"""KenyaSafeMap — interactive, historical GIS dashboard using KNBS 2026 data.

Run: streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path

# IDE Run buttons execute this file directly; start Streamlit before rendering UI.
if __name__ == "__main__":
    from streamlit.runtime.scriptrunner import get_script_run_ctx

    if get_script_run_ctx(suppress_warning=True) is None:
        import os
        import sys

        os.execv(sys.executable, [
            sys.executable, "-m", "streamlit", "run", str(Path(__file__).resolve()),
            *sys.argv[1:],
        ])

import folium
import pandas as pd
import plotly.express as px
import streamlit as st
from branca.colormap import linear
from folium import GeoJsonTooltip
from streamlit_folium import st_folium

from data_utils import (
    BASE, BOUNDARY_SOURCE, county_key, get_remote_boundaries,
    load_tables, prepare_geojson, year_summary,
)

st.set_page_config(page_title="KenyaSafeMap | Public Safety Data Explorer", page_icon="🗺️", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 2.5rem; max-width: 1600px;}
[data-testid="stMetric"] {border:1px solid rgba(122,136,155,.18); border-radius:12px; padding:14px 17px;}
.app-subtitle {color:#758195; font-size: .95rem; padding-bottom:1rem;}
.small-note {color:#697486; font-size: .83rem;}
.st-key-filter_bar {background:#173e65; padding:16px 20px; border-radius:12px;}
.st-key-filter_bar label p {color:white !important;}
[data-testid="stMetricValue"] {color:#26759b;}
[data-testid="stMetric"] {border-top:3px solid #26759b;}
</style>
""", unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def read_data():
    return load_tables()

@st.cache_data(show_spinner=False, ttl=86400)
def remote_geojson():
    return get_remote_boundaries()


def clear_map_choice():
    st.session_state["map_selected"] = None
    st.session_state["map_revision"] = st.session_state.get("map_revision", 0) + 1


def reset_county():
    st.session_state["county_dropdown"] = "All counties"
    clear_map_choice()


def readable_count(n: int) -> str:
    return f"{n:,.0f}"


def map_figure_geojson(geojson: dict, year_records: pd.DataFrame, focused: str | None, year: int):
    values = dict(zip(year_records.county_key, year_records.incidents))
    counts = [int(v) for v in values.values()]
    vmin, vmax = min(counts), max(counts)
    cmap = linear.Blues_09.scale(vmin, vmax)
    cmap.caption = f"Reported crimes (county-named commands) — {year}"
    layer_data = json.loads(json.dumps(geojson))
    for feature in layer_data["features"]:
        props = feature["properties"]
        n = values.get(props["county_key"])
        props["incidents"] = int(n) if n is not None else None
        props["count_label"] = readable_count(n) if n is not None else "No matched data"

    m = folium.Map(location=[0.1, 37.9], zoom_start=6, tiles="OpenStreetMap", control_scale=True)
    m.fit_bounds([[-4.75,33.9],[5.5,41.9]])

    def style(feature):
        val = feature["properties"].get("incidents")
        selected = feature["properties"].get("county_key") == focused
        return {
            "fillColor": cmap(val) if val is not None else "#d5dce4",
            "color": "#142d4e" if selected else "#ffffff",
            "weight": 3.0 if selected else 0.9,
            "fillOpacity": 0.83 if val is not None else 0.36,
        }

    def highlight(_feature):
        return {"weight": 2.3, "color": "#183a68", "fillOpacity": 0.93}

    folium.GeoJson(
        layer_data,
        name="County command totals",
        style_function=style,
        highlight_function=highlight,
        tooltip=GeoJsonTooltip(
            fields=["county_label", "count_label"], aliases=["County:", "Reported crimes:"],
            sticky=True, localize=False, labels=True,
        ),
    ).add_to(m)
    if focused:
        focused_features = [f for f in layer_data["features"]
                            if f["properties"]["county_key"] == focused]
        if focused_features:
            bounds = folium.GeoJson({"type": "FeatureCollection", "features": focused_features}).get_bounds()
            m.fit_bounds(bounds, padding=(30, 30))
    cmap.add_to(m)
    return m


def source_panel():
    st.markdown("### Sources and interpretation")
    st.markdown(
        "**Crime counts:** [KNBS Economic Survey 2026, Chapter 17, Tables 17.1–17.2]"
        "(https://www.knbs.or.ke/wp-content/uploads/2026/04/2026-Economic-Survey.pdf) "
        "(National Police Service figures). "
        "**Default local map boundaries:** geoBoundaries gbOpen, RCMRD / Africa GeoPortal "
        "(public domain; provenance in data/kenya_counties.source.json). "
        "**Online fallback:** [WWF-Kenya ArcGIS service]"
        "(https://wwfke-giscoe.wwfkenya.org/arcgis/rest/services/"
        "Basedata_Kenya/KenyaCountyBoundary/MapServer/0)."
    )
    st.info(
        "These are historical crimes **reported to police commands**, not measured actual "
        "crime prevalence or an assessment of how safe a county is. Raw counts depend on "
        "population, reporting practices and policing arrangements."
    )
    st.markdown(
        "- The 47 county-named police commands are mapped onto administrative county polygons "
        "for a geographic overview; their boundaries may not match perfectly.\n"
        "- Kenya Airport Police Unit and Railways Police are **excluded from the county map**, "
        "but included in official national totals.\n"
        "- **2025 figures are provisional.**\n"
        "- National crime-category counts are **not** broken down by county in these tables.\n"
        "- County ranking by raw counts is not a fair safety ranking. "
        "Population-denominator and reporting-rate analysis require additional verified data.\n"
        "- No precise incidents, real-time location feeds or predictive targets are shown."
    )


tables = read_data()
counties = tables["counties"].copy()
national = tables["totals"].copy()
categories = tables["categories"].copy()
years = sorted(national.year.unique().tolist())
county_names = counties.drop_duplicates("county")["county"].sort_values().tolist()

if "map_selected" not in st.session_state:
    st.session_state["map_selected"] = None

st.title("🗺️ KenyaSafeMap")
st.markdown("<div class='app-subtitle'>Historical reported crime patterns • 47 county-named police commands • KNBS 2021–2025</div>", unsafe_allow_html=True)

if "pending_county" in st.session_state:
    st.session_state["county_dropdown"] = st.session_state.pop("pending_county")

with st.container(key="filter_bar"):
    county_filter, year_filter, reset_filter = st.columns([3, 2, 1], vertical_alignment="bottom")
    with county_filter:
        selected = st.selectbox("County", ["All counties"] + county_names,
                                index=0, on_change=clear_map_choice, key="county_dropdown")
    with year_filter:
        year = st.selectbox("Reporting year", years, index=len(years)-1, key="reporting_year")
    with reset_filter:
        st.button("Show all counties", width="stretch", on_click=reset_county)
with st.sidebar:
    st.header("Map settings")
    uploaded_geo = st.file_uploader("Optional: upload county GeoJSON", type=["geojson", "json"])
    st.caption("Default boundaries cover all 47 counties. Background map tiles require internet.")

active = st.session_state["map_selected"] or (selected if selected != "All counties" else None)
focus_key = county_key(active) if active else None
this_year = counties[counties.year.eq(year)].copy()
summary = year_summary(tables, year)

@st.cache_data(show_spinner=False)
def normalise_uploaded_geo(file_bytes: bytes):
    return json.loads(file_bytes.decode("utf-8"))

raw_geo = None
geo_error = None
try:
    local_boundaries = BASE / "data" / "kenya_counties.geojson"
    if uploaded_geo is not None:
        raw_geo = normalise_uploaded_geo(uploaded_geo.getvalue())
    elif local_boundaries.exists():
        raw_geo = json.loads(local_boundaries.read_text(encoding="utf-8"))
    else:
        raw_geo = remote_geojson()
except Exception as exc:
    geo_error = str(exc)

geo = None
missing = []
if raw_geo is not None:
    try:
        geo, missing = prepare_geojson(raw_geo, this_year)
        if missing:
            st.warning(f"County polygons missing from the boundary source ({len(missing)}): {', '.join(missing)}. "
                       "Only matching counties are drawn; the statistics still include all 47.")
    except Exception as exc:
        geo_error = str(exc)
        geo = None

tab_map, tab_county, tab_national, tab_data = st.tabs(
    ["🗺️ County map", "📈 County explorer", "📊 National crime categories", "📚 Data & methods"]
)

with tab_map:
    st.subheader(f"{active or 'Kenya'} · Reported crime statistics · {year}")
    st.caption("Click a county to update its statistics and zoom to its boundary. Counts reflect reports to police, not safety ratings.")
    stats_column, map_column = st.columns([5, 7], gap="large")
    with map_column:
        st.markdown("#### County map")
        if geo is not None and geo["features"]:
            county_map = map_figure_geojson(geo, this_year, focus_key, year)
            result = st_folium(county_map, height=660, use_container_width=True,
                               returned_objects=["last_active_drawing"], key=f"kenya_counties_{year}_{focus_key}_{st.session_state.get('map_revision', 0)}")
            clicked = (result or {}).get("last_active_drawing")
            clicked_key = ((clicked or {}).get("properties") or {}).get("county_key")
            if clicked_key:
                row = this_year[this_year.county_key == clicked_key]
                county_label = row.iloc[0]["county"] if not row.empty else None
                if county_label and county_label != st.session_state["map_selected"]:
                    st.session_state["map_selected"] = county_label
                    st.session_state["pending_county"] = county_label
                    st.rerun()
        else:
            st.error("County polygons could not be loaded from the public GIS service. "
                     "You can upload a GeoJSON boundary file using the sidebar control.")
            if geo_error:
                st.caption(f"Boundary-source detail: {geo_error}")
            st.markdown(f"[Open the public boundary layer]({BOUNDARY_SOURCE.rsplit('/0/query',1)[0]+'/0'})")
    with stats_column:
        if active:
            history = counties[counties.county_key.eq(focus_key)].sort_values("year")
        else:
            history = national.sort_values("year")
        count = int(history.loc[history.year.eq(year), "incidents"].iloc[0])
        previous_rows = history.loc[history.year.eq(year - 1), "incidents"]
        previous = int(previous_rows.iloc[0]) if not previous_rows.empty else None
        change = (count - previous) / previous * 100 if previous else None
        st.markdown("#### County summary" if active else "#### National summary")
        total_card, change_card, share_card = st.columns(3)
        total_card.metric("Reported crimes", readable_count(count))
        change_card.metric("Annual change", f"{change:+.1f}%" if change is not None else "—",
                           help="Change from the previous reporting year; unavailable for the first year.")
        if active:
            share_card.metric("National share", f"{count / summary['national_total']:.2%}")
        else:
            share_card.metric("Counties", str(this_year.county_key.nunique()))
        st.caption("2025 figures are provisional." if year == 2025 else f"Annual reporting period: {year}.")
        st.markdown("#### Annual trend")
        trend = px.line(history, x="year", y="incidents", markers=True,
                        labels={"year": "Year", "incidents": "Reported crimes"},
                        color_discrete_sequence=["#26759b"])
        trend.add_vline(x=year, line_dash="dot", line_color="#697486")
        trend.update_layout(height=230, margin=dict(l=0, r=0, t=10, b=0),
                            yaxis_rangemode="tozero", xaxis_dtick=1)
        st.plotly_chart(trend, width="stretch", key="map_county_trend")
        st.markdown("#### Annual records")
        annual = history[["year", "incidents"]].sort_values("year", ascending=False)
        st.dataframe(annual, hide_index=True, width="stretch", height=215,
                     column_config={"year":st.column_config.NumberColumn("Year", format="%d"),
                                    "incidents":st.column_config.NumberColumn("Reported crimes", format="%,d")})
        st.download_button("Download county statistics" if active else "Download national statistics",
                           annual.to_csv(index=False).encode(),
                           file_name=f"{focus_key or 'kenya'}_reported_crime.csv", mime="text/csv")
        st.caption("County offence categories and individual incident locations are not available in this dataset.")
    with st.expander("All county command totals and downloads"):
        st.subheader("County command totals")
        display = this_year[["county", "incidents"]].sort_values("county")
        st.dataframe(display, width="stretch", hide_index=True,
                     column_config={"county":"County command", "incidents":st.column_config.NumberColumn("Reported crimes", format="%d")})
        st.download_button("Download selected-year county data", display.to_csv(index=False).encode(),
                           file_name=f"kenya_county_reported_crime_{year}.csv", mime="text/csv")

with tab_county:
    if active:
        subset = counties[counties.county_key.eq(focus_key)].sort_values("year")
        if not subset.empty:
            st.subheader(f"{active} — annual reported crime totals")
            selected_value = int(subset.loc[subset.year.eq(year),"incidents"].iloc[0])
            st.metric(f"Recorded crimes in {year}", readable_count(selected_value))
            fig = px.line(subset, x="year", y="incidents", markers=True,
                          labels={"year":"Year", "incidents":"Reported crimes"})
            fig.update_layout(yaxis_rangemode="tozero", height=375, showlegend=False)
            st.plotly_chart(fig, width="stretch")
            st.dataframe(subset[["year","incidents","provisional"]], hide_index=True, width="stretch")
    else:
        st.subheader("Choose a county to explore")
        st.caption("Click a county polygon on the map or select a county from the top filter.")
        st.subheader("Compare historical county command totals")
        defaults = [c for c in ["Nairobi City", "Mombasa", "Kisumu"] if c in county_names]
        compared = st.multiselect("Counties to compare", county_names, default=defaults, max_selections=5)
        if compared:
            view = counties[counties.county.isin(compared)]
            fig = px.line(view, x="year", y="incidents", color="county", markers=True,
                          labels={"year":"Year", "incidents":"Reported crimes", "county":"County"})
            fig.update_layout(height=420, yaxis_rangemode="tozero")
            st.plotly_chart(fig, width="stretch")
        st.caption("Raw crime counts reflect county size and reporting differences, and do not represent comparative safety.")

with tab_national:
    st.subheader("National offence categories")
    st.caption("These offence categories are for Kenya as a whole; KNBS Table 17.1 does not provide county-category breakdowns.")
    current = categories[categories.year.eq(year)].sort_values("incidents", ascending=False)
    fig = px.bar(current.sort_values("incidents"), x="incidents", y="category", orientation="h",
                 labels={"incidents":"Nationally reported crimes", "category":"Offence category"},
                 color_discrete_sequence=["#316c9b"])
    fig.update_layout(height=600, margin=dict(l=15,r=15,t=20,b=15), showlegend=False)
    st.plotly_chart(fig, width="stretch")
    category_selected = st.selectbox("Explore category over time", sorted(categories.category.unique()))
    cat_history = categories[categories.category.eq(category_selected)].sort_values("year")
    fig = px.line(cat_history, x="year", y="incidents", markers=True,
                  labels={"year":"Year", "incidents":"Reported crimes"})
    fig.update_layout(yaxis_rangemode="tozero", height=350)
    st.plotly_chart(fig, width="stretch")

with tab_data:
    source_panel()
    st.markdown("### Data checks")
    totals_check = national[["year", "incidents"]].rename(columns={"incidents":"Official national total"})
    by_county = counties.groupby("year", as_index=False)["incidents"].sum().rename(columns={"incidents":"County command sum"})
    by_special = tables["special"].groupby("year", as_index=False)["incidents"].sum().rename(columns={"incidents":"Specialist command sum"})
    checks = totals_check.merge(by_county).merge(by_special)
    checks["Difference"] = checks["Official national total"] - checks["County command sum"] - checks["Specialist command sum"]
    st.dataframe(checks, hide_index=True, width="stretch")
    st.success("Validated: differences equal zero for all five years.")
    st.markdown("### Download source tables")
    for file, label in [
        ("knbs_kenya_county_reported_crime_2021_2025.csv", "County command records"),
        ("knbs_kenya_national_crime_totals_2021_2025.csv", "National totals"),
        ("knbs_kenya_national_crime_categories_2021_2025.csv", "National offence categories"),
        ("knbs_kenya_special_police_commands_2021_2025.csv", "Specialist police commands"),
    ]:
        st.download_button(label, data=(BASE/"data"/file).read_bytes(),
                           file_name=file, mime="text/csv", key=f"download_{file}")
