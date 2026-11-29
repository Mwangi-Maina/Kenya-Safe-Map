# KenyaSafeMap notebooks

All Jupyter notebooks for this project live in **this folder**. They use the parent project's `data/` folder and `data_utils.py` instead of duplicating datasets.

1. `01_knbs_data_validation.ipynb` — validate historical KNBS data and reconciliation.
2. `02_historical_trends.ipynb` — inspect national and county aggregate trends.
3. `03_county_gis_map.ipynb` — make an optional county choropleth map from supplied GeoJSON or the public boundary service.

From the KenyaSafeMap project root run:

```bash
pip install -r requirements-notebooks.txt
jupyter lab notebooks/
```

The third notebook intentionally does not auto-download boundaries. To render a map offline, put a suitable county GeoJSON at `data/kenya_counties.geojson`. Alternatively set its `fetch_online_boundaries` flag to `True` in an environment with internet access.

No individual incident coordinates or real-time hotspot predictions are included.
