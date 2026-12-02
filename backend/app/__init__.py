import os
import secrets
import threading
import time
from collections import OrderedDict, deque
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, jsonify, request, session
from flask_cors import CORS
from sqlalchemy import event
from werkzeug.exceptions import HTTPException

from .accounts import load_account
from .config import settings
from .models import db, iso, utc
from .validation import ApiError


def create_app(overrides=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(settings())
    app.config.update(overrides or {})
    instance = Path(app.instance_path)
    instance.mkdir(parents=True, exist_ok=True)
    if not app.secret_key:
        if app.config["SESSION_COOKIE_SECURE"]:
            raise RuntimeError("Set a persistent SECRET_KEY before using secure cookies.")
        key_file = instance / "session.key"
        try:
            with os.fdopen(os.open(key_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="ascii") as stream:
                stream.write(secrets.token_urlsafe(48))
        except FileExistsError:
            pass
        app.secret_key = key_file.read_text(encoding="ascii").strip()
        if not app.secret_key:
            raise RuntimeError("The local session key file is empty. Configure SECRET_KEY.")
    db.init_app(app)
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            @event.listens_for(db.engine, "connect")
            def sqlite_settings(connection, _):
                connection.execute("PRAGMA foreign_keys=ON")
                connection.execute("PRAGMA busy_timeout=5000")
                connection.execute("PRAGMA journal_mode=WAL")
        db.create_all()
    CORS(app, resources={r"/api/*": {"origins": [app.config["FRONTEND_ORIGIN"]]}}, supports_credentials=True)

    attempts = OrderedDict()
    lock = threading.Lock()
    app.extensions["route_snapshots"] = (OrderedDict(), threading.Lock())
    app.extensions["walking_provider_cache"] = OrderedDict()

    @app.before_request
    def initialise_session():
        if not request.path.startswith("/api/") or request.endpoint == "api.health" or request.method == "OPTIONS":
            return
        if request.method in ("POST", "PUT", "DELETE"):
            origin = request.headers.get("Origin")
            same_host = origin and urlsplit(origin).netloc == request.host
            if request.headers.get("X-SafeStride-Request") != "1" or (
                origin and not same_host and origin != app.config["FRONTEND_ORIGIN"]
            ):
                raise ApiError("CSRF", "The request origin could not be verified.", 403)
        if not app.config.get("TESTING"):
            heavy = request.path.startswith(("/api/locations", "/api/routes", "/api/facilities", "/api/weather"))
            report = request.path == "/api/reports" and request.method == "POST"
            auth = request.method == "POST" and request.path in ("/api/account/login", "/api/account/register")
            key = (request.remote_addr, "auth" if auth else "report" if report else "provider" if heavy else "general")
            now = time.monotonic()
            limit, window = (10, 300) if auth else (5, 600) if report else (35, 60) if heavy else (120, 60)
            with lock:
                queue = attempts.setdefault(key, deque())
                attempts.move_to_end(key)
                while queue and queue[0] < now - window:
                    queue.popleft()
                if len(queue) >= limit:
                    raise ApiError("RATE_LIMIT", "Too many requests. Try again in a moment.", 429)
                queue.append(now)
                if len(attempts) > 3000:
                    attempts.popitem(last=False)
        if "sid" not in session:
            session["sid"] = secrets.token_urlsafe(32)
        load_account()

    @app.after_request
    def headers(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.errorhandler(ApiError)
    def api_error(error):
        return jsonify(success=False, error=dict(code=error.code, message=str(error)), timestamp=iso(utc())), error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(success=False, error=dict(code=error.name.upper().replace(" ", "_"),
                       message=error.description), timestamp=iso(utc())), error.code

    @app.errorhandler(Exception)
    def unexpected(error):
        if app.testing:
            raise error
        db.session.rollback()
        app.logger.error("Unexpected error (%s) at %s", type(error).__name__, request.endpoint)
        return jsonify(success=False, error=dict(code="INTERNAL_ERROR", message="The request could not be completed."),
                       timestamp=iso(utc())), 500

    from .api import api
    from .importer import register
    app.register_blueprint(api)
    register(app)
    return app

