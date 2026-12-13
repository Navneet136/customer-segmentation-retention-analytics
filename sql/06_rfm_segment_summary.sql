-- ============================================================================
-- RFM Segment Summary View: analytics.vw_rfm_segment_summary
-- ============================================================================
-- Database: PostgreSQL 18
-- Schema:   analytics
-- View:     analytics.vw_rfm_segment_summary
-- Source:   analytics.vw_customer_rfm
--
-- Purpose:
--   Provides a pre-aggregated, one-row-per-segment summary of customer count,
--   total monetary value, and average RFM metrics for reporting and Power BI.
-- ============================================================================

CREATE OR REPLACE VIEW analytics.vw_rfm_segment_summary AS
SELECT
    segment,
    COUNT(*)::INTEGER          AS customer_count,
    ROUND(SUM(monetary), 2)    AS total_monetary,
    ROUND(AVG(monetary), 2)    AS average_monetary,
    ROUND(AVG(frequency), 2)   AS average_frequency,
    ROUND(AVG(recency), 2)     AS average_recency
FROM analytics.vw_customer_rfm
GROUP BY segment
ORDER BY
    total_monetary DESC,
    segment ASC;

-- ============================================================================
-- Validation Query
-- ============================================================================
-- Expected results:
--   - total_customers = 4333
--   - segment_count   = 7
--   - null_segments   = 0
--   - all_checks_pass = TRUE
-- ============================================================================
SELECT
    SUM(customer_count)::INTEGER                   AS total_customers,
    COUNT(*)::INTEGER                              AS segment_count,
    COUNT(*) FILTER (WHERE segment IS NULL)::INTEGER AS null_segments,
    (
        SUM(customer_count) = 4333
        AND COUNT(*) = 7
        AND COUNT(*) FILTER (WHERE segment IS NULL) = 0
    ) AS all_checks_pass
FROM analytics.vw_rfm_segment_summary;
