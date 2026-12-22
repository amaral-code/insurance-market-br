"""Builds the DuckDB tables and stops if the two SUSEP files disagree."""

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
LAST_MONTH = "202610"


class QualityError(Exception):
    pass


def ipca(raw: Path = RAW) -> pd.DataFrame:
    """Price index by month, last month = 1."""
    df = pd.DataFrame(json.loads((raw / "ipca.json").read_text(encoding="utf-8")))
    df["month"] = pd.to_datetime(df.data, format="%d/%m/%Y")
    index = (1 + df.valor.astype(float) / 100).cumprod()
    out = pd.DataFrame({"month": df.month, "price_index": index})
    out = out[out.month <= pd.to_datetime(LAST_MONTH, format="%Y%m")]
    out["price_index"] /= out.price_index.iloc[-1]
    return out


def warehouse(raw: Path = RAW, last_month: str = LAST_MONTH) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("set enable_progress_bar = false")
    con.execute(f"set variable raw = '{raw.as_posix()}'; set variable last_month = '{last_month}'")
    for file in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(file.read_text(encoding="utf-8"))
    con.register("ipca", ipca(raw))
    check(con)
    return con


def check(con: duckdb.DuckDBPyConnection) -> None:
    """Each query must return no rows."""
    checks = {
        "same company, line and month twice": "select company_id, line_id, month from stg_insurance group by all having count(*) > 1",
        "month missing": "select 1 from (select count(distinct month) n, date_diff('month', min(month), max(month)) + 1 m from stg_insurance) where n <> m",
        "auto premium differs between the national file and the state file": """
            select y from (select year(month) y, sum(written_premium) a from fct_insurance where line = 'Auto' group by 1)
            join (select year(month) y, sum(written_premium) b from fct_state where line = 'Auto' group by 1) using (y) where y >= 2022 and abs(a / b - 1) > 0.001""",
        "company without a name": "select company_id from dim_company where insurer is null",
        "state that does not exist": "select distinct state from stg_state where length(state) <> 2",
    }
    failed = [name for name, sql in checks.items() if con.execute(sql).fetchone()]
    if failed:
        raise QualityError("; ".join(failed))
