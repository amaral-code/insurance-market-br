"""What is published must be what was calculated: README, dashboard, workbook and Power BI."""

import json
import re
import warnings
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from dashboard.build import build as dashboard
from excel.build import base
from powerbi.build import MEASURES, NAME, TABLES

ROOT = Path(__file__).resolve().parents[1]
N = json.loads((ROOT / "results/numbers.json").read_text(encoding="utf-8"))
README = (ROOT / "README.md").read_text(encoding="utf-8")
T, R = N["target"], N["rest_of_market"]


def book(values: bool):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return load_workbook(ROOT / "excel/cenarios-seguros.xlsx", data_only=values)


def test_dashboard_file_is_current():
    assert json.loads((ROOT / "dashboard/data.json").read_text(encoding="utf-8")) == json.loads(json.dumps(dashboard()))


@pytest.mark.parametrize("text", [
    f"{T['loss_ratio']:.1%}", f"{R['loss_ratio']:.1%}", f"{T['commission_ratio']:.1%}", f"{T['commission_ratio_3y']:.1%}", f"{R['commission_ratio']:.1%}",
    f"{T['share']:.1%}", f"{T['share_3y']:.1%}",
    f"R$ {N['commission']['half_the_gap'] / 1e6:.0f} million", f"R$ {N['auto']['plus_3pp']['lost'] / 1e9:.1f} billion",
    f"{N['auto']['plus_3pp']['share_lost']:.0%}", f"{N['market']['real_growth_1y']:.1%}",
])
def test_readme_numbers_come_from_the_results(text):
    assert text in README


def test_workbook_was_calculated_by_excel_and_matches_python():
    s = book(True)["Cenário"]
    assert s["B7"].value == pytest.approx(T["margin"] / 1e6, abs=0.01)
    assert s["D7"].value == pytest.approx(-T["plus_3pp"]["lost"] / 1e6, abs=0.01)
    assert s["B11"].value == pytest.approx(0.03 / (1 - T["commission_ratio"]), abs=1e-3)
    # the price that cancels the extra claims must bring the result back
    assert s["B18"].value == pytest.approx(s["C7"].value)


def test_workbook_has_no_errors_and_no_typed_results():
    for sheet in book(True):
        assert not [c.coordinate for row in sheet.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("#")]
    formulas = book(False)["Cenário"]
    assert all(str(formulas[f"{c}{r}"].value).startswith("=") for r in range(4, 8) for c in "BCDE")


def test_workbook_data_is_current():
    sheet = book(True)["Base"]
    rows = list(sheet.iter_rows(values_only=True))
    assert len(rows) == len(base()) + 1
    assert sum(r[4] for r in rows[1:]) == pytest.approx(base()["Prêmio ganho"].sum())


def test_workbook_has_the_pivot_table():
    assert len(book(False)["Dinâmica"]._pivots) == 1


def test_power_bi_tables_match_the_results():
    f, m = pd.read_csv(ROOT / "powerbi/data/Insurance.csv"), pd.read_csv(ROOT / "powerbi/data/Months.csv")
    last = f[f.Month.isin(m[m["Years ago"] == 0].Month)]
    assert last.Written.sum() == pytest.approx(N["market"]["premium"], rel=1e-6)
    own = last[(last.Insurer == "Mapfre") & (last.Line == "Auto")]
    assert own.Claims.sum() / own.Earned.sum() == pytest.approx(T["loss_ratio"], abs=1e-4)
    assert not f.duplicated(["Month", "Insurer", "Line"]).any()


def test_visuals_and_measures_use_fields_that_exist():
    known = {f"{t}.{c}" for t, spec in TABLES.items() for c in spec["columns"]} | {f"Metrics.{m[0]}" for m in MEASURES}
    used = {ref for path in (ROOT / f"powerbi/{NAME}.Report/definition/pages").rglob("visual.json") for ref in re.findall(r'"queryRef": "([^"]+)"', path.read_text(encoding="utf-8"))}
    assert used and used <= known
    for name, dax, *_ in MEASURES:
        for table, column in re.findall(r"(\w+)\[([^\]]+)\]", dax):
            assert column in TABLES[table]["columns"], name


def test_no_table_with_a_name_reserved_by_power_bi():
    """Power BI Desktop refuses to open a model with a table called Measures."""
    tables = ROOT / "powerbi/Insurance Market.SemanticModel/definition/tables"
    assert not [f for f in tables.glob("*.tmdl") if f.stem.lower() in {"measures", "model"}]
