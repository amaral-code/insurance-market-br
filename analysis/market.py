"""Size, growth, share and claims by line of business and by insurer.

Every period has twelve months and ends in the latest month, so there is no season to correct.
Loss ratio = claims incurred / earned premium. Margin = earned premium - claims - commission; it is before
reinsurance, administrative cost and taxes.
"""

import pandas as pd

MARGIN = "sum(earned_premium - claims - commission)"
TARGET = "Mapfre"
PEERS = ["Porto", "HDI (Talanx)", "Allianz", "Tokio Marine", "Bradesco", "Mapfre"]


def lines(con) -> pd.DataFrame:
    """One row per line, with growth above inflation in one and three years."""
    return con.execute(f"""
        with p as (
            select line, years_ago, sum(written_premium)::double as premium, sum(written_premium / price_index)::double as real_premium,
                sum(claims)::double / sum(earned_premium)::double as loss_ratio, sum(commission)::double / sum(earned_premium)::double as commission_ratio, {MARGIN}::double as margin
            from fct_insurance join ipca using (month) where years_ago in (0, 1, 3) group by all
        )
        select a.line, a.premium, a.premium / sum(a.premium) over () as share_of_market,
            a.real_premium / b.real_premium - 1 as real_growth_1y, pow(a.real_premium / c.real_premium, 1 / 3.0) - 1 as real_growth_3y,
            a.loss_ratio, c.loss_ratio as loss_ratio_3y, a.commission_ratio, a.margin
        from p a join p b on b.line = a.line and b.years_ago = 1 join p c on c.line = a.line and c.years_ago = 3
        where a.years_ago = 0 order by a.premium desc""").df()


def total(con) -> dict:
    row = con.execute("""
        select sum(written_premium) filter (years_ago = 0)::double as premium,
            sum(written_premium / price_index) filter (years_ago = 0)::double / sum(written_premium / price_index) filter (years_ago = 1)::double - 1 as real_growth_1y,
            pow(sum(written_premium / price_index) filter (years_ago = 0)::double / sum(written_premium / price_index) filter (years_ago = 3)::double, 1 / 3.0) - 1 as real_growth_3y,
            sum(claims) filter (years_ago = 0)::double / sum(earned_premium) filter (years_ago = 0)::double as loss_ratio
        from fct_insurance join ipca using (month)""").df().iloc[0]
    return {k: float(v) for k, v in row.items()}


def insurers(con) -> pd.DataFrame:
    """Share and loss ratio by insurer inside each line, now and three years ago."""
    return con.execute(f"""
        with p as (
            select line, insurer, years_ago, sum(written_premium)::double as premium, sum(earned_premium)::double as earned, sum(claims)::double as claims,
                sum(commission)::double as commission, {MARGIN}::double as margin
            from fct_insurance where years_ago in (0, 3) group by all
        ), s as (
            select *, premium / sum(premium) over (partition by line, years_ago) as share, claims / nullif(earned, 0) as loss_ratio, commission / nullif(earned, 0) as commission_ratio,
                sum(claims) over (partition by line, years_ago) / sum(earned) over (partition by line, years_ago) as market_loss_ratio
            from p
        )
        select a.line, a.insurer, a.premium, a.earned, a.claims, a.commission, a.margin, a.share, coalesce(b.share, 0) as share_3y, 100 * (a.share - coalesce(b.share, 0)) as share_change_pp,
            a.loss_ratio, b.loss_ratio as loss_ratio_3y, 100 * (a.loss_ratio - a.market_loss_ratio) as loss_ratio_vs_market_pp, a.commission_ratio, b.margin as margin_3y, b.earned as earned_3y
        from s a left join s b on b.line = a.line and b.insurer = a.insurer and b.years_ago = 3
        where a.years_ago = 0 and a.share >= 0.005 order by a.line, a.premium desc, a.insurer""").df()


def rolling_loss_ratio(con, line: str = "Auto") -> pd.DataFrame:
    """Twelve-month loss ratio by insurer. One month alone jumps with hail and floods."""
    return con.execute("""
        with m as (
            select month, insurer, sum(claims)::double as claims, sum(earned_premium)::double as earned from fct_insurance where line = $line group by all
            union all select month, 'Market', sum(claims)::double, sum(earned_premium)::double from fct_insurance where line = $line group by all
        )
        select month, insurer, sum(claims) over w / sum(earned) over w as loss_ratio, count(*) over w as months from m
        window w as (partition by insurer order by month rows 11 preceding)
        qualify months = 12 order by month, insurer""", {"line": line}).df().drop(columns="months")


def states(con, line: str = "Auto") -> pd.DataFrame:
    """Whole market only. By insurer the state is not reliable: see head_office_test."""
    return con.execute("""
        select state, sum(written_premium) filter (years_ago = 0)::double as premium,
            (sum(claims_paid) filter (years_ago = 0))::double / (sum(written_premium) filter (years_ago = 0))::double as claims_ratio,
            sum(written_premium / price_index) filter (years_ago = 0)::double / sum(written_premium / price_index) filter (years_ago = 3)::double - 1 as real_growth_3y
        from fct_state join ipca using (month) where line = $line and years_ago in (0, 3) group by 1 order by 2 desc""", {"line": line}).df()


def head_office_test(con, line: str = "Auto") -> pd.DataFrame:
    """Share of premium and of claims booked in São Paulo. Far apart means the premium is booked at the head office."""
    return con.execute("""
        select insurer, sum(written_premium)::double as premium, (sum(written_premium) filter (state = 'SP'))::double / sum(written_premium)::double as premium_in_sp,
            (sum(claims_paid) filter (state = 'SP'))::double / sum(claims_paid)::double as claims_in_sp
        from fct_state where line = $line and years_ago = 0 group by 1 order by 2 desc limit 8""", {"line": line}).df()


def monthly(con) -> pd.DataFrame:
    """Twelve-month premium in today's money, by line."""
    return con.execute("""
        with m as (select month, line, sum(written_premium / price_index)::double / 1e9 as premium from fct_insurance join ipca using (month) group by all)
        select month, line, sum(premium) over w as premium, count(*) over w as months from m
        window w as (partition by line order by month rows 11 preceding) qualify months = 12 order by month, line""").df().drop(columns="months")


def scenario(row: pd.Series, claims_pp: float) -> dict:
    """What a higher loss ratio does to the margin, everything else equal."""
    lost = row.earned * claims_pp / 100
    return {"margin": float(row.margin), "lost": float(lost), "share_lost": float(lost / row.margin)}


def rest_of_market(con, line: str = "Auto", insurer: str = TARGET) -> pd.DataFrame:
    """The insurer against everyone else, by year. The insurer is not inside its own benchmark."""
    return con.execute(f"""
        select years_ago, case when insurer = $insurer then insurer else 'Rest of market' end as who, sum(earned_premium)::double as earned,
            sum(claims)::double / sum(earned_premium)::double as loss_ratio, sum(commission)::double / sum(earned_premium)::double as commission_ratio,
            ({MARGIN})::double / sum(earned_premium)::double as margin_ratio
        from fct_insurance where line = $line and years_ago <= 11 group by all order by years_ago, who""", {"line": line, "insurer": insurer}).df()


def covers(con, insurer: str = TARGET) -> pd.DataFrame:
    """Auto by cover: hull, liability and assistance behave very differently."""
    return con.execute("""
        select case line_id when '0531' then 'Hull' when '0553' then 'Liability to others' when '0542' then 'Assistance' else 'Other auto covers' end as cover,
            case when insurer = $insurer then insurer else 'Rest of market' end as who, sum(earned_premium)::double as earned,
            sum(claims)::double / sum(earned_premium)::double as loss_ratio, sum(commission)::double / sum(earned_premium)::double as commission_ratio
        from stg_insurance join dim_line using (line_id) join dim_company using (company_id)
        where line = 'Auto' and month > (select max(month) - interval 12 month from stg_insurance) group by all order by cover, who""", {"insurer": insurer}).df()
