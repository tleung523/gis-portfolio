"""Load Edmonton property assessments, one year at a time, into PostGIS."""
import geopandas as gpd
import pandas as pd
import requests
from sqlalchemy import text

from common import socrata
from common.db import get_engine
from projects.p01_lrt_values import config as c

# our name : field name in the HISTORICAL dataset (from peek.py)
COLS = {
    "account_number": "account_number",
    "assessment_year": "assessment_year",
    "assessed_value": "assessed_value",
    "latitude": "latitude",
    "longitude": "longitude",
    "neighbourhood": "neighbourhood_name",
    "property_class": "mill_class_1",
}

# our name : field name in the CURRENT-YEAR dataset (from peek.py)
# It has no assessment_year field, so fetch_current adds one.
CURRENT_COLS = {
    "account_number": "account_number",
    "assessed_value": "assessed_value",
    "latitude": "latitude",
    "longitude": "longitude",
    "neighbourhood": "neighbourhood",
    "property_class": "mill_class_1",
}


def fetch_year(year):
    select = ",".join(COLS.values())
    field = COLS["assessment_year"]
    try:
        return socrata.fetch(c.ASSESSMENT_HISTORICAL, select=select, where=f"{field} = {year}")
    except requests.HTTPError:
        # the year column is stored as text in some datasets
        return socrata.fetch(c.ASSESSMENT_HISTORICAL, select=select, where=f"{field} = '{year}'")


def fetch_current(year):
    select = ",".join(CURRENT_COLS.values())
    df = socrata.fetch(c.ASSESSMENT_CURRENT, select=select)
    df = df.rename(columns={v: k for k, v in CURRENT_COLS.items()})
    df["assessment_year"] = year
    return df


def clean(df):
    df = df.rename(columns={v: k for k, v in COLS.items()})[list(COLS)]
    for col in ["assessment_year", "assessed_value", "latitude", "longitude"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    before = len(df)
    df = df.dropna(subset=["account_number", "assessment_year", "assessed_value", "latitude", "longitude"])
    df = df[df["assessed_value"] > 0]
    df["assessment_year"] = df["assessment_year"].astype(int)
    print(f"  kept {len(df):,} of {before:,} rows")
    pts = gpd.points_from_xy(df["longitude"], df["latitude"])
    return gpd.GeoDataFrame(df, geometry=pts, crs=4326).to_crs(3400)


def save(df, engine, first):
    clean(df).rename_geometry("geom").to_postgis(
        "assessment_raw", engine, schema=c.SCHEMA,
        if_exists="replace" if first else "append", index=False, chunksize=50_000)


def main():
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {c.SCHEMA}"))
    first = True
    loaded = []
    for year in range(c.FIRST_YEAR, c.LAST_YEAR + 1):
        print(f"Assessment year {year}")
        df = fetch_year(year)
        if df.empty:
            print("  no rows, skipping")
            continue
        save(df, engine, first)
        first = False
        loaded.append(year)
    if c.LAST_YEAR not in loaded:
        print(f"Assessment year {c.LAST_YEAR} (from the current-year dataset)")
        save(fetch_current(c.LAST_YEAR), engine, first)
        loaded.append(c.LAST_YEAR)
    print(f"Years loaded: {loaded}")
    with engine.begin() as conn:
        conn.execute(text(f"CREATE INDEX ON {c.SCHEMA}.assessment_raw USING gist (geom)"))
        conn.execute(text(f"CREATE INDEX ON {c.SCHEMA}.assessment_raw (account_number, assessment_year)"))
        conn.execute(text(f"ANALYZE {c.SCHEMA}.assessment_raw"))
    print("done")


if __name__ == "__main__":
    main()