"""Load neighbourhood polygons straight from the API as GeoJSON."""
import geopandas as gpd

from common import socrata
from common.db import get_engine
from projects.p01_lrt_values import config as c

url = f"{socrata.BASE}/resource/{c.NEIGHBOURHOODS}.geojson?$limit=5000"
nb = gpd.read_file(url).to_crs(3400).rename_geometry("geom")
nb.to_postgis("neighbourhoods", get_engine(), schema=c.SCHEMA, if_exists="replace", index=False)
print(f"loaded {len(nb)} neighbourhoods; columns: {list(nb.columns)}")