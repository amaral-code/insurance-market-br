"""Turns results/ into dashboard/data.json, the only file the web page reads."""

import json

import pandas as pd

from analysis.data import ROOT
from analysis.market import PEERS

RESULTS = ROOT / "results"
OUT = ROOT / "dashboard" / "data.json"
PCT = {"d": 1, "suf": "%"}
BI = {"d": 1, "pre": "R$ ", "suf": " bi"}


def short(name: str) -> str:
    """SUHAI SEGURADORA S.A. -> Suhai"""
    if not name.isupper():
        return name
    for cut in (" COMPANHIA", " SEGURADORA", " SEGUROS", " BRASIL SEG", " S.A", " S/A"):
        name = name.split(cut)[0]
    return name.title()


def build() -> dict:
    n = json.loads((RESULTS / "numbers.json").read_text(encoding="utf-8"))
    t = {k: pd.read_csv(RESULTS / f"{k}.csv") for k in ("lines", "insurers", "auto_states", "auto_loss_ratio", "auto_versus", "auto_covers", "premium_history")}
    own, rest, auto = n["target"], n["rest_of_market"], n["auto"]
    order = t["lines"].line.tolist()
    by_line = {line: t["insurers"][t["insurers"].line == line].head(10) for line in order}
    history = t["auto_loss_ratio"].pivot(index="month", columns="insurer", values="loss_ratio")[["Market", "Mapfre", "Porto", "Allianz"]]
    premium = t["premium_history"].pivot(index="month", columns="line", values="premium")[order[:4]]
    versus = t["auto_versus"].pivot(index="years_ago", columns="who", values="commission_ratio").sort_index(ascending=False)
    last_year = int(n["last_month"][:4])
    return {
        "title": "Who is growing in Brazilian insurance, and who is making money",
        "question": "Where should an insurer such as Mapfre compete next year? The auto director decides price and commission; the metrics are share and result before administrative cost.",
        "answer": f"Mapfre has the lowest auto claims among the six largest insurers ({own['loss_ratio']:.1%} of premium, against {rest['loss_ratio']:.1%} for the rest of the market), but pays {own['commission_ratio']:.1%} in commission "
                  f"against {rest['commission_ratio']:.1%}. Closing half of that gap is worth R$ {n['commission']['half_the_gap'] / 1e6:.0f} million a year.",
        "kpis": [
            {"label": "Premium, 12 months", "value": f"R$ {n['market']['premium'] / 1e9:.0f} bi", "note": f"{n['market']['real_growth_1y']:+.1%} above inflation in one year"},
            {"label": "Auto loss ratio", "value": f"{auto['loss_ratio']:.1%}", "note": "claims over earned premium"},
            {"label": "Mapfre's auto share", "value": f"{own['share']:.1%}", "note": f"{own['share_change_pp']:+.1f} pp in three years"},
            {"label": "If auto claims rise 3 pp", "value": f"-R$ {auto['plus_3pp']['lost'] / 1e9:.1f} bi", "note": f"{auto['plus_3pp']['share_lost']:.0%} of the line's result"},
        ],
        "filters": [{"key": "line", "label": "Line of business", "options": order, "value": "Auto"}],
        "charts": [
            {"title": "Largest insurers in the line", "subtitle": "Share of written premium, 12 months, now and three years ago", "type": "bar", "by": "line", "format": PCT,
             "data": {k: {"names": ["Now", "Three years ago"], "rows": [{"label": short(r.insurer), "v": [round(r.share * 100, 2), round(r.share_3y * 100, 2)]} for r in d.itertuples()]} for k, d in by_line.items()},
             "note": "Companies bought by a group count for it in both dates, so an acquisition is not shown as growth."},
            {"title": "Claims and commission of the same insurers", "subtitle": "Share of earned premium, 12 months", "type": "bar", "by": "line", "format": PCT,
             "data": {k: {"names": ["Claims", "Commission"], "rows": [{"label": short(r.insurer), "v": [round(r.loss_ratio * 100, 2), round(r.commission_ratio * 100, 2)]} for r in d.itertuples()]} for k, d in by_line.items()}},
            {"title": "Auto: Mapfre's claims fell while the market's rose", "subtitle": "Claims over earned premium, rolling 12 months", "type": "line", "format": PCT, "zero": False,
             "data": {"x": history.index.tolist(), "series": [{"name": c, "y": (history[c] * 100).round(2).tolist()} for c in history]}},
            {"title": "Auto: but its commission went up", "subtitle": "Commission over earned premium, 12 months to October", "type": "line", "format": PCT,
             "data": {"x": [str(last_year - i) for i in versus.index], "series": [{"name": c, "y": (versus[c] * 100).round(2).tolist()} for c in ("Rest of market", "Mapfre")]}},
            {"title": "Lines of business", "subtitle": "12 months; growth is above inflation, a year", "type": "table", "wide": True,
             "data": {"cols": ["Line", "Premium", "Growth, 1 year", "Growth, 3 years", "Loss ratio", "Three years ago", "Commission"],
                      "rows": [[r.line, round(r.premium / 1e9, 1), *(round(v * 100, 1) for v in (r.real_growth_1y, r.real_growth_3y, r.loss_ratio, r.loss_ratio_3y, r.commission_ratio))] for r in t["lines"].itertuples()],
                      "formats": [{}, BI, PCT, PCT, PCT, PCT, PCT]}},
            {"title": "Four largest lines in today's money", "subtitle": "Written premium, rolling 12 months, R$ billion corrected by the IPCA", "type": "line", "format": {"d": 1},
             "data": {"x": premium.index.tolist(), "series": [{"name": c, "y": premium[c].round(2).tolist()} for c in premium]}},
            {"title": "Auto premium that goes back in claims, by state", "subtitle": "Claims paid over written premium, whole market, 12 months", "type": "brazil", "format": {"d": 0, "suf": "%"}, "min": 50,
             "data": {"values": {r.state: round(r.claims_ratio * 100, 1) for r in t["auto_states"].itertuples()}, "notes": {r.state: f"premium R$ {r.premium / 1e9:.1f} bi" for r in t["auto_states"].itertuples()}},
             "note": "Not shown by insurer: some book premium at the head office. Mapfre has 66% of its auto premium in São Paulo and 32% of its claims."},
        ],
        "source": f"SUSEP, complete SES base, 12 months to {n['last_month']}; IPCA from the Central Bank. DPVAT and savings plans are not included. Peers: {', '.join(PEERS)}.",
        "repo": "https://github.com/amaral-code/insurance-market-br",
    }


def main() -> None:
    OUT.write_text(json.dumps(build(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print("dashboard/data.json written")


if __name__ == "__main__":
    main()
