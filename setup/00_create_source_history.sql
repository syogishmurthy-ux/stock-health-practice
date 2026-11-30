-- =====================================================================
-- Practice project: Store Stock Health
-- File   : setup/00_create_source_history.sql
-- Purpose: Create the "source system" with 2 years of daily history
--          (1 Dec 2024 to 29 Nov 2026) plus three empty environments.
-- Run    : ONCE, in the Databricks SQL editor of your PERSONAL workspace.
-- =====================================================================

-- Step 1: one schema acts as the source system, three act as environments
CREATE SCHEMA IF NOT EXISTS workspace.practice_source;
CREATE SCHEMA IF NOT EXISTS workspace.practice_dev;
CREATE SCHEMA IF NOT EXISTS workspace.practice_sit;
CREATE SCHEMA IF NOT EXISTS workspace.practice_prod;

-- Step 2: stores
CREATE OR REPLACE TABLE workspace.practice_source.stores AS
SELECT * FROM VALUES
    ('S01', 'Bengaluru MG Road', 'South'),
    ('S02', 'Mumbai Bandra',     'West'),
    ('S03', 'Delhi Saket',       'North')
AS store_list(store_id, store_name, region);

-- Step 3: product master history - the source re-sends products on every change
--         (like PIM). Traps on purpose: an exact duplicate row, a blank brand,
--         a NULL brand, leading zeros in product_number.
CREATE OR REPLACE TABLE workspace.practice_source.product_loads AS
SELECT
    product_number,
    product_name,
    brand,
    category,
    CAST(load_timestamp AS TIMESTAMP) AS load_timestamp
FROM VALUES
    ('000101', 'Cotton Crew T-Shirt',      'Autograph', 'Menswear',   '2024-12-01 05:00:00'),
    ('000102', 'Lemon Drizzle Cake',       '   ',       'Food',       '2024-12-01 05:00:00'),
    ('000103', 'Straight Leg Jeans',       'Indigo',    'Womenswear', '2024-12-01 05:00:00'),
    ('000104', 'Wool Jumper',              'Autograph', 'Menswear',   '2024-12-01 05:00:00'),
    ('000105', 'Sea Salt Crisps',          NULL,        'Food',       '2024-12-01 05:00:00'),
    ('000101', 'Cotton Crew Neck T-Shirt', 'Autograph', 'Menswear',   '2025-06-15 05:00:00'),
    ('000103', 'Straight Leg Jeans',       'Indigo',    'Womenswear', '2025-09-01 05:00:00'),
    ('000103', 'Straight Leg Jeans',       'Indigo',    'Womenswear', '2025-09-01 05:00:00'),
    ('000104', 'Wool Jumper',              'Autograph', 'Knitwear',   '2026-10-20 05:00:00')
AS product_list(product_number, product_name, brand, category, load_timestamp);

-- Step 4: daily stock per SKU (size) per store for 2 years.
--         markdown_flag is TEXT 'Y' / 'N' (January and July are sale months).
CREATE OR REPLACE TABLE workspace.practice_source.sku_stock AS
WITH sku_store_list AS (
    SELECT * FROM VALUES
        ('101-S',  '000101', 'S01'), ('101-M',  '000101', 'S01'),
        ('101-S',  '000101', 'S02'), ('101-M',  '000101', 'S02'),
        ('102-1',  '000102', 'S01'), ('102-1',  '000102', 'S03'),
        ('103-30', '000103', 'S02'), ('103-32', '000103', 'S02'),
        ('104-M',  '000104', 'S01'), ('104-L',  '000104', 'S03'),
        ('105-1',  '000105', 'S03')
    AS sku_store(sku_id, product_number, store_id)
),
history_dates AS (
    SELECT explode(sequence(DATE'2024-12-01', DATE'2026-11-29', INTERVAL 1 DAY)) AS stock_date
)
SELECT
    sku_store_list.sku_id,
    sku_store_list.product_number,
    sku_store_list.store_id,
    history_dates.stock_date,
    CAST(abs(hash(sku_store_list.sku_id, sku_store_list.store_id, history_dates.stock_date)) % 40 AS INT) AS quantity_on_hand,
    CASE WHEN month(history_dates.stock_date) IN (1, 7) THEN 'Y' ELSE 'N' END AS markdown_flag,
    CAST(history_dates.stock_date AS TIMESTAMP) + INTERVAL 5 HOURS AS load_timestamp
FROM sku_store_list
CROSS JOIN history_dates;

-- Step 5: check - expect stores 3, product_loads 9, sku_stock 8019 (11 SKU-store pairs x 729 days)
SELECT 'stores' AS table_name, COUNT(*) AS row_count FROM workspace.practice_source.stores
UNION ALL SELECT 'product_loads', COUNT(*) FROM workspace.practice_source.product_loads
UNION ALL SELECT 'sku_stock',     COUNT(*) FROM workspace.practice_source.sku_stock;
