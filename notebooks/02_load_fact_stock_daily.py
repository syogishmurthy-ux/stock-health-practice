# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 02 - Load fact_stock_daily (INCREMENTAL)
# MAGIC **Grain:** one row per product_id, store_id, stock_date.
# MAGIC **Load type:** incremental with a watermark + 3-day lookback, written with MERGE.
# MAGIC - First run: table is empty, watermark = 1900-01-01, so all 2 years load (the backfill).
# MAGIC - Next runs: only dates after (last loaded date - 3 days) are read. Late corrections get fixed.
# MAGIC - Re-run the same day: MERGE updates the same rows, so no duplicates.

# COMMAND ----------

# Read which environment to run in
dbutils.widgets.text("target_schema", "practice_dev")
target_schema = dbutils.widgets.get("target_schema")

allowed_schemas = ["practice_dev", "practice_sit", "practice_prod"]
if target_schema not in allowed_schemas:
    raise ValueError(f"target_schema must be one of {allowed_schemas}, got '{target_schema}'")

# Set catalog and schema separately (serverless rejects the two-part USE SCHEMA)
spark.sql("USE CATALOG workspace")
spark.sql(f"USE SCHEMA {target_schema}")
print(f"Running in workspace.{target_schema}")

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE TABLE IF NOT EXISTS fact_stock_daily (
# MAGIC     product_id        STRING,
# MAGIC     store_id          STRING,
# MAGIC     stock_date        DATE,
# MAGIC     quantity_on_hand  INT,
# MAGIC     is_on_sale        BOOLEAN,
# MAGIC     loaded_timestamp  TIMESTAMP
# MAGIC );

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TEMP VIEW new_stock_rows AS
# MAGIC
# MAGIC -- Step 1: watermark = last date already loaded (1900-01-01 when the table is empty)
# MAGIC WITH last_loaded_date AS (
# MAGIC     SELECT COALESCE(MAX(stock_date), DATE'1900-01-01') AS last_stock_date
# MAGIC     FROM fact_stock_daily
# MAGIC ),
# MAGIC
# MAGIC -- Step 2: read only new source rows, going 3 days back to catch late corrections
# MAGIC new_sku_rows AS (
# MAGIC     SELECT
# MAGIC         CAST(CAST(sku_stock.product_number AS BIGINT) AS STRING) AS product_id,
# MAGIC         sku_stock.store_id,
# MAGIC         sku_stock.stock_date,
# MAGIC         sku_stock.quantity_on_hand,
# MAGIC         sku_stock.markdown_flag
# MAGIC     FROM workspace.practice_source.sku_stock AS sku_stock
# MAGIC     CROSS JOIN last_loaded_date
# MAGIC     WHERE sku_stock.stock_date > date_sub(last_loaded_date.last_stock_date, 3)
# MAGIC )
# MAGIC
# MAGIC -- Step 3: roll SKUs (sizes) up to product + store + day.
# MAGIC --         On sale only when ALL sizes are marked 'Y' (text, not boolean).
# MAGIC SELECT
# MAGIC     product_id,
# MAGIC     store_id,
# MAGIC     stock_date,
# MAGIC     SUM(quantity_on_hand)   AS quantity_on_hand,
# MAGIC     MIN(markdown_flag) = 'Y' AS is_on_sale
# MAGIC FROM new_sku_rows
# MAGIC GROUP BY product_id, store_id, stock_date;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Step 4: write with MERGE so re-runs and the lookback never create duplicates
# MAGIC MERGE INTO fact_stock_daily AS target_stock
# MAGIC USING new_stock_rows AS source_stock
# MAGIC     ON  target_stock.product_id = source_stock.product_id
# MAGIC     AND target_stock.store_id   = source_stock.store_id
# MAGIC     AND target_stock.stock_date = source_stock.stock_date
# MAGIC WHEN MATCHED THEN UPDATE SET
# MAGIC     target_stock.quantity_on_hand = source_stock.quantity_on_hand,
# MAGIC     target_stock.is_on_sale       = source_stock.is_on_sale,
# MAGIC     target_stock.loaded_timestamp = current_timestamp()
# MAGIC WHEN NOT MATCHED THEN INSERT (product_id, store_id, stock_date, quantity_on_hand, is_on_sale, loaded_timestamp)
# MAGIC     VALUES (source_stock.product_id, source_stock.store_id, source_stock.stock_date,
# MAGIC             source_stock.quantity_on_hand, source_stock.is_on_sale, current_timestamp());

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Quick view of what this run did: rows per date for the last 5 dates
# MAGIC SELECT stock_date, COUNT(*) AS rows_for_date
# MAGIC FROM fact_stock_daily
# MAGIC GROUP BY stock_date
# MAGIC ORDER BY stock_date DESC
# MAGIC LIMIT 5;