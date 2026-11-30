# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 04 - Build product_stock_health (what the business reads)
# MAGIC **Grain:** one row per product_id, for the latest stock date.
# MAGIC Saved as a TABLE (not a view) so readers do not re-run the logic on 2 years of data every time.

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

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE product_stock_health AS
# MAGIC
# MAGIC -- Step 1: the latest day we have stock for
# MAGIC WITH latest_stock_date AS (
# MAGIC     SELECT MAX(stock_date) AS latest_date FROM fact_stock_daily
# MAGIC ),
# MAGIC
# MAGIC -- Step 2: stock position per product on that day, across all stores
# MAGIC latest_stock_per_product AS (
# MAGIC     SELECT
# MAGIC         fact_stock_daily.product_id,
# MAGIC         fact_stock_daily.stock_date,
# MAGIC         SUM(fact_stock_daily.quantity_on_hand)                               AS total_quantity_on_hand,
# MAGIC         SUM(CASE WHEN fact_stock_daily.quantity_on_hand = 0 THEN 1 ELSE 0 END) AS stores_out_of_stock,
# MAGIC         COUNT(*)                                                              AS stores_stocking,
# MAGIC         MIN(CASE WHEN fact_stock_daily.is_on_sale THEN 1 ELSE 0 END) = 1     AS is_on_sale_in_all_stores
# MAGIC     FROM fact_stock_daily
# MAGIC     INNER JOIN latest_stock_date
# MAGIC         ON fact_stock_daily.stock_date = latest_stock_date.latest_date
# MAGIC     GROUP BY fact_stock_daily.product_id, fact_stock_daily.stock_date
# MAGIC )
# MAGIC
# MAGIC -- Step 3: add product details from the dimension
# MAGIC SELECT
# MAGIC     dim_product.product_id,
# MAGIC     dim_product.product_name,
# MAGIC     dim_product.brand,
# MAGIC     dim_product.category,
# MAGIC     latest_stock_per_product.stock_date,
# MAGIC     latest_stock_per_product.total_quantity_on_hand,
# MAGIC     latest_stock_per_product.stores_stocking,
# MAGIC     latest_stock_per_product.stores_out_of_stock,
# MAGIC     latest_stock_per_product.is_on_sale_in_all_stores
# MAGIC FROM dim_product
# MAGIC LEFT JOIN latest_stock_per_product
# MAGIC     ON dim_product.product_id = latest_stock_per_product.product_id;

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT * FROM product_stock_health ORDER BY product_id;