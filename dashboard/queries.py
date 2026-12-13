"""Parameterized, read-only SQL queries and cached data loaders for the dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from db import run_read_only_query


COUNTRY_LIST_QUERY = """
SELECT DISTINCT COALESCE(country, 'Unknown') AS country
FROM analytics.fact_transaction_line
WHERE is_ordinary_purchase = TRUE
ORDER BY country ASC;
"""

EXECUTIVE_KPI_QUERY = """
SELECT
    ROUND(COALESCE(SUM(line_amount), 0), 2) AS gross_ordinary_purchase_value,
    COUNT(DISTINCT customer_id) FILTER (WHERE customer_id IS NOT NULL)::INTEGER AS total_customers,
    COUNT(DISTINCT invoice_no)::INTEGER AS total_orders,
    ROUND(
        COALESCE(SUM(line_amount), 0) / NULLIF(COUNT(DISTINCT invoice_no), 0),
        2
    ) AS average_order_value
FROM analytics.fact_transaction_line
WHERE is_ordinary_purchase = TRUE
  AND (:country = 'All' OR COALESCE(country, 'Unknown') = :country);
"""

MONTHLY_SALES_QUERY = """
SELECT
    DATE_TRUNC('month', invoice_date)::DATE AS sales_month,
    (DATE_TRUNC('month', invoice_date)::DATE = DATE '2011-12-01') AS is_partial_month,
    COUNT(DISTINCT invoice_no)::INTEGER AS distinct_orders,
    COUNT(DISTINCT customer_id) FILTER (WHERE customer_id IS NOT NULL)::INTEGER AS active_customers,
    ROUND(SUM(line_amount), 2) AS gross_ordinary_purchase_value
FROM analytics.fact_transaction_line
WHERE is_ordinary_purchase = TRUE
  AND (:country = 'All' OR COALESCE(country, 'Unknown') = :country)
GROUP BY DATE_TRUNC('month', invoice_date)::DATE
ORDER BY sales_month ASC;
"""

COUNTRY_PERFORMANCE_QUERY = """
SELECT
    COALESCE(country, 'Unknown') AS country,
    COUNT(DISTINCT customer_id) FILTER (WHERE customer_id IS NOT NULL)::INTEGER AS unique_customers,
    COUNT(DISTINCT invoice_no)::INTEGER AS distinct_orders,
    ROUND(SUM(line_amount), 2) AS gross_ordinary_purchase_value
FROM analytics.fact_transaction_line
WHERE is_ordinary_purchase = TRUE
GROUP BY COALESCE(country, 'Unknown')
ORDER BY gross_ordinary_purchase_value DESC
LIMIT :top_n;
"""

RFM_SEGMENT_SUMMARY_QUERY = """
SELECT
    segment,
    customer_count,
    total_monetary,
    average_monetary,
    average_frequency,
    average_recency
FROM analytics.vw_rfm_segment_summary
ORDER BY total_monetary DESC, segment ASC;
"""

COHORT_RETENTION_QUERY = """
SELECT
    cohort_month,
    month_number,
    cohort_size,
    active_customers,
    retention_percentage
FROM analytics.vw_cohort_retention
ORDER BY cohort_month ASC, month_number ASC;
"""


def _coerce_numeric(df: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    """Convert PostgreSQL NUMERIC/Decimal columns to float for Plotly compatibility."""
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce").astype(float)
    return out


@st.cache_data(ttl=600, show_spinner=False)
def load_country_list() -> list[str]:
    """Return sorted list of countries with ordinary purchases."""
    df = run_read_only_query(COUNTRY_LIST_QUERY)
    return ["All"] + df["country"].dropna().tolist()


@st.cache_data(ttl=600, show_spinner=False)
def load_executive_kpis(country: str = "All") -> pd.DataFrame:
    """Load Executive Overview KPI totals filtered by country."""
    df = run_read_only_query(EXECUTIVE_KPI_QUERY, {"country": country})
    return _coerce_numeric(df, ("gross_ordinary_purchase_value", "average_order_value"))


@st.cache_data(ttl=600, show_spinner=False)
def load_monthly_sales(country: str = "All") -> pd.DataFrame:
    """Load monthly ordinary purchase value and order trends."""
    df = run_read_only_query(MONTHLY_SALES_QUERY, {"country": country})
    return _coerce_numeric(df, ("gross_ordinary_purchase_value",))


@st.cache_data(ttl=600, show_spinner=False)
def load_country_performance(top_n: int = 10) -> pd.DataFrame:
    """Load top N countries by gross ordinary purchase value."""
    df = run_read_only_query(COUNTRY_PERFORMANCE_QUERY, {"top_n": int(top_n)})
    return _coerce_numeric(df, ("gross_ordinary_purchase_value",))


@st.cache_data(ttl=600, show_spinner=False)
def load_rfm_segment_summary() -> pd.DataFrame:
    """Load pre-aggregated RFM segment summary (7 segments, 4,333 customers)."""
    df = run_read_only_query(RFM_SEGMENT_SUMMARY_QUERY)
    return _coerce_numeric(
        df,
        ("total_monetary", "average_monetary", "average_frequency", "average_recency"),
    )


@st.cache_data(ttl=600, show_spinner=False)
def load_cohort_retention() -> pd.DataFrame:
    """Load observed cohort retention rows from analytics.vw_cohort_retention."""
    df = run_read_only_query(COHORT_RETENTION_QUERY)
    return _coerce_numeric(df, ("retention_percentage",))
