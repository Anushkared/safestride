"""Serve the built SafeStride web app and API on one local address."""
import argparse
from pathlib import Path

from flask import abort, send_from_directory
from waitress import serve

from app import create_app

DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
SCREENS = {"routes", "saved", "report", "settings", "emergency", "about", "account"}


def create_local_app(demo=False):
    app = create_app(dict(DEMO_MODE=True, SQLALCHEMY_DATABASE_URI="sqlite:///safestride-demo.db",
                          SESSION_COOKIE_NAME="safestride_demo_session") if demo else None)

    @app.get("/")
    @app.get("/<path:page>")
    def web(page=""):
        if not page or page in SCREENS:
            return send_from_directory(DIST, "index.html")
        if page.startswith("assets/") or page in {"manifest.json", "logo.svg"}:
            return send_from_directory(DIST, page)
        abort(404)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--demo", action="store_true", help="Use the offline demo dataset for this run.")
    args = parser.parse_args()
    if not (DIST / "index.html").is_file():
        parser.error("Build the frontend first with npm.cmd --prefix frontend run build.")
    app = create_local_app(args.demo)
    print(f"SafeStride presentation server: http://127.0.0.1:{args.port}/", flush=True)
    serve(app, host="127.0.0.1", port=args.port, threads=8)


if __name__ == "__main__":
    main()
