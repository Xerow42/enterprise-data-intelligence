"""Run the no-account release checks in the active project environment."""

import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

from scripts.start_dashboard import ROOT


def run(*args, env=None):
    subprocess.run(args, cwd=ROOT, env=env, check=True)


def verify():
    py = sys.executable
    env = {**os.environ, "SPARK_LOCAL_IP": "127.0.0.1", "PYTHONUTF8": "1"}
    print("1/5 - Tests Python et lancement du tableau de bord", flush=True)
    run(py, "-m", "unittest", "discover", "-s", "tests", "-v", env=env)
    run(py, "-m", "scripts.check_dashboard", env=env)

    print("2/5 - Stockage local S3, Spark et Azure Blob", flush=True)
    run(py, "-m", "pip", "install", "-r", "cloud/requirements-local.txt", env=env)
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm is None:
        raise RuntimeError(
            "Node.js et npm sont nécessaires aux vérifications complètes"
        )
    run(npm, "ci", "--prefix", "cloud/emulator", "--no-audit", "--no-fund", env=env)
    run(py, "-m", "cloud.local_demo", env=env)

    print("3/5 - Mesure sur 100 000 lignes synthétiques", flush=True)
    run(py, "-m", "scripts.benchmark_sales", env=env)
    print("4/5 - Prévision sur 14 dates réservées au test", flush=True)
    run(
        py,
        "-m",
        "scripts.forecast_demand",
        "data/forecast_demo/daily_units.csv",
        env=env,
    )

    print("5/5 - Évaluation documentaire du modèle local", flush=True)
    model = os.environ.get("NORTHSTAR_OLLAMA_MODEL", "qwen2.5:1.5b")
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:11434/api/tags", timeout=3
        ) as stream:
            installed = {item["name"] for item in json.load(stream)["models"]}
    except (urllib.error.URLError, TimeoutError):
        installed = set()
    if model not in installed:
        print(
            f"Modèle non testé. Pour cette étape, démarrer Ollama avec {model} installé."
        )
    else:
        env["NORTHSTAR_OLLAMA_MODEL"] = model
        for flags in [[], ["--holdout"]]:
            process = subprocess.run(
                [py, "-m", "scripts.evaluate_reports", "--model", *flags],
                cwd=ROOT,
                env=env,
                capture_output=True,
                encoding="utf-8",
                check=True,
            )
            result = json.loads(process.stdout)
            label = "supplémentaire" if flags else "initial"
            total = len(result["cases"])
            print(f"Jeu {label} : {result['correct']}/{total}")
            if total != 20 or result["correct"] < 16:
                raise RuntimeError(
                    "Le score est inférieur au seuil de 80 % sur 20 questions."
                )
    print("Vérifications terminées. Le rendu Power BI se vérifie dans Desktop.")
