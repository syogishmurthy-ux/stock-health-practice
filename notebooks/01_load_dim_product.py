# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 01 - Load dim_product
# MAGIC **Grain:** one row per product_id (latest version of each product).
# MAGIC **Load type:** MERGE (safe to re-run). Small table, so we re-check all products every run.

# COMMAND ----------

# Read which environment to run in. The JOB passes this; the default is for manual runs.
dbutils.widgets.text("target_schema", "practice_dev")
target_schema = dbutils.widgets.get("target_schema")

# Stop early if someone passes a wrong value
allowed_schemas = ["practice_dev", "practice_sit", "practice_prod"]
if target_schema not in allowed_schemas:
    raise ValueError(f"target_schema must be one of {allowed_schemas}, got '{target_schema}'")

# Set catalog and schema separately (serverless rejects the two-part USE SCHEMA)
spark.sql("USE CATALOG workspace")
spark.sql(f"USE SCHEMA {target_schema}")
print(f"Running in workspace.{target_schema}")

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Create the table the first time only (DDL lives in code, not done by hand)
# MAGIC CREATE TABLE IF NOT EXISTS dim_product (
# MAGIC     product_id              STRING,
# MAGIC     product_name            STRING,
# MAGIC     brand                   STRING,
# MAGIC     category                STRING,
# MAGIC     source_load_timestamp   TIMESTAMP
# MAGIC );

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Build the latest clean version of every product
# MAGIC CREATE OR REPLACE TEMP VIEW latest_products AS
# MAGIC
# MAGIC -- Step 1: newest load time for each product
# MAGIC WITH latest_load_per_product AS (
# MAGIC     SELECT product_number, MAX(load_timestamp) AS latest_load_timestamp
# MAGIC     FROM workspace.practice_source.product_loads
# MAGIC     GROUP BY product_number
# MAGIC ),
# MAGIC
# MAGIC -- Step 2: keep only the newest row; clean id, blanks and spaces
# MAGIC latest_product_rows AS (
# MAGIC     SELECT DISTINCT
# MAGIC         CAST(CAST(product_loads.product_number AS BIGINT) AS STRING) AS product_id,
# MAGIC         TRIM(product_loads.product_name)                             AS product_name,
# MAGIC         NULLIF(TRIM(product_loads.brand), '')                        AS brand,
# MAGIC         TRIM(product_loads.category)                                 AS category,
# MAGIC         product_loads.load_timestamp                                 AS source_load_timestamp
# MAGIC     FROM workspace.practice_source.product_loads AS product_loads
# MAGIC     INNER JOIN latest_load_per_product
# MAGIC         ON  product_loads.product_number = latest_load_per_product.product_number
# MAGIC         AND product_loads.load_timestamp = latest_load_per_product.latest_load_timestamp
# MAGIC )
# MAGIC
# MAGIC SELECT * FROM latest_product_rows;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Step 3: update changed products, insert new ones
# MAGIC MERGE INTO dim_product AS target_product
# MAGIC USING latest_products AS source_product
# MAGIC     ON target_product.product_id = source_product.product_id
# MAGIC WHEN MATCHED THEN UPDATE SET
# MAGIC     target_product.product_name          = source_product.product_name,
# MAGIC     target_product.brand                 = source_product.brand,
# MAGIC     target_product.category              = source_product.category,
# MAGIC     target_product.source_load_timestamp = source_product.source_load_timestamp
# MAGIC WHEN NOT MATCHED THEN INSERT (product_id, product_name, brand, category, source_load_timestamp)
# MAGIC     VALUES (source_product.product_id, source_product.product_name, source_product.brand,
# MAGIC             source_product.category, source_product.source_load_timestamp);