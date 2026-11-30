-- =====================================================================
-- File   : setup/01_add_new_day_incremental.sql
-- Purpose: Simulate the source system sending ONE new day (30 Nov 2026),
--          a brand-new product (000106) and a corrected brand for 000102.
-- Run    : AFTER the first full run of the job in an environment.
--          Then run the job again and watch only the new day get loaded.
-- =====================================================================

-- Step 1: new and changed products arrive as new load rows
INSERT INTO workspace.practice_source.product_loads
SELECT
    product_number,
    product_name,
    brand,
    category,
    CAST(load_timestamp AS TIMESTAMP) AS load_timestamp
FROM VALUES
    ('000102', 'Lemon Drizzle Cake', 'Bakery Co', 'Food',     '2026-11-30 05:00:00'),
    ('000106', 'Linen Shirt',        'Autograph', 'Menswear', '2026-11-30 05:00:00')
AS new_product_list(product_number, product_name, brand, category, load_timestamp);

-- Step 2: stock for the new day, including the new product's SKU
INSERT INTO workspace.practice_source.sku_stock
SELECT
    sku_id,
    product_number,
    store_id,
    DATE'2026-11-30'                     AS stock_date,
    quantity_on_hand,
    markdown_flag,
    TIMESTAMP'2026-11-30 05:00:00'       AS load_timestamp
FROM VALUES
    ('101-S',  '000101', 'S01', 11, 'N'), ('101-M',  '000101', 'S01',  6, 'N'),
    ('101-S',  '000101', 'S02',  0, 'N'), ('101-M',  '000101', 'S02',  2, 'N'),
    ('102-1',  '000102', 'S01', 25, 'N'), ('102-1',  '000102', 'S03',  0, 'N'),
    ('103-30', '000103', 'S02',  4, 'N'), ('103-32', '000103', 'S02',  9, 'N'),
    ('104-M',  '000104', 'S01',  1, 'Y'), ('104-L',  '000104', 'S03',  0, 'Y'),
    ('105-1',  '000105', 'S03', 38, 'N'), ('106-1',  '000106', 'S01', 20, 'N')
AS new_day_stock(sku_id, product_number, store_id, quantity_on_hand, markdown_flag);

-- Step 3: check - expect product_loads 11, sku_stock 8031
SELECT 'product_loads' AS table_name, COUNT(*) AS row_count FROM workspace.practice_source.product_loads
UNION ALL SELECT 'sku_stock', COUNT(*) FROM workspace.practice_source.sku_stock;
