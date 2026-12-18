"""Build an LRT stop layer from the ETS GTFS feed."""
import zipfile

import geopandas as gpd
import pandas as pd

from common.db import get_engine
from projects.p01_lrt_values import config as c

z = zipfile.ZipFile(c.GTFS_ZIP)
read = lambda name, **kw: pd.read_csv(z.open(name), dtype=str, **kw)

routes = read("routes.txt")
rail = routes[routes["route_type"].isin(["0", "1", "2"])]  # tram/LRT, subway, rail
print(rail[["route_id", "route_short_name", "route_long_name", "route_type"]].to_string(index=False))

if not c.VALLEY_ROUTE_IDS:
    raise SystemExit("\nCopy the Valley Line route_id(s) into config.VALLEY_ROUTE_IDS and run again.")

trips = read("trips.txt", usecols=["trip_id", "route_id"])
trips = trips[trips["route_id"].isin(rail["route_id"])]
stop_times = read("stop_times.txt", usecols=["trip_id", "stop_id"])
rail_stops = stop_times.merge(trips, on="trip_id")[["stop_id", "route_id"]].drop_duplicates()

stops = read("stops.txt")
stops = stops.merge(rail_stops, on="stop_id")
stops["is_valley_se"] = stops["route_id"].isin(c.VALLEY_ROUTE_IDS)
for col in ["stop_lat", "stop_lon"]:
    stops[col] = stops[col].astype(float)

# platforms in each direction share a name: average them into one station point
stations = (stops.groupby(["stop_name", "is_valley_se"], as_index=False)
                 .agg(stop_lat=("stop_lat", "mean"), stop_lon=("stop_lon", "mean")))
gdf = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations.stop_lon, stations.stop_lat), crs=4326)
gdf = gdf.to_crs(3400).rename_geometry("geom")
gdf.to_postgis("lrt_stops", get_engine(), schema=c.SCHEMA, if_exists="replace", index=False)
print(f"\nloaded {len(gdf)} stations, {gdf.is_valley_se.sum()} on the Valley Line SE")