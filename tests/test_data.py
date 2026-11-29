from data_utils import county_key, load_tables, year_summary, prepare_geojson


def test_county_aliases():
    assert county_key("Nairobi City") == county_key("Nairobi")
    assert county_key("Taita/Taveta") == county_key("Taita-Taveta")
    assert county_key("Elgeyo/Marakwet") == county_key("Elgeyo-Marakwet")
    assert county_key("Murang’a") == county_key("Murang'a")
    assert county_key("Homa Bay") == county_key("Homabay")


def test_reconciled_data():
    tables = load_tables()
    assert len(tables["counties"]) == 235
    assert len(tables["categories"]) == 85
    assert tables["counties"]["county_key"].nunique() == 47
    assert year_summary(tables, 2025) == {
        "national_total": 96038,
        "county_total": 95863,
        "special_total": 175,
        "yoy_change_pct": (96038-101220)/101220*100,
    }


def test_geography_normalises_names():
    table = load_tables()["counties"]
    raw = {"type":"FeatureCollection", "features":[
        {"type":"Feature", "geometry":{"type":"Polygon", "coordinates":[[[36, -1],[37,-1],[37,0],[36,-1]]]},
         "properties":{"county":"Nairobi"}}
    ]}
    result, missing = prepare_geojson(raw, table)
    assert result["features"][0]["properties"]["county_key"] == "nairobi"
    assert len(missing) == 46


def test_rejects_duplicate_category_rows():
    from data_utils import validate_tables
    import pandas as pd
    tables = load_tables()
    row = tables["categories"].iloc[[0]].copy()
    row["incidents"] = 0
    tables["categories"] = pd.concat([tables["categories"], row])
    try:
        validate_tables(tables)
    except ValueError:
        return
    raise AssertionError("Duplicate category was accepted")


def test_rejects_non_polygon_boundary():
    raw = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"county": "Nairobi"},
         "geometry": {"type": "Point", "coordinates": [36, -1]}}
    ]}
    try:
        prepare_geojson(raw, load_tables()["counties"])
    except ValueError:
        return
    raise AssertionError("Point was accepted as a county boundary")


def test_mixed_boundary_name_fields():
    geometry = {"type": "Polygon", "coordinates": [[[36,-1],[37,-1],[37,0],[36,-1]]]}
    raw = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": None, "geometry": None},
        {"type": "Feature", "properties": {"NAME": "Nairobi"}, "geometry": geometry}
    ]}
    result, missing = prepare_geojson(raw, load_tables()["counties"])
    assert len(result["features"]) == 1
    assert "Nairobi City" not in missing
    assert "Taita/Taveta" in missing or "Taita Taveta" in missing or any("Taita" in name for name in missing)
