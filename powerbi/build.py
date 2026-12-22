"""Writes the tables read by Power BI and the PBIP project."""

from pathlib import Path

from analysis.data import warehouse
from powerbi.pbip import build, text, visual

HERE = Path(__file__).resolve().parent
NAME = "Insurance Market"
DATA_URL = "https://raw.githubusercontent.com/amaral-code/insurance-market-br/main/powerbi/data/"
MONEY = "\\R\\$ #,0.0,,,\\ \\b\\i"
TABLES = {
    "Insurance": {"columns": {"Month": "dateTime", "Insurer": "string", "Line": "string", "Written": "int64", "Earned": "int64", "Claims": "int64", "Commission": "int64", "Written real": "int64"},
                  "hidden": ("Written", "Earned", "Claims", "Commission", "Written real")},
    "States": {"columns": {"Month": "dateTime", "State": "string", "Line": "string", "Written": "int64", "Claims paid": "int64"}, "hidden": ("Written", "Claims paid")},
    "Months": {"columns": {"Month": "dateTime", "Year": "int64", "Years ago": "int64"}, "formats": {"Month": "mmm yyyy"}},
    "Lines": {"columns": {"Line": "string"}},
}
MEASURES = [
    ("Premium", "CALCULATE(SUM(Insurance[Written]), Months[Years ago] = 0)", MONEY, "Written premium of the last 12 months."),
    ("Share", "DIVIDE([Premium], CALCULATE([Premium], REMOVEFILTERS(Insurance[Insurer])))", "0.0%", "Share of the line or of the market, last 12 months."),
    ("Share three years ago", "DIVIDE(CALCULATE(SUM(Insurance[Written]), Months[Years ago] = 3), CALCULATE(SUM(Insurance[Written]), Months[Years ago] = 3, REMOVEFILTERS(Insurance[Insurer])))", "0.0%", "Same calculation, three years before."),
    ("Share change (pp)", "100 * ([Share] - [Share three years ago])", "+0.0;-0.0;0.0", "Percentage points in three years."),
    ("Loss ratio", "CALCULATE(DIVIDE(SUM(Insurance[Claims]), SUM(Insurance[Earned])), Months[Years ago] = 0)", "0.0%", "Claims incurred over earned premium, last 12 months."),
    ("Commission ratio", "CALCULATE(DIVIDE(SUM(Insurance[Commission]), SUM(Insurance[Earned])), Months[Years ago] = 0)", "0.0%", "Commission over earned premium, last 12 months."),
    ("Result", "CALCULATE(SUM(Insurance[Earned]) - SUM(Insurance[Claims]) - SUM(Insurance[Commission]), Months[Years ago] = 0)", MONEY, "Before reinsurance, administrative cost and taxes."),
    ("Real growth", "DIVIDE(CALCULATE(SUM(Insurance[Written real]), Months[Years ago] = 0), CALCULATE(SUM(Insurance[Written real]), Months[Years ago] = 1)) - 1", "0.0%", "One year, above inflation."),
    ("Loss ratio, 12 months", "VAR last = MAX(Months[Month]) VAR period = DATESINPERIOD(Months[Month], last, -12, MONTH) RETURN CALCULATE(DIVIDE(SUM(Insurance[Claims]), SUM(Insurance[Earned])), REMOVEFILTERS(Months), period)", "0.0%", "Rolling, for the line chart."),
    ("Claims paid by state", "CALCULATE(DIVIDE(SUM(States[Claims paid]), SUM(States[Written])), Months[Years ago] = 0)", "0.0%", "Claims paid over written premium, whole market."),
    ("Premium by state", "CALCULATE(SUM(States[Written]), Months[Years ago] = 0)", MONEY, "Written premium by state, last 12 months."),
]


def tables() -> dict:
    con = warehouse()
    # small insurers are added together: the totals stay right and the file stays small
    con.execute("""create temp table big as
        with p as (select insurer, line, sum(written_premium) as premium from fct_insurance where years_ago <= 3 group by all),
             s as (select insurer, premium >= 0.01 * sum(premium) over (partition by line) as large from p)
        select insurer, bool_or(large) as keep from s group by 1""")
    return {
        "Insurance": con.execute("""select month as "Month", case when keep then insurer else 'Others' end as "Insurer", line as "Line", round(sum(written_premium))::bigint as "Written",
            round(sum(earned_premium))::bigint as "Earned", round(sum(claims))::bigint as "Claims", round(sum(commission))::bigint as "Commission", round(sum(written_premium / price_index))::bigint as "Written real"
            from fct_insurance join ipca using (month) left join big using (insurer) where years_ago <= 5 group by all order by 1, 2, 3""").df(),
        "States": con.execute("""select month as "Month", state as "State", line as "Line", round(sum(written_premium))::bigint as "Written", round(sum(claims_paid))::bigint as "Claims paid"
            from fct_state where years_ago <= 3 and line = 'Auto' group by all order by 1, 2, 3""").df(),
        "Months": con.execute("""select distinct month as "Month", year(month) as "Year", years_ago as "Years ago" from fct_insurance where years_ago <= 5 order by 1""").df(),
        "Lines": con.execute("""select distinct line as "Line" from fct_insurance order by 1""").df(),
    }


def pages() -> list:
    cards = ["Premium", "Real growth", "Loss ratio", "Result"]
    head = visual("lineFilter", "slicer", (1500, 20, 380, 90), {"Values": ["Lines.Line"]}, "Line of business")
    return [
        ("market", "Market", [
            text("title", (40, 20, 1300, 90), "Brazilian insurance market", "Last 12 months. Source: SUSEP. DPVAT and savings plans are not included."), head,
            *[visual(f"card{i}", "card", (40 + i * 470, 130, 430, 150), {"Values": [f"Measures.{m}"]}, m) for i, m in enumerate(cards)],
            visual("byInsurer", "tableEx", (40, 310, 1100, 730), {"Values": ["Insurance.Insurer", *[f"Measures.{m}" for m in ("Premium", "Share", "Share change (pp)", "Loss ratio", "Commission ratio", "Result")]]}, "Insurers", ("Measures.Premium", "Descending")),
            visual("byLine", "clusteredBarChart", (1180, 310, 700, 730), {"Category": ["Lines.Line"], "Y": ["Measures.Loss ratio"]}, "Loss ratio by line", ("Measures.Loss ratio", "Descending"))]),
        ("claims", "Claims over time", [
            text("title", (40, 20, 1300, 90), "Loss ratio over time", "Rolling 12 months, so one storm does not look like a trend."), head,
            visual("insurerFilter", "slicer", (1100, 20, 380, 90), {"Values": ["Insurance.Insurer"]}, "Insurer"),
            visual("lossLine", "lineChart", (40, 130, 1840, 910), {"Category": ["Months.Month"], "Y": ["Measures.Loss ratio, 12 months"]}, "Claims over earned premium")]),
        ("states", "Auto by state", [
            text("title", (40, 20, 1840, 90), "Auto by state, whole market", "By insurer the state is not reliable: some book premium at the head office."),
            visual("stateRatio", "clusteredBarChart", (40, 130, 900, 910), {"Category": ["States.State"], "Y": ["Measures.Claims paid by state"]}, "Claims paid over written premium", ("Measures.Claims paid by state", "Descending")),
            visual("statePremium", "clusteredBarChart", (980, 130, 900, 910), {"Category": ["States.State"], "Y": ["Measures.Premium by state"]}, "Written premium", ("Measures.Premium by state", "Descending"))]),
    ]


def main() -> None:
    (HERE / "data").mkdir(exist_ok=True)
    for name, table in tables().items():
        table.to_csv(HERE / "data" / f"{name}.csv", index=False, lineterminator="\n", encoding="utf-8", date_format="%Y-%m-%d")
    build(HERE, NAME, DATA_URL, TABLES, MEASURES, [("Insurance.Month", "Months.Month"), ("Insurance.Line", "Lines.Line"), ("States.Month", "Months.Month"), ("States.Line", "Lines.Line")], pages())
    print("Power BI project written")


if __name__ == "__main__":
    main()
