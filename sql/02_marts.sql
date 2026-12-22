-- Lines of business. DPVAT (0588, 0589) was a compulsory fund run by a pool, not a market: it is left out.
create or replace table dim_line as
select distinct
    line_id,
    case left(line_id, 2)
        when '05' then 'Auto' when '09' then 'Group life and credit life' when '13' then 'Individual life' when '22' then 'Individual life'
        when '01' then 'Property' when '07' then 'Credit and surety' when '11' then 'Rural' when '10' then 'Housing' when '06' then 'Cargo' when '03' then 'Liability'
        else 'Other' end as line
from stg_insurance
where line_id not in ('0588', '0589');

-- Insurer: the economic group in the latest month, applied to every year. A company bought in 2023 counts
-- for the buyer from the start, so growth by acquisition does not look like growth in sales.
-- Companies that SUSEP files under a residual group stand on their own.
create or replace table dim_company as
with latest as (
    select company_id, arg_max(group_name, month) as group_name from stg_groups group by 1
)
select
    company_id,
    c.company_name,
    case
        when l.group_name = 'BBMAPFRE' then 'Brasilseg (BB and Mapfre)'
        when l.group_name = 'TALANX AG' then 'HDI (Talanx)'
        when l.group_name = 'MAPFRE' then 'Mapfre'
        when l.group_name = 'PORTO SEGURO' then 'Porto'
        when l.group_name = 'TOKIO MARINE' then 'Tokio Marine'
        when l.group_name = 'BRADESCO' then 'Bradesco'
        when l.group_name = 'ITAÚ' then 'Itaú'
        when l.group_name = 'ZURICH' then 'Zurich'
        when l.group_name = 'CAIXA ECONÔMICA S/A' then 'Caixa'
        when c.company_name like 'ALLIANZ%' then 'Allianz'
        when c.company_name like 'ZURICH SANTANDER%' then 'Zurich Santander'
        when l.group_name is null or l.group_name in ('INDEPENDENTE', 'OUTROS GRUPOS', '') then coalesce(c.company_name, company_id)
        else l.group_name end as insurer
from (select distinct company_id from stg_insurance union select distinct company_id from stg_state)
left join stg_companies c using (company_id)
left join latest l using (company_id);

create or replace table fct_insurance as
select
    f.month, d.insurer, l.line,
    sum(written_premium) as written_premium, sum(earned_premium) as earned_premium, sum(claims) as claims, sum(commission) as commission,
    sum(reinsurance_cost) as reinsurance_cost, sum(reinsurance_recovery) as reinsurance_recovery,
    -- twelve-month periods that end in the latest month: 0 is the last one, 1 the one before
    floor(date_diff('month', f.month, (select max(month) from stg_insurance)) / 12)::int as years_ago
from stg_insurance f
join dim_line l using (line_id)
join dim_company d using (company_id)
group by all;

-- By state only direct premium and claims paid are published. Life lines in this file also hold savings products (VGBL),
-- so only auto is kept: it is the line whose total matches the national file (checked in analysis/data.py).
create or replace table fct_state as
select s.month, s.state, d.insurer, l.line, sum(s.written_premium) as written_premium, sum(s.claims_paid) as claims_paid,
    floor(date_diff('month', s.month, (select max(month) from stg_insurance)) / 12)::int as years_ago
from stg_state s
join dim_line l using (line_id)
join dim_company d using (company_id)
where l.line = 'Auto'
group by all;
