# Brazilian insurance market: who grows, and who makes money

**Where should an insurer such as Mapfre compete in auto next year: price or commission?** The auto director decides. The metrics that move are market share and the result of the line.

[**Open the dashboard**](https://amaral-code.github.io/insurance-market-br/) · [Scenario workbook (Excel)](excel/cenarios-seguros.xlsx) · [One-page summary](docs/one-page-summary.md) · [Power BI project](powerbi/) · [Resumo em português](#resumo-em-português)

[![CI](https://github.com/amaral-code/insurance-market-br/actions/workflows/ci.yml/badge.svg)](https://github.com/amaral-code/insurance-market-br/actions/workflows/ci.yml)

![Dashboard: share, claims and commission by insurer](docs/images/dashboard.png)

## Executive summary

Twelve months to October 2026. "Three years ago" is the twelve months to October 2023.

1. **The market stopped growing.** Premium was R$ 212 billion, 0.7% above inflation in one year. Credit and surety grew 13.7% and housing 7.0%; rural insurance fell 13.5%.
2. **Mapfre has the lowest auto claims among the six largest insurers and still lost share.** It spends 49.8% of its premium on claims, against 62.1% in the rest of the market. Its share went from 6.2% to 5.4%. Allianz gained 2.8 points, with claims at 67.0%.
3. **The advantage goes to commission.** Mapfre's commission rose from 22.1% to 30.8% of premium. The rest of the market pays 21.4%.

**Recommendation:** review commission before price. Each point of commission is worth R$ 33 million a year to Mapfre, and closing half of the gap is worth R$ 156 million if sales hold. Start with hull cover, where it pays 34% against 22% in the market and has no advantage in claims.

**Risk:** three more points of auto claims cost the market R$ 1.9 billion, 18% of the result of the line. For Mapfre it is R$ 99 million, 15%.

## Excel workbook

[`cenarios-seguros.xlsx`](excel/cenarios-seguros.xlsx) (in Portuguese) answers "if auto claims rise 3 points, how much result is lost?" for any insurer and line. Assumptions, calculation and data are in separate sheets. It has live formulas with XLOOKUP, a grid of claims by price increase and a pivot table. Tests check it against the Python results.

## How it works

```
SUSEP zip → 4 files read through HTTP Range → DuckDB + SQL (quality checks) → Python → dashboard, Excel, Power BI
```

| Folder | What is there |
|---|---|
| `extract/` | Reads only the files it needs inside SUSEP's 583 MB zip |
| `sql/` | Cleaning, lines of business, insurer groups, facts by month |
| `analysis/` | Growth, share, claims, commission, scenario, quality checks |
| `excel/` | Workbook generator and the Excel script that adds the pivot table |
| `powerbi/` | Power BI project (PBIP): 11 measures, 3 pages |
| `dashboard/` | Static page published on GitHub Pages |
| `results/` | Every number quoted here |

## Run it

Python 3.13, no login.

```
pip install -r requirements.txt
python run.py
powershell -File excel/finish.ps1   # Windows with Excel: calculates the workbook and adds the pivot table
pytest
```

To open the Power BI report, open `powerbi/Insurance Market.pbip` in Power BI Desktop and refresh.

## Limits

- **The commission gap is a fact; the saving is a scenario.** SUSEP does not show the sales channel. If the higher commission pays for a bank or partner channel, cutting it may cost sales.
- Claims include changes in reserves, so a release of old reserves lowers the ratio without fewer accidents. The liability cover, at 38% against 68% in the market, deserves that question first.
- "Result" here is earned premium minus claims and commission. Reinsurance, administrative cost, investment income and taxes are outside.
- Companies bought by a group count for it in every year. HDI's share would otherwise look as if it had more than doubled, only because it bought Liberty.
- No view by insurer and state: Mapfre books 66% of its auto premium in São Paulo and 32% of its claims, so the state of the premium is not the state of the customer.

## Data

SUSEP, [complete SES base](https://www2.susep.gov.br/menuestatistica/ses/principal.aspx), extracted on 2026-12-22, data to October 2026. Inflation: IPCA, [Central Bank series 433](https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados?formato=json). DPVAT and savings plans are left out. Column by column: [data dictionary](docs/data-dictionary.md). Choices: [decisions](docs/decisions.md).

## Resumo em português

**Pergunta:** no seguro de automóvel, uma seguradora como a Mapfre deve competir por preço ou por comissão?

- O mercado emitiu R$ 212 bilhões em 12 meses, só 0,7% acima da inflação.
- A Mapfre tem a menor sinistralidade de auto entre as seis maiores (49,8%, contra 62,1% no resto do mercado) e mesmo assim caiu de 6,2% para 5,4% de participação.
- A comissão dela subiu de 22,1% para 30,8% do prêmio. O resto do mercado paga 21,4%.

**Recomendação:** rever a comissão antes do preço. Fechar metade da diferença vale R$ 156 milhões por ano, se as vendas se mantiverem. A planilha em Excel simula sinistralidade, comissão, reajuste e perda de clientes para qualquer seguradora.
