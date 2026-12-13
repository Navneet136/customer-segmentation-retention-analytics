-- ============================================================================
-- Analytical Data Model DDL: Customer Segmentation & Retention Analytics
-- ============================================================================
-- Database: customer_analytics
-- Schema:   analytics
-- Source:   analytics.stg_online_retail (defined in 01_create_staging_table.sql)
--
-- Purpose:
--   Creates the core star-schema analytical tables:
--     1. analytics.dim_customer
--     2. analytics.dim_product
--     3. analytics.fact_transaction_line
--
-- Design Notes:
--   - Safe to execute repeatedly via IF NOT EXISTS.
--   - Does not modify analytics.stg_online_retail or load any data.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS analytics;

-- ----------------------------------------------------------------------------
-- 1. Customer Dimension: analytics.dim_customer
-- ----------------------------------------------------------------------------
-- Grain:
--   One row per identifiable CustomerID (customer_id IS NOT NULL).
--
-- Key Design Decisions:
--   - Uses customer_id (BIGINT) directly as the natural primary key.
--   - Does NOT store a fixed country attribute on dim_customer, because a
--     customer's country can vary across transactions; country is stored at
--     the transaction-line level in fact_transaction_line.
--   - Unattributed transactions (missing CustomerID) are NOT given a dummy
--     customer row; instead, fact_transaction_line.customer_id is nullable.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_customer (
    customer_id        BIGINT PRIMARY KEY,
    first_invoice_date TIMESTAMP,
    last_invoice_date  TIMESTAMP
);

COMMENT ON TABLE analytics.dim_customer IS
    'Customer dimension at one row per identifiable CustomerID. Country is intentionally omitted here and tracked per transaction line.';

-- ----------------------------------------------------------------------------
-- 2. Product Dimension: analytics.dim_product
-- ----------------------------------------------------------------------------
-- Grain:
--   One row per distinct (stock_code, description) combination.
--
-- Key Design Decisions:
--   - In the UCI Online Retail dataset, a single StockCode can appear with
--     multiple descriptions (e.g., casing/wording changes or manual notes)
--     and some rows have NULL descriptions.
--   - A surrogate key (product_key) allows each distinct (stock_code,
--     description) pair—including NULL descriptions—to be represented without
--     overwriting history or discarding missing-description rows.
--   - A functional unique index using COALESCE ensures (stock_code, NULL)
--     maps to a single deterministic dimension row across all PostgreSQL
--     versions.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.dim_product (
    product_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stock_code  TEXT NOT NULL,
    description TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_product_stock_code_description
    ON analytics.dim_product (stock_code, description)
    NULLS NOT DISTINCT;

CREATE INDEX IF NOT EXISTS idx_dim_product_stock_code
    ON analytics.dim_product (stock_code);

COMMENT ON TABLE analytics.dim_product IS
    'Product dimension at one row per distinct (stock_code, description) pair, preserving multiple descriptions per StockCode and NULL descriptions.';

-- ----------------------------------------------------------------------------
-- 3. Fact Table: analytics.fact_transaction_line
-- ----------------------------------------------------------------------------
-- Grain:
--   One row per transaction line from analytics.stg_online_retail.
--
-- Key Design Decisions:
--   - Preserves all transaction-line records, including cancellations,
--     negative-quantity adjustments, zero-price rows, negative-price
--     adjustments, and rows with missing CustomerIDs.
--   - Uses a generated surrogate primary key (transaction_line_id) because
--     invoice_no + stock_code is not guaranteed unique per line.
--   - customer_id is nullable and references dim_customer(customer_id);
--     PostgreSQL allows NULL foreign keys, keeping unattributed rows intact.
--   - Retains all staging classification flags so downstream RFM, cohort, and
--     revenue queries can filter explicitly without data loss.
--   - Note: is_ordinary_purchase is a line-level eligibility flag; RFM
--     frequency must aggregate by distinct invoice_no.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS analytics.fact_transaction_line (
    transaction_line_id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_no                        TEXT NOT NULL,
    product_key                       BIGINT NOT NULL REFERENCES analytics.dim_product (product_key),
    customer_id                       BIGINT REFERENCES analytics.dim_customer (customer_id),
    invoice_date                      TIMESTAMP NOT NULL,
    quantity                          INTEGER NOT NULL,
    unit_price                        NUMERIC NOT NULL,
    line_amount                       NUMERIC NOT NULL,
    country                           TEXT,
    is_cancellation                   BOOLEAN NOT NULL,
    is_customer_identifiable          BOOLEAN NOT NULL,
    is_ordinary_purchase              BOOLEAN NOT NULL,
    is_unattributed_negative_quantity BOOLEAN NOT NULL,
    is_negative_price_adjustment      BOOLEAN NOT NULL,
    is_zero_price                     BOOLEAN NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_fact_transaction_line_customer_id
    ON analytics.fact_transaction_line (customer_id);

CREATE INDEX IF NOT EXISTS idx_fact_transaction_line_product_key
    ON analytics.fact_transaction_line (product_key);

CREATE INDEX IF NOT EXISTS idx_fact_transaction_line_invoice_no
    ON analytics.fact_transaction_line (invoice_no);

CREATE INDEX IF NOT EXISTS idx_fact_transaction_line_invoice_date
    ON analytics.fact_transaction_line (invoice_date);

COMMENT ON TABLE analytics.fact_transaction_line IS
    'Transaction-line fact table preserving all cleaned staging records, classification flags, and nullable customer references.';
