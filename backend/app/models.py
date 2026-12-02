from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(value):
    return value.isoformat(timespec="seconds") + "Z" if value else None


class Account(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), nullable=False, unique=True)
    password_hash = db.Column(db.String(256), nullable=False)
    data_scope = db.Column(db.String(64), nullable=False, unique=True)


class AccountSession(db.Model):
    token_hash = db.Column(db.String(64), primary_key=True)
    account_id = db.Column(db.Integer, db.ForeignKey("account.id", ondelete="CASCADE"), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    account = db.relationship(Account, lazy="joined")


class SessionRecord:
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(64), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc)


class UserPreferences(SessionRecord, db.Model):
    __table_args__ = (db.UniqueConstraint("session_id"),)
    night_mode = db.Column(db.Boolean, default=False)
    safety_preference = db.Column(db.Float, default=0.5)
    max_detour = db.Column(db.Float, default=30)
    theme = db.Column(db.String(10), default="light")
    map_theme = db.Column(db.String(10), default="standard")
    history_enabled = db.Column(db.Boolean, default=False)
    trusted_contact = db.Column(db.String(80), default="")
    updated_at = db.Column(db.DateTime, default=utc, onupdate=utc)


class SearchHistory(SessionRecord, db.Model):
    mode = db.Column(db.String(8), nullable=False)
    origin_name = db.Column(db.String(200), nullable=False)
    origin_coordinates = db.Column(db.JSON, nullable=False)
    destination_name = db.Column(db.String(200), nullable=False)
    destination_coordinates = db.Column(db.JSON, nullable=False)


class SavedRoutes(SessionRecord, db.Model):
    route_name = db.Column(db.String(120), nullable=False)
    route_geometry = db.Column(db.JSON, nullable=False)
    distance = db.Column(db.Float, nullable=False)
    duration = db.Column(db.Float, nullable=False)
    analysis_snapshot = db.Column(db.JSON, nullable=False)


class RouteAnalysis(SessionRecord, db.Model):
    route_id = db.Column(db.String(40), nullable=False)
    __table_args__ = (db.UniqueConstraint("session_id", "route_id"),)
    observed_score = db.Column(db.Float)
    ranking_score = db.Column(db.Float)
    confidence = db.Column(db.Float, nullable=False)
    data_coverage = db.Column(db.Float, nullable=False)
    indicator_breakdown = db.Column(db.JSON, nullable=False)
    algorithm_version = db.Column(db.String(20), nullable=False)
    analysis_timestamp = db.Column(db.DateTime, nullable=False)


class CommunityReports(SessionRecord, db.Model):
    mode = db.Column(db.String(8), nullable=False, index=True)
    latitude = db.Column(db.Float, nullable=False, index=True)
    longitude = db.Column(db.Float, nullable=False, index=True)
    category = db.Column(db.String(40), nullable=False)
    description = db.Column(db.String(400), nullable=False)
    verification_status = db.Column(db.String(12), nullable=False, default="pending", index=True)
    expires_at = db.Column(db.DateTime, nullable=False)


class HistoricalIncidents(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    latitude = db.Column(db.Float, nullable=False, index=True)
    longitude = db.Column(db.Float, nullable=False, index=True)
    category = db.Column(db.String(60), nullable=False)
    incident_timestamp = db.Column(db.DateTime, nullable=False, index=True)
    source = db.Column(db.String(240), nullable=False)
    verification_status = db.Column(db.String(12), nullable=False, index=True)
    __table_args__ = (db.UniqueConstraint("latitude", "longitude", "category", "incident_timestamp", "source"),)


class ApiCache(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cache_key = db.Column(db.String(64), unique=True, nullable=False)
    provider = db.Column(db.String(30), nullable=False)
    response_data = db.Column(db.JSON, nullable=False)
    retrieved_at = db.Column(db.DateTime, nullable=False, default=utc)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)

