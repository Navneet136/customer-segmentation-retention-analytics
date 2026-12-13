"""Streamlit dashboard for Customer Segmentation & Retention Analytics."""

from __future__ import annotations

import streamlit as st

from charts import (
    build_cohort_heatmap,
    build_cohort_size_chart,
    build_country_bar_chart,
    build_monthly_sales_chart,
    build_segment_count_chart,
    build_segment_monetary_chart,
)
from db import test_connection
from queries import (
    load_cohort_retention,
    load_country_list,
    load_country_performance,
    load_executive_kpis,
    load_monthly_sales,
    load_rfm_segment_summary,
)


st.set_page_config(
    page_title="Customer Segmentation & Retention Analytics",
    layout="wide",
)


def format_gbp_compact(value: float) -> str:
    """Format large GBP amounts compactly (M/K) to prevent KPI card truncation."""
    abs_val = abs(value)
    if abs_val >= 1_000_000:
        return f"£{value / 1_000_000:.2f}M"
    if abs_val >= 100_000:
        return f"£{value / 1_000:.1f}K"
    return f"£{value:,.2f}"


def render_executive_overview() -> None:
    """Render Page 1: Executive Overview using analytics.fact_transaction_line."""
    st.title("Executive Overview")
    st.caption(
        "Scope: Ordinary purchases (`is_ordinary_purchase = TRUE`) from "
        "`analytics.fact_transaction_line`. Gross Ordinary Purchase Value excludes "
        "cancellations and adjustments and does not represent realized net revenue."
    )

    countries = load_country_list()
    col_filter, col_topn = st.columns([2, 1])
    with col_filter:
        selected_country = st.selectbox("Filter KPIs & Monthly Trend by Country", countries)
    with col_topn:
        top_n_countries = st.slider("Top Countries to Display", min_value=5, max_value=20, value=10)

    kpis = load_executive_kpis(selected_country).iloc[0]
    gross_val = float(kpis["gross_ordinary_purchase_value"])
    avg_order_val = float(kpis["average_order_value"])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "Gross Ordinary Purchase Value",
        format_gbp_compact(gross_val),
        help=f"Exact value: £{gross_val:,.2f}",
    )
    c2.metric("Total Customers", f"{int(kpis['total_customers']):,}")
    c3.metric("Total Orders", f"{int(kpis['total_orders']):,}")
    c4.metric(
        "Average Order Value",
        format_gbp_compact(avg_order_val),
        help=f"Exact value: £{avg_order_val:,.2f}",
    )
    st.caption(
        f"Exact Gross Ordinary Purchase Value ({selected_country}): **£{gross_val:,.2f}**"
    )

    st.info(
        "Note: December 2011 is an incomplete month (dataset ends on 2011-12-09). "
        "Total Customers excludes rows with NULL CustomerID; Total Orders counts distinct invoices."
    )

    monthly_df = load_monthly_sales(selected_country)
    country_df = load_country_performance(top_n_countries)

    left_col, right_col = st.columns([3, 2])
    with left_col:
        st.plotly_chart(build_monthly_sales_chart(monthly_df), use_container_width=True)
    with right_col:
        st.plotly_chart(build_country_bar_chart(country_df), use_container_width=True)


def render_customer_segmentation() -> None:
    """Render Page 2: Customer Segmentation using analytics.vw_rfm_segment_summary."""
    st.title("Customer Segmentation (RFM)")
    st.caption(
        "Scope: Qualifying merchandise purchases from `analytics.vw_rfm_segment_summary` "
        "(excludes 16 non-merchandise/special-pricing StockCodes and bulk-reversal invoices "
        "581483 & 541431)."
    )

    segment_df = load_rfm_segment_summary()
    total_customers = int(segment_df["customer_count"].sum())
    total_monetary = float(segment_df["total_monetary"].sum())
    weighted_avg_recency = float(
        (segment_df["average_recency"] * segment_df["customer_count"]).sum() / total_customers
    )
    weighted_avg_freq = float(
        (segment_df["average_frequency"] * segment_df["customer_count"]).sum() / total_customers
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total RFM Customers", f"{total_customers:,}")
    c2.metric("RFM Segments", f"{len(segment_df)}")
    c3.metric(
        "Total Merchandise Value",
        format_gbp_compact(total_monetary),
        help=f"Exact value: £{total_monetary:,.2f}",
    )
    c4.metric("Avg Recency / Avg Frequency", f"{weighted_avg_recency:.1f}d / {weighted_avg_freq:.2f}")
    st.caption(f"Exact Total Merchandise Value across 7 segments: **£{total_monetary:,.2f}**")

    left_col, right_col = st.columns(2)
    with left_col:
        st.plotly_chart(build_segment_count_chart(segment_df), use_container_width=True)
    with right_col:
        st.plotly_chart(build_segment_monetary_chart(segment_df), use_container_width=True)

    st.subheader("RFM Segment Summary Table")
    display_df = segment_df.copy()
    display_df.columns = [
        "Segment",
        "Customer Count",
        "Total Monetary (£)",
        "Average Monetary (£)",
        "Average Frequency",
        "Average Recency (Days)",
    ]
    st.dataframe(
        display_df.style.format(
            {
                "Customer Count": "{:,}",
                "Total Monetary (£)": "£{:,.2f}",
                "Average Monetary (£)": "£{:,.2f}",
                "Average Frequency": "{:.2f}",
                "Average Recency (Days)": "{:.2f}",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )


def render_retention_analysis() -> None:
    """Render Page 3: Retention Analysis using analytics.vw_cohort_retention."""
    st.title("Retention Analysis")
    st.caption(
        "Scope: Monthly acquisition cohorts from `analytics.vw_cohort_retention` "
        "(merchandise-only qualifying purchases). Unobserved future periods are left blank."
    )

    cohort_df = load_cohort_retention()
    month0_df = cohort_df[cohort_df["month_number"] == 0]
    month1_df = cohort_df[cohort_df["month_number"] == 1]

    total_cohorts = int(month0_df["cohort_month"].nunique())
    total_cohort_customers = int(month0_df["cohort_size"].sum())
    avg_m1_retention = (
        float(month1_df["active_customers"].sum() / month1_df["cohort_size"].sum() * 100.0)
        if not month1_df.empty
        else 0.0
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Observed Cohorts", f"{total_cohorts}")
    c2.metric("Total Acquired Customers (Month 0)", f"{total_cohort_customers:,}")
    c3.metric("Weighted Month 1 Retention", f"{avg_m1_retention:.2f}%")

    st.info(
        "Partial Month Caveat: December 2011 ends on 2011-12-09 (9 days observed). "
        "Both the `2011-12 (Partial)` cohort and the final diagonal of earlier cohorts "
        "reflect partial-month activity."
    )

    st.plotly_chart(build_cohort_heatmap(cohort_df), use_container_width=True)
    st.plotly_chart(build_cohort_size_chart(cohort_df), use_container_width=True)


def main() -> None:
    """Run the Streamlit dashboard with sidebar navigation and graceful error handling."""
    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Select Dashboard Section",
        ["Executive Overview", "Customer Segmentation", "Retention Analysis"],
    )
    st.sidebar.markdown("---")
    st.sidebar.caption(
        "Data Source: PostgreSQL `customer_analytics` (`analytics` schema). "
        "Read-only analytical views."
    )

    try:
        test_connection()
        if page == "Executive Overview":
            render_executive_overview()
        elif page == "Customer Segmentation":
            render_customer_segmentation()
        else:
            render_retention_analysis()
    except (ValueError, RuntimeError) as exc:
        st.error(f"Dashboard Error: {exc}")
        st.info(
            "See `dashboard/README.md` for PostgreSQL connection troubleshooting steps."
        )


if __name__ == "__main__":
    main()
