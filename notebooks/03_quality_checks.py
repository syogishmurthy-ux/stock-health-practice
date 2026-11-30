# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 03 - Quality checks (the job FAILS if any check fails)
# MAGIC Runs after the loads and before the final table, so bad data never reaches users.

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

# Each check returns ONE number. 0 means the check passed.
quality_checks = {
    "dim_product has one row per product": """
        WITH rows_per_product AS (
            SELECT product_id, COUNT(*) AS row_count
            FROM dim_product
            GROUP BY product_id
        )
        SELECT COUNT(*) FROM rows_per_product WHERE row_count > 1
    """,
    "fact_stock_daily has one row per product, store and day": """
        WITH rows_per_key AS (
            SELECT product_id, store_id, stock_date, COUNT(*) AS row_count
            FROM fact_stock_daily
            GROUP BY product_id, store_id, stock_date
        )
        SELECT COUNT(*) FROM rows_per_key WHERE row_count > 1
    """,
    "no NULL keys in fact_stock_daily": """
        SELECT COUNT(*) FROM fact_stock_daily
        WHERE product_id IS NULL OR store_id IS NULL OR stock_date IS NULL
    """,
    "every fact product exists in dim_product": """
        WITH fact_products AS (SELECT DISTINCT product_id FROM fact_stock_daily)
        SELECT COUNT(*)
        FROM fact_products
        LEFT JOIN dim_product ON fact_products.product_id = dim_product.product_id
        WHERE dim_product.product_id IS NULL
    """,
    "fact is up to date with the source (days behind)": """
        WITH source_latest AS (SELECT MAX(stock_date) AS latest_date FROM workspace.practice_source.sku_stock),
             target_latest AS (SELECT MAX(stock_date) AS latest_date FROM fact_stock_daily)
        SELECT datediff(source_latest.latest_date, target_latest.latest_date)
        FROM source_latest CROSS JOIN target_latest
    """,
}

# Run every check, print the result, collect failures
failed_checks = []
for check_name, check_sql in quality_checks.items():
    check_result = spark.sql(check_sql).first()[0]
    status = "PASS" if check_result == 0 else "FAIL"
    print(f"{status}  {check_name}  (result = {check_result})")
    if check_result != 0:
        failed_checks.append(check_name)

# Fail the job so the alert fires and the next task does not run
if failed_checks:
    raise Exception(f"{len(failed_checks)} quality check(s) failed: {failed_checks}")