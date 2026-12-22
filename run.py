"""One command for the whole project: python run.py

Downloads four SUSEP files, builds the tables, runs the analysis, and writes the dashboard, the workbook and Power BI.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = [sys.executable, "-X", "utf8"]
STEPS = [
    ("download", [*PYTHON, "-m", "extract.susep"], ROOT),
    ("analysis", [*PYTHON, "-m", "analysis.run"], ROOT),
    ("dashboard", [*PYTHON, "-m", "dashboard.build"], ROOT),
    ("workbook", [*PYTHON, "-m", "excel.build"], ROOT),
    ("Power BI", [*PYTHON, "-m", "powerbi.build"], ROOT),
]

if __name__ == "__main__":
    for name, command, folder in STEPS:
        print(f"== {name}", flush=True)
        subprocess.run(command, cwd=folder, check=True)
