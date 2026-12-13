-- ============================================================================
-- Staging Table Definition: analytics.stg_online_retail
-- ============================================================================
-- Purpose:
--   Creates the `analytics` schema and the `analytics.stg_online_retail`
--   staging table to mirror the 15 columns of
--   `data/processed/online_retail_cleaned.csv` 1-to-1.
--
-- Design Notes:
--   - All columns remain nullable without restrictive CHECK or PRIMARY KEY
--     constraints so legitimate source records (including missing CustomerIDs,
--     missing descriptions, cancellations, zero-price rows, and negative
--     quantities/adjustments) load cleanly into staging.
--   - Safe to execute repeatedly via IF NOT EXISTS.
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS analytics;

CREATE TABLE IF NOT EXISTS analytics.stg_online_retail (
    invoice_no                        TEXT,
    stock_code                        TEXT,
    description                       TEXT,
    quantity                          INTEGER,
    invoice_date                      TIMESTAMP,
    unit_price                        NUMERIC,
    customer_id                       BIGINT,
    country                           TEXT,
    is_cancellation                   BOOLEAN,
    is_customer_identifiable          BOOLEAN,
    is_ordinary_purchase              BOOLEAN,
    is_unattributed_negative_quantity BOOLEAN,
    is_negative_price_adjustment      BOOLEAN,
    is_zero_price                     BOOLEAN,
    line_amount                       NUMERIC
);

COMMENT ON TABLE analytics.stg_online_retail IS
    'Staging table mirroring data/processed/online_retail_cleaned.csv without restrictive constraints.';
