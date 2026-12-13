-- ============================================================================
-- RFM Customer Segmentation View: analytics.vw_customer_rfm
-- ============================================================================
-- Database: PostgreSQL 18
-- Schema:   analytics
-- View:     analytics.vw_customer_rfm
-- Tables:   analytics.fact_transaction_line, analytics.dim_product
--
-- Purpose:
--   Computes customer-level Recency, Frequency, and Monetary (RFM) metrics
--   and quintile-based R, F, M, and composite RFM scores using only
--   identifiable customers and qualifying merchandise purchases.
--
-- Scope & Exclusions (matching EDA merchandise classification):
--   1. Qualifying ordinary purchases: f.is_ordinary_purchase = TRUE
--      (Quantity > 0, UnitPrice > 0, non-cancellation InvoiceNo, non-NULL
--      CustomerID).
--   2. Merchandise-only filter: Excludes non-merchandise, service, fee,
--      adjustment, and special-pricing StockCodes identified in EDA:
--        - Services / Fees / Adjustments: POST, DOT, C2, M, D, S,
--          BANK CHARGES, AMAZONFEE, CRUK, B
--        - Special pricing merchandise (kept separate in EDA): PADS
--        - Unknown / Unsaleable codes: DCGS0055, DCGS0057, DCGS0072,
--          79323GR, 79323LP
--      Comparison uses UPPER(TRIM(p.stock_code)) for case consistency.
--   3. Sensitivity adjustment: Excludes confirmed bulk-transaction invoices
--      ('581483', '541431') that had matching full-reversal cancellations.
--
-- Metric Definitions:
--   - Reference Date: MAX(invoice_date) across qualifying lines + 1 day
--     (reproducible; never uses CURRENT_DATE).
--   - Recency:   Calendar days between analysis_ref_date and the customer's
--                last qualifying merchandise purchase date.
--   - Frequency: Distinct qualifying merchandise invoices
--                (COUNT(DISTINCT invoice_no)).
--   - Monetary:  Sum of qualifying merchandise line amounts
--                (ROUND(SUM(line_amount), 2)).
--
-- Quintile Scoring & Tie Handling:
--   - Uses PERCENT_RANK() instead of NTILE(5) so tied metric values always
--     receive the exact same score and duplicate percentile boundaries are
--     never arbitrarily split across adjacent quintiles.
--   - Recency is ordered DESC (fewer days since last purchase = higher score).
--   - Frequency and Monetary are ordered ASC (higher values = higher score).
--   - Note: Because many customers have Frequency = 1, those tied rows
--     share PERCENT_RANK() = 0.0 and all receive F_Score = 1.
-- ============================================================================

CREATE OR REPLACE VIEW analytics.vw_customer_rfm AS
WITH qualifying_merchandise_lines AS (
    SELECT
        f.customer_id,
        f.invoice_no,
        f.invoice_date,
        f.line_amount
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
reference_date AS (
    SELECT
        (MAX(invoice_date) + INTERVAL '1 day')::DATE AS analysis_ref_date
    FROM qualifying_merchandise_lines
),
customer_rfm_metrics AS (
    SELECT
        q.customer_id,
        (r.analysis_ref_date - MAX(q.invoice_date)::DATE)::INTEGER AS recency,
        COUNT(DISTINCT q.invoice_no)::INTEGER                      AS frequency,
        ROUND(SUM(q.line_amount), 2)                               AS monetary
    FROM qualifying_merchandise_lines AS q
    CROSS JOIN reference_date AS r
    GROUP BY
        q.customer_id,
        r.analysis_ref_date
),
customer_percent_ranks AS (
    SELECT
        customer_id,
        recency,
        frequency,
        monetary,
        PERCENT_RANK() OVER (ORDER BY recency DESC)  AS recency_pr,
        PERCENT_RANK() OVER (ORDER BY frequency ASC) AS frequency_pr,
        PERCENT_RANK() OVER (ORDER BY monetary ASC)  AS monetary_pr
    FROM customer_rfm_metrics
),
customer_rfm_scores AS (
    SELECT
        customer_id,
        recency,
        frequency,
        monetary,
        CASE
            WHEN recency_pr >= 0.8 THEN 5
            WHEN recency_pr >= 0.6 THEN 4
            WHEN recency_pr >= 0.4 THEN 3
            WHEN recency_pr >= 0.2 THEN 2
            ELSE 1
        END AS r_score,
        CASE
            WHEN frequency_pr >= 0.8 THEN 5
            WHEN frequency_pr >= 0.6 THEN 4
            WHEN frequency_pr >= 0.4 THEN 3
            WHEN frequency_pr >= 0.2 THEN 2
            ELSE 1
        END AS f_score,
        CASE
            WHEN monetary_pr >= 0.8 THEN 5
            WHEN monetary_pr >= 0.6 THEN 4
            WHEN monetary_pr >= 0.4 THEN 3
            WHEN monetary_pr >= 0.2 THEN 2
            ELSE 1
        END AS m_score
    FROM customer_percent_ranks
)
SELECT
    customer_id,
    recency,
    frequency,
    monetary,
    r_score,
    f_score,
    m_score,
    (r_score::TEXT || f_score::TEXT || m_score::TEXT) AS rfm_score,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
        WHEN r_score >= 3 AND f_score >= 4 THEN 'Loyal Customers'
        WHEN r_score >= 4 AND f_score BETWEEN 2 AND 3 THEN 'Potential Loyalists'
        WHEN r_score = 5 AND f_score = 1 THEN 'New Customers'
        WHEN r_score <= 2 AND f_score >= 3 THEN 'At Risk'
        WHEN r_score <= 2 AND f_score <= 2 THEN 'Hibernating'
        ELSE 'Needs Attention'
    END AS segment
FROM customer_rfm_scores
ORDER BY
    rfm_score DESC,
    monetary DESC,
    customer_id ASC;
