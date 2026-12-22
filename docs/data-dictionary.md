# Data dictionary

## Source files (SUSEP)

| File | Used for |
|---|---|
| `Ses_seguros.csv` | Premium, claims and commission by company, line and month |
| `SES_UF2.csv` | Direct premium and claims paid by company, line, state and month |
| `Ses_grupos_economicos.csv` | Economic group of each company in each month |
| `Ses_cias.csv` | Company names |

## `results/insurers.csv` (12 months, lines with at least 0.5% share)

| Column | Meaning |
|---|---|
| `premium` | Written premium, R$ |
| `earned` | Earned premium: the part of the premium whose coverage period has passed, R$ |
| `claims` | Claims incurred, R$, including changes in reserves |
| `commission` | Selling cost, R$ |
| `margin` | `earned - claims - commission` |
| `share`, `share_3y`, `share_change_pp` | Share of written premium now, three years ago, and the change in points |
| `loss_ratio`, `loss_ratio_3y` | `claims / earned` |
| `loss_ratio_vs_market_pp` | Points above or below the line |
| `commission_ratio` | `commission / earned` |

## Lines of business

SUSEP group code: 05 auto, 09 group life and credit life, 13 and 22 individual life, 01 property, 07 credit and surety, 11 rural, 10 housing, 06 cargo, 03 liability. Everything else is "Other".
