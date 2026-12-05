"""Start the full local demo, building the React client when its sources change."""

import argparse
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import threading
import webbrowser
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def prepare():
    if sys.version_info[:2] != (3, 12) or sys.prefix == sys.base_prefix:
        raise RuntimeError("Use the project's Python 3.12 virtual environment")
    if not shutil.which("java"):
        raise RuntimeError("Install Java 17 and add its bin directory to PATH")
    req = ROOT / "requirements.txt"
    for argument in req.read_text(encoding="utf-8").splitlines():
        name, version = argument.split("==")
        try:
            if metadata.version(name) == version:
                continue
        except metadata.PackageNotFoundError:
            pass
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", str(req)], check=True
        )
        break

    frontend = ROOT / "frontend"
    sources = [
        "index.html",
        "app.jsx",
        "style.css",
        "package.json",
        "package-lock.json",
    ]
    signature = hashlib.sha256()
    for name in sources:
        signature.update(name.encode())
        signature.update((frontend / name).read_bytes())
    marker = frontend / "dist/.source-hash"
    if (
        (frontend / "dist/index.html").is_file()
        and marker.is_file()
        and marker.read_text(encoding="ascii") == signature.hexdigest()
    ):
        return
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise RuntimeError(
            "Install Node.js (22 or later) and npm to build the dashboard"
        )
    subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=frontend, check=True)
    subprocess.run([npm, "run", "build"], cwd=frontend, check=True)
    marker.write_text(signature.hexdigest(), encoding="ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--verify", action="store_true", help="Run the local release checks and exit"
    )
    args = parser.parse_args()
    prepare()
    if args.verify:
        from scripts.verify_local import verify

        verify()
        return
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    warehouse = Path(
        os.environ.get("NORTHSTAR_WAREHOUSE", ROOT / "warehouse")
    ).resolve()
    subprocess.run(
        [sys.executable, "-m", "src.pipeline", "--output", str(warehouse)],
        cwd=ROOT,
        check=True,
    )
    import uvicorn
    from src.api import create_app

    app = create_app(warehouse, ROOT / "frontend/dist")
    # Let Windows or Linux choose a free local port, including when two copies run.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/"
        print(f"Northstar Retail  {url}", flush=True)
        if not args.no_browser:
            threading.Timer(0.8, webbrowser.open, args=(url,)).start()
        server = uvicorn.Server(uvicorn.Config(app, log_level="info"))
        server.run(sockets=[sock])


if __name__ == "__main__":
    main()
