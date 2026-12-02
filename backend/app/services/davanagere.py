"""Davanagere reference tables and separately corroborated shop locations."""
import csv
from functools import lru_cache
from io import TextIOWrapper
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from flask import current_app

from ..validation import ApiError, number
from .route_context import route_distance

ARCHIVE = "davangere_separate_csv_tables.zip"
PROVENANCE = ("source", "verification_status", "notes")
PLACE = ("name", "subtype", "address_or_area", "opening_hours")
TABLES = {
    "Road_Summary": ("road_category", "road_type", "road_length_km"),
    "Named_Roads": ("road_name", "road_length_km"),
    "Shops": PLACE,
    "Bus_Transport": PLACE,
    "Colleges": PLACE,
    "Streetlights": ("name", "streetlight_working_status"),
    "Road_Lighting": ("name", "lit_tag"),
}

# The store locator publishes its own coordinates. Match both the listing name
# and the address from the CSV so changes to either require a fresh review.
STORE_LOCATIONS = {
    ("Reliance SMART Superstore", "NSK Complex, PB Road, Sri Renuka Extension, Davangere 577002"): dict(
        id="reliance-279992", coordinates=[75.917614, 14.467388],
        location_source="Reliance store locator",
        location_url="https://stores.reliancesmartbazaar.com/reliance-smart-superstore-hypermarket-sri-renuka-extension-davanagere-279992/Map"),
    ("Reliance SMART Bazaar", "Ground Floor, PB Road, near Old Star Theater, KB Extension, Davangere 577002"): dict(
        id="reliance-280364", coordinates=[75.926861, 14.464566], osm_marker_id="way-307996364",
        location_source="Reliance store locator",
        location_url="https://stores.reliancesmartbazaar.com/reliance-smart-bazaar-hypermarket-kb-extension-davanagere-280364/Home"),
}


@lru_cache(maxsize=2)
def read_directory(path, modified):
    tables = {}
    with ZipFile(path) as bundle:
        for table, fields in TABLES.items():
            member = bundle.getinfo(table + ".csv")
            if member.file_size > 256 * 1024:
                raise ValueError("Davanagere reference table exceeds the import size limit")
            with bundle.open(member) as stream, TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
                reader = csv.DictReader(text)
                columns = (*fields, *PROVENANCE)
                if not set(columns).issubset(reader.fieldnames or ()):
                    raise ValueError(f"Unexpected columns in {member.filename}")
                rows = []
                for row in reader:
                    record = {key: (row[key] or "").strip() or None for key in columns}
                    if "road_length_km" in fields:
                        record["road_length_km"] = number(record["road_length_km"], "Road length", 0, 100_000)
                    if table == "Shops":
                        key = record["name"], record["address_or_area"]
                        record.update(STORE_LOCATIONS.get(key, {}))
                    rows.append(record)
                tables[table] = rows
    return tables


def directory():
    if current_app.config["DEMO_MODE"]:
        return None
    path = Path(current_app.instance_path) / "public-data" / ARCHIVE
    try:
        return read_directory(path, path.stat().st_mtime_ns)
    except (ApiError, BadZipFile, csv.Error, OSError, KeyError, ValueError):
        return None


def shops_near(points, radius):
    tables = directory()
    if tables is None:
        return []
    nearby = route_distance(points)
    shops = []
    for shop in tables["Shops"]:
        if "coordinates" in shop and (metres := nearby(shop["coordinates"])) <= radius:
            shops.append(dict(shop, distance_m=round(metres)))
    return sorted(shops, key=lambda shop: shop["distance_m"])
