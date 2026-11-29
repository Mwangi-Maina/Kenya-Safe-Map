# KenyaSafeMap — KNBS Interactive GIS Dashboard

A prototype interactive historical-crime GIS dashboard for Kenya, based on the **KNBS Economic Survey 2026**, Chapter 17, covering **2021–2025**.

## Start the dashboard

Requires Python 3.10+ and an internet connection when first loading the public county boundary service.

```bash
pip install -r requirements.txt
streamlit run app.py
```

The terminal prints a local URL (normally http://localhost:8501). Open that address in a web browser.

## Included features

- County choropleth map with click-to-explore county totals (2021–2025)
- Year selector and interactive county time-series charts
- National crime-category explorer (separate from county totals)
- KPIs including the reconciliation of the two additional specialist commands
- Download buttons for year-filtered county data and original extracted KNBS CSV tables
- Clear reporting-bias, spatial-coverage, and data-provenance notes

## County boundary maps

Polygons are loaded at app runtime from a public ArcGIS service operated by WWF-Kenya, with boundaries attributed to the Survey of Kenya / Ministry of Lands. This geometry is **not bundled** in the project and requires network access from the computer running Streamlit. If remote loading fails, use **Optional: upload county GeoJSON** in the sidebar. The uploaded GeoJSON should contain a FeatureCollection of county polygon features and a `county`, `name`, `NAME`, `county_name`, or similar property. Name variants (e.g. Nairobi / Nairobi City) are matched automatically. The map does not fabricate approximate polygons if no boundary source is available.

Boundary layer URL: https://wwfke-giscoe.wwfkenya.org/arcgis/rest/services/Basedata_Kenya/KenyaCountyBoundary/MapServer/0

## Source data

Official source: [KNBS Economic Survey 2026 PDF](https://www.knbs.or.ke/wp-content/uploads/2026/04/2026-Economic-Survey.pdf), Chapter 17:
- Table 17.1: annual reported crimes by category (national only)
- Table 17.2: annual reported crimes by police command station

The CSVs were transcribed previously from the official tables; annual totals were verified by arithmetic. Before using this dashboard for formal publications or policy decisions, independently review the manual transcription against official KNBS tables and review applicable licensing requirements. These files and code constitute a research prototype, not an endorsed government application.

**Important limitations:**
- These are **reported** crimes, not estimated crime incidence, live crime events, or risk probabilities.
- County labels in KNBS Table 17.2 refer to police command stations; they are displayed on county administrative outlines as a convenient approximation; verify correspondence before official use.
- 2025 numbers are provisional.
- Kenya Airport Police Unit and Railways Police data are not assigned to a particular county. They are included in national totals, and excluded from county maps.
- Raw counts are not population-normalised rates and should **not** be interpreted as which county is safer or more dangerous.
- County-level category splits, incident-specific coordinates and monthly totals are **not** available in these tables, and have **not** been invented.

## Testing the underlying data

```bash
python -m pytest tests -q
```

The dashboard package has been data-validated, but deployment and live boundary-network behaviour require verification on the computer or server where Streamlit is installed.

## Jupyter notebooks

All project notebooks are located in [`notebooks/`](notebooks/README.md). They load the same `data/` files as the dashboard, avoiding duplicate datasets.

```bash
pip install -r requirements-notebooks.txt
jupyter lab notebooks/
```

Included notebooks: `01_knbs_data_validation.ipynb`, `02_historical_trends.ipynb`, `03_county_gis_map.ipynb`. The third notebook requires a county GeoJSON file or an optional internet request to display the GIS layer.
