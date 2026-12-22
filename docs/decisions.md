# Decisions

**Read part of the zip.** SUSEP publishes one 583 MB file. The server accepts partial requests, so the code reads the index at the end of the zip and downloads only the files it needs.

**Loss ratio is claims incurred over earned premium.** Claims paid or written premium would mix policies of different years. The state view is the exception: only claims paid and written premium exist there, and the page says so.

**Twelve-month windows.** Hail, floods and harvest have a season. Windows of twelve months ending in the last published month compare like with like.

**The group of today, for every year.** Growth by acquisition is not growth in sales.

**The insurer is compared with the rest of the market.** With Mapfre inside its own benchmark the gap would look smaller.

**Growth above inflation.** Each month's premium is corrected by the IPCA to October 2026 money.

**DPVAT left out.** It was a compulsory fund managed by a pool, not a market.

**Only auto by state.** The state file mixes savings plans with life insurance. Auto is the line whose total matches the national file; a check stops the run if they differ by more than 0.1%.

**State by insurer rejected.** Comparing where premium and claims are booked showed that Mapfre books premium at the head office. See `results/auto_head_office.csv`.

**Excel writes the pivot table.** Python writes the workbook and Excel itself, through a short script, adds the pivot table and calculates. The published file is the calculated one.
