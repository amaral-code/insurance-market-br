"""Compares a fresh run with the published numbers. SUSEP restates old months, so 1% is accepted.

Usage: python tests/compare_results.py published.json
"""

import json
import sys
from pathlib import Path

TOLERANCE = 0.01


def flat(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        out.update(flat(v, f"{prefix}{k}.") if isinstance(v, dict) else {prefix + k: v})
    return out


def main() -> None:
    old = flat(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    new = flat(json.loads((Path(__file__).resolve().parents[1] / "results/numbers.json").read_text(encoding="utf-8")))
    different = [k for k, v in old.items() if (abs(new[k] - v) > max(TOLERANCE * abs(v), 5e-4) if isinstance(v, float) else new[k] != v)]
    for k in different:
        print(f"{k}: published {old[k]}, now {new[k]}")
    sys.exit(f"{len(different)} numbers changed" if different else None)


if __name__ == "__main__":
    main()
