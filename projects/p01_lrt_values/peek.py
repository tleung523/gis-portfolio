import requests

from common import socrata
from projects.p01_lrt_values import config as c

for name in ["ASSESSMENT_HISTORICAL", "ASSESSMENT_CURRENT", "NEIGHBOURHOODS"]:
    print(f"\n== {name}")
    for field, dtype, label in socrata.columns(getattr(c,name)):
        print(f"  {field:35}  {dtype:15}  {label}")

print("\n== 3 sample rows from historical assessments")
r = requests.get(f"{socrata.BASE}/resource/{c.ASSESSMENT_HISTORICAL}.json", params={"$limit": 3})
for row in r.json():
    print(row)