import csv
import json
from pathlib import Path

import click
from sqlalchemy.dialects.sqlite import insert

from .models import CommunityReports, HistoricalIncidents, db
from .validation import ApiError, coordinates, instant, label


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".csv":
            yield from csv.DictReader(stream)
        else:
            for feature in json.load(stream)["features"]:
                geometry = feature["geometry"]
                if geometry["type"] != "Point":
                    raise ValueError("GeoJSON incidents must be points.")
                lon, lat = coordinates(geometry["coordinates"])
                yield dict(feature["properties"], longitude=lon, latitude=lat)


def register(app):
    @app.cli.command("import-incidents")
    @click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    def import_incidents(path):
        """Import an approved real historical CSV or GeoJSON dataset."""
        try:
            count = 0
            for item in records(path):
                lon, lat = coordinates([item["longitude"], item["latitude"]])
                status = item.get("verification_status", "pending")
                if status not in ("pending", "verified", "rejected", "expired"):
                    raise ValueError("Invalid verification status.")
                statement = insert(HistoricalIncidents).values(
                    longitude=lon, latitude=lat, category=label(item["category"], "category", 60),
                    incident_timestamp=instant(item["incident_timestamp"]), source=label(item["source"], "source", 240),
                    verification_status=status)
                db.session.execute(statement.on_conflict_do_update(
                    index_elements=["latitude", "longitude", "category", "incident_timestamp", "source"],
                    set_={"verification_status": status}))
                count += 1
            db.session.commit()
        except (ValueError, KeyError, TypeError, ApiError) as error:
            db.session.rollback()
            raise click.ClickException(f"Import rolled back. {error}") from None
        click.echo(f"Processed {count} records.")

    @app.cli.command("moderate-report")
    @click.argument("report_id", type=int)
    @click.argument("status", type=click.Choice(["pending", "verified", "rejected", "expired"]))
    def moderate_report(report_id, status):
        """Set a report moderation state from the server console."""
        report = db.session.get(CommunityReports, report_id)
        if report is None:
            raise click.ClickException("Report not found.")
        report.verification_status = status
        db.session.commit()
        click.echo(f"Report {report_id}: {status}.")

