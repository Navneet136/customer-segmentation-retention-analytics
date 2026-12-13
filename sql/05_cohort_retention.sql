-- ============================================================================
-- Cohort Retention Analysis View: analytics.vw_cohort_retention
-- ============================================================================
-- Database: PostgreSQL 18
-- Schema:   analytics
-- View:     analytics.vw_cohort_retention
-- Tables:   analytics.fact_transaction_line, analytics.dim_product
--
-- Purpose:
--   Computes monthly customer retention by acquisition cohort using only
--   identifiable customers and qualifying merchandise purchases.
--
-- Scope & Exclusions (consistent with sql/04_rfm_segmentation.sql):
--   1. Ordinary purchase eligibility: f.is_ordinary_purchase = TRUE and
--      f.customer_id IS NOT NULL.
--   2. Merchandise-only filter: Excludes the 16 non-merchandise, service, fee,
--      adjustment, special-pricing (PADS), and unknown/unsaleable StockCodes.
--   3. Sensitivity adjustment: Excludes confirmed bulk-reversal invoices
--      ('581483', '541431').
--
-- Important Data Caveat (Partial Final Month):
--   The dataset ends on 2011-12-09, so December 2011 is a partial month.
--   Retention rates for the 2011-12-01 cohort and for the final observed
--   month_number of earlier cohorts (corresponding to December 2011) reflect
--   only 9 days of activity rather than a full calendar month.
--
-- Design Notes:
--   - Only observed (cohort_month, activity_month) pairs are generated;
--     future, unobserved months are never padded with zero retention.
--   - Retention percentage uses Month 0 cohort_size as the fixed denominator.
-- ============================================================================

CREATE OR REPLACE VIEW analytics.vw_cohort_retention AS
WITH qualifying_merchandise_lines AS (
    SELECT
        f.customer_id,
        DATE_TRUNC('month', f.invoice_date)::DATE AS activity_month
    FROM analytics.fact_transaction_line AS f
    INNER JOIN analytics.dim_product AS p
        ON f.product_key = p.product_key
    WHERE f.is_ordinary_purchase = TRUE
      AND f.customer_id IS NOT NULL
      AND UPPER(TRIM(p.stock_code)) NOT IN (
          'POST',
          'DOT',
          'C2',
          'M',
          'D',
          'S',
          'BANK CHARGES',
          'AMAZONFEE',
          'CRUK',
          'B',
          'PADS',
          'DCGS0055',
          'DCGS0057',
          'DCGS0072',
          '79323GR',
          '79323LP'
      )
      AND f.invoice_no NOT IN ('581483', '541431')
),
customer_activity_months AS (
    SELECT DISTINCT
        customer_id,
        activity_month
    FROM qualifying_merchandise_lines
),
customer_cohorts AS (
    SELECT
        customer_id,
        MIN(activity_month) AS cohort_month
    FROM customer_activity_months
    GROUP BY customer_id
),
cohort_sizes AS (
    SELECT
        cohort_month,
        COUNT(*)::INTEGER AS cohort_size
    FROM customer_cohorts
    GROUP BY cohort_month
),
cohort_monthly_activity AS (
    SELECT
        c.cohort_month,
        (
            (EXTRACT(YEAR FROM a.activity_month)::INTEGER - EXTRACT(YEAR FROM c.cohort_month)::INTEGER) * 12
            + (EXTRACT(MONTH FROM a.activity_month)::INTEGER - EXTRACT(MONTH FROM c.cohort_month)::INTEGER)
        ) AS month_number,
        COUNT(DISTINCT a.customer_id)::INTEGER AS active_customers
    FROM customer_activity_months AS a
    INNER JOIN customer_cohorts AS c
        ON a.customer_id = c.customer_id
    GROUP BY
        c.cohort_month,
        month_number
)
SELECT
    m.cohort_month,
    m.month_number,
    s.cohort_size,
    m.active_customers,
    ROUND(100.0 * m.active_customers / NULLIF(s.cohort_size, 0), 2) AS retention_percentage
FROM cohort_monthly_activity AS m
INNER JOIN cohort_sizes AS s
    ON m.cohort_month = s.cohort_month
ORDER BY
    m.cohort_month ASC,
    m.month_number ASC;
