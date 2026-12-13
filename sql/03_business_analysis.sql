-- ============================================================================
-- Business Analysis Queries: Customer Segmentation & Retention Analytics
-- ============================================================================
-- Database: PostgreSQL 18
-- Schema:   analytics
-- Tables:   analytics.dim_customer, analytics.dim_product,
--           analytics.fact_transaction_line
--
-- Notes:
--   - Ordinary purchase metrics filter on `is_ordinary_purchase = TRUE`,
--     which excludes cancellations, negative quantities, zero-price rows,
--     negative-price adjustments, and unattributed (NULL CustomerID) rows.
--   - Order frequency is always measured via `COUNT(DISTINCT invoice_no)`,
--     never by transaction-line row counts.
--   - Monetary totals are reported as gross ordinary purchase value
--     (SUM(line_amount)), not realized net revenue, because cancellations and
--     adjustments are analyzed separately.
-- ============================================================================


-- ============================================================================
-- Query 1: Monthly Sales and Purchase Value Trends
-- ============================================================================
-- Business Question:
--   How do distinct order volume, active identifiable customers, units sold,
--   and gross ordinary purchase value trend month over month?
-- ============================================================================
WITH monthly_ordinary_sales AS (
    SELECT
        DATE_TRUNC('month', invoice_date)::DATE AS sales_month,
        COUNT(DISTINCT invoice_no)              AS distinct_orders,
        COUNT(DISTINCT customer_id)             AS active_customers,
        COUNT(*)                                AS transaction_lines,
        SUM(quantity)                           AS total_units_sold,
        ROUND(SUM(line_amount), 2)              AS gross_purchase_value
    FROM analytics.fact_transaction_line
    WHERE is_ordinary_purchase = TRUE
    GROUP BY DATE_TRUNC('month', invoice_date)::DATE
)
SELECT
    sales_month,
    (sales_month = DATE '2011-12-01')        AS is_partial_month,
    distinct_orders,
    active_customers,
    transaction_lines,
    total_units_sold,
    gross_purchase_value,
    ROUND(
        gross_purchase_value - LAG(gross_purchase_value) OVER (ORDER BY sales_month),
        2
    ) AS mom_purchase_value_change,
    ROUND(
        100.0
        * (gross_purchase_value - LAG(gross_purchase_value) OVER (ORDER BY sales_month))
        / NULLIF(LAG(gross_purchase_value) OVER (ORDER BY sales_month), 0),
        2
    ) AS mom_purchase_value_growth_pct,
    ROUND(
        SUM(gross_purchase_value) OVER (ORDER BY sales_month),
        2
    ) AS cumulative_purchase_value
FROM monthly_ordinary_sales
ORDER BY sales_month;


-- ============================================================================
-- Query 2: Country-Wise Sales Performance
-- ============================================================================
-- Business Question:
--   Which countries contribute the most ordinary orders, identifiable
--   customers, and gross ordinary purchase value, and what is each country's
--   share of total purchase value?
-- ============================================================================
WITH country_metrics AS (
    SELECT
        COALESCE(country, 'Unknown')            AS country,
        COUNT(DISTINCT customer_id)             AS unique_customers,
        COUNT(DISTINCT invoice_no)              AS distinct_orders,
        SUM(quantity)                           AS total_units_sold,
        ROUND(SUM(line_amount), 2)              AS gross_purchase_value
    FROM analytics.fact_transaction_line
    WHERE is_ordinary_purchase = TRUE
    GROUP BY COALESCE(country, 'Unknown')
)
SELECT
    RANK() OVER (ORDER BY gross_purchase_value DESC) AS country_rank,
    country,
    unique_customers,
    distinct_orders,
    total_units_sold,
    gross_purchase_value,
    ROUND(
        gross_purchase_value / NULLIF(distinct_orders, 0),
        2
    ) AS avg_order_purchase_value,
    ROUND(
        100.0 * gross_purchase_value / NULLIF(SUM(gross_purchase_value) OVER (), 0),
        2
    ) AS pct_of_total_purchase_value
FROM country_metrics
ORDER BY gross_purchase_value DESC;


-- ============================================================================
-- Query 3: Top 10 Customers by Purchase Value
-- ============================================================================
-- Business Question:
--   Who are the top 10 identifiable customers by gross ordinary purchase
--   value, and how frequently do they place distinct orders?
-- ============================================================================
WITH customer_purchase_summary AS (
    SELECT
        c.customer_id,
        c.first_invoice_date,
        c.last_invoice_date,
        COUNT(DISTINCT f.invoice_no)            AS distinct_orders,
        COUNT(*)                                AS transaction_lines,
        SUM(f.quantity)                         AS total_units_purchased,
        ROUND(SUM(f.line_amount), 2)            AS total_purchase_value
    FROM analytics.fact_transaction_line AS f
    INNER JOIN analytics.dim_customer AS c
        ON f.customer_id = c.customer_id
    WHERE f.is_ordinary_purchase = TRUE
    GROUP BY
        c.customer_id,
        c.first_invoice_date,
        c.last_invoice_date
)
SELECT
    RANK() OVER (ORDER BY total_purchase_value DESC) AS customer_rank,
    customer_id,
    first_invoice_date,
    last_invoice_date,
    distinct_orders,
    transaction_lines,
    total_units_purchased,
    total_purchase_value,
    ROUND(
        total_purchase_value / NULLIF(distinct_orders, 0),
        2
    ) AS avg_order_purchase_value
FROM customer_purchase_summary
ORDER BY total_purchase_value DESC
LIMIT 10;


-- ============================================================================
-- Query 4: Customer One-Time vs Repeat Purchase Behaviour
-- ============================================================================
-- Business Question:
--   What proportion of identifiable ordinary-purchase customers buy only once
--   versus repeatedly (2+ distinct invoices), and how much purchase value does
--   each group generate?
-- ============================================================================
WITH customer_order_counts AS (
    SELECT
        customer_id,
        COUNT(DISTINCT invoice_no) AS distinct_orders,
        SUM(line_amount)           AS customer_purchase_value
    FROM analytics.fact_transaction_line
    WHERE is_ordinary_purchase = TRUE
      AND customer_id IS NOT NULL
    GROUP BY customer_id
),
customer_behaviour_groups AS (
    SELECT
        CASE
            WHEN distinct_orders = 1 THEN 'One-Time Buyer'
            ELSE 'Repeat Buyer (2+ Orders)'
        END AS buyer_segment,
        distinct_orders,
        customer_purchase_value
    FROM customer_order_counts
)
SELECT
    buyer_segment,
    COUNT(*)                                    AS customer_count,
    ROUND(
        100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0),
        2
    ) AS pct_of_customers,
    SUM(distinct_orders)                        AS total_distinct_orders,
    ROUND(AVG(distinct_orders), 2)              AS avg_orders_per_customer,
    ROUND(SUM(customer_purchase_value), 2)      AS total_purchase_value,
    ROUND(
        100.0 * SUM(customer_purchase_value)
        / NULLIF(SUM(SUM(customer_purchase_value)) OVER (), 0),
        2
    ) AS pct_of_purchase_value,
    ROUND(AVG(customer_purchase_value), 2)      AS avg_customer_purchase_value
FROM customer_behaviour_groups
GROUP BY buyer_segment
ORDER BY customer_count DESC;


-- ============================================================================
-- Query 5: Top 15 Products by Purchase Value
-- ============================================================================
-- Business Question:
--   Which 15 product stock codes generate the highest gross ordinary purchase
--   value, and how many distinct orders and description variants do they have?
-- Note:
--   Filtering on is_ordinary_purchase = TRUE includes eligible non-merchandise
--   records (such as postage, fees, or manual charges) alongside merchandise.
-- ============================================================================
WITH product_sales AS (
    SELECT
        p.stock_code,
        MAX(p.description)                      AS representative_description,
        COUNT(DISTINCT p.description)           AS description_variants,
        COUNT(DISTINCT f.invoice_no)            AS distinct_orders,
        SUM(f.quantity)                         AS total_units_sold,
        ROUND(SUM(f.line_amount), 2)            AS total_purchase_value
    FROM analytics.fact_transaction_line AS f
    INNER JOIN analytics.dim_product AS p
        ON f.product_key = p.product_key
    WHERE f.is_ordinary_purchase = TRUE
    GROUP BY p.stock_code
)
SELECT
    RANK() OVER (ORDER BY total_purchase_value DESC) AS product_rank,
    stock_code,
    representative_description,
    description_variants,
    distinct_orders,
    total_units_sold,
    total_purchase_value,
    ROUND(
        100.0 * total_purchase_value / NULLIF(SUM(total_purchase_value) OVER (), 0),
        2
    ) AS pct_of_total_purchase_value
FROM product_sales
ORDER BY total_purchase_value DESC
LIMIT 15;


-- ============================================================================
-- Query 6: Cancellation and Adjustment Analysis (Separate from Ordinary Sales)
-- ============================================================================
-- Business Question:
--   What is the volume and line-amount impact of cancellations, unattributed
--   negative quantities, negative-price adjustments, zero-price rows, and
--   other non-ordinary records (including rows with NULL CustomerIDs)?
-- ============================================================================
WITH non_ordinary_classified AS (
    SELECT
        CASE
            WHEN is_cancellation THEN 'Cancellation (Invoice starts with C)'
            WHEN is_negative_price_adjustment THEN 'Negative Price Adjustment'
            WHEN is_unattributed_negative_quantity THEN 'Unattributed Negative Quantity'
            WHEN is_zero_price THEN 'Zero Price Record'
            WHEN NOT is_customer_identifiable THEN 'Unattributed Positive-Price Record (NULL CustomerID)'
            ELSE 'Other Non-Ordinary Record'
        END AS record_category,
        invoice_no,
        customer_id,
        quantity,
        line_amount
    FROM analytics.fact_transaction_line
    WHERE is_ordinary_purchase = FALSE
)
SELECT
    record_category,
    COUNT(*)                                        AS transaction_lines,
    COUNT(DISTINCT invoice_no)                      AS distinct_invoices,
    COUNT(DISTINCT customer_id)                     AS identifiable_customers,
    COUNT(*) FILTER (WHERE customer_id IS NULL)     AS null_customer_lines,
    SUM(quantity)                                   AS total_quantity,
    ROUND(SUM(line_amount), 2)                      AS total_line_amount,
    ROUND(
        100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0),
        2
    ) AS pct_of_non_ordinary_lines
FROM non_ordinary_classified
GROUP BY record_category
ORDER BY transaction_lines DESC;
