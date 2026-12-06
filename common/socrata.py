"""Download any dataset from data.edmonton.ca through the Socrata (SODA) API."""
import os
import time

import pandas as pd
import requests

BASE = "https://data.edmonton.ca"


def _headers():
    token = os.environ.get("SOCRATA_APP_TOKEN")
    return {"X-App-Token": token} if token else {}


def columns(dataset_id):
    """List (api_field_name, type, display_name) for a dataset."""
    r = requests.get(f"{BASE}/api/views/{dataset_id}.json", headers=_headers(), timeout=60)
    r.raise_for_status()
    return [(c["fieldName"], c["dataTypeName"], c["name"]) for c in r.json()["columns"]]


def fetch(dataset_id, where=None, select=None, page_size=50_000):
    """Return every matching row as a DataFrame, 50,000 rows per request."""
    frames, offset = [], 0
    while True:
        params = {"$limit": page_size, "$offset": offset, "$order": ":id"}
        if where:
            params["$where"] = where
        if select:
            params["$select"] = select
        r = requests.get(f"{BASE}/resource/{dataset_id}.json",
                         params=params, headers=_headers(), timeout=180)
        r.raise_for_status()
        rows = r.json()
        if not rows:
            break
        frames.append(pd.DataFrame(rows))
        offset += len(rows)
        print(f"  {dataset_id}: {offset:,} rows")
        if len(rows) < page_size:
            break
        time.sleep(0.5)  # be polite to the server
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()