-- Text files to typed tables. A cast that fails stops the run: a changed format must not become NULL.
create or replace macro money(x) as cast(replace(x, ',', '.') as decimal(18, 2));

create or replace table stg_insurance as
select
    strptime(damesano, '%Y%m')::date as month,
    trim(coenti) as company_id,
    trim(coramo) as line_id,
    money(premio_direto) as written_premium,
    money(premio_ganho) as earned_premium,
    money(sinistro_ocorrido) as claims,
    money(desp_com) as commission,
    money(despesa_resseguros) as reinsurance_cost,
    money(receita_resseguro) as reinsurance_recovery
from read_csv(getvariable('raw') || '/Ses_seguros.csv', delim = ';', header = true, all_varchar = true, quote = '')
where damesano between '201401' and getvariable('last_month');  -- the claims field used here starts in 2014

create or replace table stg_state as
select
    strptime(damesano, '%Y%m')::date as month,
    trim(coenti) as company_id,
    trim(ramos) as line_id,
    UF as state,
    money(premio_dir) as written_premium,
    money(sin_dir) as claims_paid
from read_csv(getvariable('raw') || '/SES_UF2.csv', delim = ';', header = true, all_varchar = true, quote = '')
where damesano between '201401' and getvariable('last_month');

-- one row in this file is cut in the middle, hence null_padding
create or replace table stg_groups as
select strptime(damesano, '%Y%m')::date as month, trim(coenti) as company_id, any_value(trim(nogrupo)) as group_name
from read_csv(getvariable('raw') || '/Ses_grupos_economicos.csv', delim = ';', header = true, all_varchar = true, quote = '', null_padding = true, strict_mode = false)
where damesano between '201401' and getvariable('last_month')
group by all;

create or replace table stg_companies as
select trim(Coenti) as company_id, any_value(trim(Noenti)) as company_name
from read_csv(getvariable('raw') || '/Ses_cias.csv', delim = ';', header = true, all_varchar = true, quote = '')
group by 1;
