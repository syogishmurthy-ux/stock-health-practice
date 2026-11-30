# Store Stock Health - practice project

Practice for: Git with Databricks, incremental loads, and promoting the same code
through Dev -> SIT -> Prod.

## Tables
| Table | Grain (one row =) | Load |
|---|---|---|
| dim_product | one product (latest version) | MERGE, all products each run |
| fact_stock_daily | one product, one store, one day | incremental: watermark + 3-day lookback, MERGE |
| product_stock_health | one product, latest day | rebuilt each run |

## Environments
Same code, different `target_schema` job parameter:
`practice_dev`, `practice_sit`, `practice_prod`. Source is shared: `practice_source`.

## Run order
1. `setup/00_create_source_history.sql` - once (2 years of history)
2. Job: 01 dim -> 02 fact -> 03 checks -> 04 health
3. `setup/01_add_new_day_incremental.sql` - simulate the next day
4. Run the job again - only the new day (plus 3-day lookback) is processed

## Branches
- `feature/*` -> PR -> `develop` (Dev and SIT jobs run from develop)
- tag `vX.Y.Z` on `main` -> Prod job runs from the tag
