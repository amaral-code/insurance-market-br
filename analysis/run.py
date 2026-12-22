"""Runs the study and writes results/."""

import json

from analysis import market
from analysis.data import LAST_MONTH, ROOT, warehouse

RESULTS = ROOT / "results"
OWN = ("premium", "earned", "share", "share_3y", "share_change_pp", "loss_ratio", "loss_ratio_3y", "commission_ratio", "margin", "margin_3y")


def rounded(value, digits: int = 4):
    if isinstance(value, dict):
        return {k: rounded(v, digits) for k, v in value.items()}
    return round(value, digits) if isinstance(value, float) else value


def main() -> None:
    con = warehouse()
    lines, insurers = market.lines(con), market.insurers(con)
    own, auto_market = insurers[insurers.line == "Auto"].set_index("insurer").loc[market.TARGET], lines.set_index("line").loc["Auto"].copy()
    versus = market.rest_of_market(con)
    rest = versus[(versus.who == "Rest of market") & (versus.years_ago == 0)].iloc[0]
    earned = float(versus[versus.years_ago == 0].earned.sum())
    auto_market["earned"] = earned
    gap = float(own.commission_ratio - rest.commission_ratio)
    numbers = {
        "last_month": f"{LAST_MONTH[:4]}-{LAST_MONTH[4:]}",
        "market": market.total(con),
        "auto": {"earned": earned, "loss_ratio": float(auto_market.loss_ratio), "margin": float(auto_market.margin), "plus_3pp": market.scenario(auto_market, 3)},
        "target": {
            "insurer": market.TARGET, **{k: float(own[k]) for k in OWN},
            "commission_ratio_3y": float(versus[(versus.who == market.TARGET) & (versus.years_ago == 3)].commission_ratio.iloc[0]), "plus_3pp": market.scenario(own, 3),
        },
        "rest_of_market": {k: float(rest[k]) for k in ("loss_ratio", "commission_ratio", "margin_ratio")},
        "commission": {"gap_pp": 100 * gap, "one_point": float(own.earned / 100), "half_the_gap": float(own.earned * gap / 2)},
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "numbers.json").write_text(json.dumps(rounded(numbers), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    history = market.rolling_loss_ratio(con)
    tables = {
        "lines": lines, "insurers": insurers, "auto_states": market.states(con), "auto_head_office": market.head_office_test(con), "auto_versus": versus,
        "auto_covers": market.covers(con), "auto_loss_ratio": history[history.insurer.isin([*market.PEERS, "Market"])], "premium_history": market.monthly(con),
    }
    for name, table in tables.items():
        table = table.copy()
        for c in table.select_dtypes("number"):
            table[c] = table[c].round(0 if table[c].abs().max() > 1e6 else 5)
        table.to_csv(RESULTS / f"{name}.csv", index=False, lineterminator="\n", date_format="%Y-%m", encoding="utf-8")
    print(f"results written up to {LAST_MONTH}")


if __name__ == "__main__":
    main()
