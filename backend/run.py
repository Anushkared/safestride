import os

from waitress import serve

from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("BACKEND_PORT", "5000"))
    print(f"SafeStride API listening on http://127.0.0.1:{port}", flush=True)
    serve(app, host="127.0.0.1", port=port, threads=8)

