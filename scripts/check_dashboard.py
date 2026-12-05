"""Exercise the installed dashboard, the launch command and its published sample."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen


def main():
    root = Path(__file__).resolve().parents[1]
    command = (
        ["cmd.exe", "/d", "/c", "Lancer-Northstar.cmd", "--no-browser"]
        if os.name == "nt"
        else [sys.executable, "-m", "scripts.start_dashboard", "--no-browser"]
    )
    with tempfile.TemporaryDirectory() as temp:
        log = Path(temp) / "launch.log"
        env = {**os.environ, "NORTHSTAR_WAREHOUSE": str(Path(temp) / "warehouse")}
        with log.open("wb") as stream:
            process = subprocess.Popen(
                command,
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
        try:
            end = time.monotonic() + 180
            while time.monotonic() < end:
                output = log.read_text(encoding="utf-8", errors="replace")
                if process.poll() is not None:
                    raise RuntimeError(output[-2400:])
                match = re.search(
                    r"Northstar Retail  (http://127\.0\.0\.1:\d+/)", output
                )
                if match:
                    base = match[1]
                    break
                time.sleep(0.25)
            else:
                raise TimeoutError("Dashboard did not start: " + output[-1600:])
            with urlopen(base + "health", timeout=15) as response:
                health = json.load(response)
            with urlopen(base + "kpis?month=2026-02", timeout=15) as response:
                data = json.load(response)
            with urlopen(base, timeout=15) as response:
                html = response.read()
            if (
                health["batch_id"] != data["batch_id"]
                or len(data["months"]) != 1
                or data["months"][0]["net_sales_before_refunds_eur"] != "30.00"
                or b'id="root"' not in html
            ):
                raise ValueError("Dashboard sample reconciliation failed")
            print("Published sample, dashboard HTML, health and February KPI verified")
        finally:
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/pid", str(process.pid), "/T", "/F"], check=False
                    )
                else:
                    process.terminate()
                process.wait(timeout=20)


if __name__ == "__main__":
    main()
