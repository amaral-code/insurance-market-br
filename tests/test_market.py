import io
import zipfile

import pytest

from analysis import market
from analysis.data import QualityError, check, warehouse
from extract.susep import RemoteFile, to_utf8
from tests.make_fixture import write


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    folder = tmp_path_factory.mktemp("raw")
    write(folder)
    return warehouse(folder, "202412")


def test_dpvat_and_savings_plans_stay_out(con):
    assert con.execute("select sum(written_premium) from fct_insurance where years_ago = 0").fetchone()[0] == pytest.approx(12 * 701.5)
    assert con.execute("select sum(written_premium) from fct_state where years_ago = 0").fetchone()[0] == pytest.approx(12 * 701.5)


def test_acquisition_is_not_growth(con):
    """The bought company counts for the buyer in every year."""
    d = market.insurers(con).set_index("insurer")
    assert set(d.index) == {"Mapfre", "HDI (Talanx)"}
    assert d.share["HDI (Talanx)"] == pytest.approx(601 / 701.5)
    assert d.share_change_pp["HDI (Talanx)"] == pytest.approx(0)


def test_ratios_and_margin(con):
    d = market.insurers(con).set_index("insurer").loc["Mapfre"]
    assert d.loss_ratio == pytest.approx(0.5)
    assert d.commission_ratio == pytest.approx(0.2)
    assert d.margin == pytest.approx(12 * 30)
    assert d.loss_ratio_vs_market_pp == pytest.approx(100 * (0.5 - 440 / 700))


def test_the_insurer_is_not_in_its_own_benchmark(con):
    d = market.rest_of_market(con)
    rest = d[(d.years_ago == 0) & (d.who == "Rest of market")].iloc[0]
    assert rest.loss_ratio == pytest.approx(390 / 600)


def test_rolling_ratio_starts_with_twelve_months(con):
    d = market.rolling_loss_ratio(con)
    assert str(d.month.min().date()) == "2020-12-01"


def test_scenario(con):
    out = market.scenario(market.insurers(con).set_index("insurer").loc["Mapfre"], 3)
    assert out["lost"] == pytest.approx(1200 * 0.03)
    assert out["share_lost"] == pytest.approx(0.1)


@pytest.mark.parametrize(("damage", "message"), [
    ("insert into stg_insurance select * from stg_insurance limit 1", "twice"),
    ("delete from stg_insurance where month = '2022-05-01'", "month missing"),
    ("update fct_state set written_premium = written_premium * 1.01 where year(month) = 2023", "auto premium differs"),
    ("update stg_state set state = 'S' where month = '2022-05-01'", "state that does not exist"),
])
def test_quality_checks_catch_planted_errors(tmp_path, damage, message):
    write(tmp_path)
    broken = warehouse(tmp_path, "202412")
    broken.execute(damage)
    with pytest.raises(QualityError, match=message):
        check(broken)


def test_changed_number_format_stops_the_run(tmp_path):
    write(tmp_path)
    file = tmp_path / "Ses_seguros.csv"
    file.write_text(file.read_text(encoding="utf-8").replace("100,50", "R$ 100,50"), encoding="utf-8")
    with pytest.raises(Exception, match="Could not convert"):
        warehouse(tmp_path, "202412")


class FakeServer:
    """Answers partial requests from memory."""

    def __init__(self, body: bytes):
        self.body, self.sent = body, 0

    def get(self, url, headers, timeout):
        first, last = (int(x) for x in headers["Range"].removeprefix("bytes=").split("-"))
        part = self.body[first:last + 1]
        self.sent += len(part)
        return type("Answer", (), {"status_code": 206, "content": part, "headers": {"Content-Range": f"bytes {first}-{last}/{len(self.body)}"}, "raise_for_status": lambda self: None})()


def test_only_the_wanted_member_is_downloaded(tmp_path):
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", zipfile.ZIP_STORED) as z:
        z.writestr("big.csv", b"x" * 5_000_000)
        z.writestr("small.csv", "PREVIDÊNCIA – ação".encode("cp1252"))
    server = FakeServer(memory.getvalue())
    with zipfile.ZipFile(io.BufferedReader(RemoteFile("http://test", server), 1 << 16)) as z:
        to_utf8(z.open("small.csv"), tmp_path / "small.csv")
    assert (tmp_path / "small.csv").read_text(encoding="utf-8") == "PREVIDÊNCIA – ação"
    assert server.sent < 500_000
