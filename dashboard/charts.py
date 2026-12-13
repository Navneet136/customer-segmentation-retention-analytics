"""Plotly chart builders for the Customer Segmentation & Retention Analytics dashboard."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def _apply_common_layout(fig: go.Figure, *, right_margin: int = 30, top_margin: int = 65) -> go.Figure:
    """Apply consistent margins, title alignment, and responsive axis auto-margins."""
    fig.update_layout(
        title_x=0.0,
        margin=dict(l=20, r=right_margin, t=top_margin, b=30),
    )
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def build_monthly_sales_chart(df: pd.DataFrame) -> go.Figure:
    """Build a monthly gross ordinary purchase value line chart marking Dec 2011 as incomplete."""
    plot_df = df.copy()
    plot_df["sales_month_dt"] = pd.to_datetime(plot_df["sales_month"])
    plot_df["month_label"] = plot_df["sales_month_dt"].dt.strftime("%Y-%m")
    plot_df["status"] = plot_df["is_partial_month"].map(
        {True: "Incomplete Month (ends 2011-12-09)", False: "Full Month"}
    )

    fig = px.line(
        plot_df,
        x="month_label",
        y="gross_ordinary_purchase_value",
        markers=True,
        title="Monthly Gross Ordinary Purchase Value (Dec 2011 Incomplete)",
        labels={
            "month_label": "Month",
            "gross_ordinary_purchase_value": "Gross Ordinary Purchase Value (£)",
        },
        hover_data={
            "distinct_orders": ":,",
            "active_customers": ":,",
            "status": True,
            "gross_ordinary_purchase_value": ":,.2f",
        },
    )
    fig.update_traces(line=dict(color="#1f77b4", width=3), marker=dict(size=8))

    partial_rows = plot_df[plot_df["is_partial_month"] == True]  # noqa: E712
    if not partial_rows.empty:
        row = partial_rows.iloc[-1]
        fig.add_trace(
            go.Scatter(
                x=[row["month_label"]],
                y=[row["gross_ordinary_purchase_value"]],
                mode="markers+text",
                text=["Incomplete (Dec 1–9)"],
                textposition="top left",
                marker=dict(color="#d62728", size=12, symbol="diamond"),
                name="Incomplete Month (Dec 2011)",
                hovertemplate=(
                    "Month: %{x}<br>"
                    "Gross Ordinary Purchase Value: £%{y:,.2f}<br>"
                    "Note: Dataset ends 2011-12-09<extra></extra>"
                ),
            )
        )

    max_y = float(plot_df["gross_ordinary_purchase_value"].max()) if not plot_df.empty else 0.0
    fig.update_layout(
        yaxis_tickprefix="£",
        yaxis_tickformat=",",
        yaxis_range=[0, max_y * 1.15] if max_y > 0 else None,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return _apply_common_layout(fig, right_margin=30, top_margin=75)


def build_country_bar_chart(df: pd.DataFrame) -> go.Figure:
    """Build a horizontal bar chart of gross ordinary purchase value by country."""
    plot_df = df.sort_values("gross_ordinary_purchase_value", ascending=True).copy()
    max_x = float(plot_df["gross_ordinary_purchase_value"].max()) if not plot_df.empty else 0.0

    fig = px.bar(
        plot_df,
        x="gross_ordinary_purchase_value",
        y="country",
        orientation="h",
        title=f"Top {len(plot_df)} Countries by Gross Ordinary Purchase Value",
        labels={
            "country": "Country",
            "gross_ordinary_purchase_value": "Gross Ordinary Purchase Value (£)",
        },
        hover_data={
            "unique_customers": ":,",
            "distinct_orders": ":,",
            "gross_ordinary_purchase_value": ":,.2f",
        },
        text="gross_ordinary_purchase_value",
    )
    fig.update_traces(
        marker_color="#2ca02c",
        texttemplate="£%{text:,.0f}",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        xaxis_tickprefix="£",
        xaxis_tickformat=",",
        xaxis_range=[0, max_x * 1.28] if max_x > 0 else None,
    )
    return _apply_common_layout(fig, right_margin=80, top_margin=60)


def build_segment_count_chart(df: pd.DataFrame) -> go.Figure:
    """Build a bar chart of customer count by RFM segment."""
    plot_df = df.sort_values("customer_count", ascending=True).copy()
    max_x = float(plot_df["customer_count"].max()) if not plot_df.empty else 0.0

    fig = px.bar(
        plot_df,
        x="customer_count",
        y="segment",
        orientation="h",
        title="Customer Count by RFM Segment",
        labels={"segment": "RFM Segment", "customer_count": "Customers"},
        text="customer_count",
    )
    fig.update_traces(
        marker_color="#1f77b4",
        texttemplate="%{text:,}",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        xaxis_tickformat=",",
        xaxis_range=[0, max_x * 1.22] if max_x > 0 else None,
    )
    return _apply_common_layout(fig, right_margin=60, top_margin=60)


def build_segment_monetary_chart(df: pd.DataFrame) -> go.Figure:
    """Build a bar chart of total monetary value by RFM segment."""
    plot_df = df.sort_values("total_monetary", ascending=True).copy()
    max_x = float(plot_df["total_monetary"].max()) if not plot_df.empty else 0.0

    fig = px.bar(
        plot_df,
        x="total_monetary",
        y="segment",
        orientation="h",
        title="Total Merchandise Monetary Value by RFM Segment",
        labels={"segment": "RFM Segment", "total_monetary": "Total Monetary Value (£)"},
        text="total_monetary",
    )
    fig.update_traces(
        marker_color="#ff7f0e",
        texttemplate="£%{text:,.0f}",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        xaxis_tickprefix="£",
        xaxis_tickformat=",",
        xaxis_range=[0, max_x * 1.28] if max_x > 0 else None,
    )
    return _apply_common_layout(fig, right_margin=80, top_margin=60)


def _format_cohort_label(cohort_month: pd.Timestamp) -> str:
    """Format cohort month label and mark December 2011 as partial."""
    label = pd.Timestamp(cohort_month).strftime("%Y-%m")
    return f"{label} (Partial)" if label == "2011-12" else label


def build_cohort_heatmap(df: pd.DataFrame) -> go.Figure:
    """Build a cohort retention heatmap preserving unobserved periods as blank (NaN)."""
    plot_df = df.copy()
    plot_df["cohort_dt"] = pd.to_datetime(plot_df["cohort_month"])
    plot_df["cohort_label"] = plot_df["cohort_dt"].apply(_format_cohort_label)

    # Keep chronological cohort ordering without filling unobserved months with 0.
    cohort_order = (
        plot_df[["cohort_dt", "cohort_label"]]
        .drop_duplicates()
        .sort_values("cohort_dt")["cohort_label"]
        .tolist()
    )

    pivot = (
        plot_df.pivot(
            index="cohort_label",
            columns="month_number",
            values="retention_percentage",
        )
        .reindex(cohort_order)
    )

    text_matrix = pivot.map(lambda v: f"{v:.1f}%" if pd.notna(v) else "")

    fig = go.Figure(
        data=go.Heatmap(
            z=pivot.values,
            x=[f"M{int(c)}" for c in pivot.columns],
            y=pivot.index.tolist(),
            text=text_matrix.values,
            texttemplate="%{text}",
            colorscale="Blues",
            zmin=0,
            zmax=100,
            hoverongaps=False,
            hovertemplate=(
                "Cohort: %{y}<br>"
                "Offset: %{x}<br>"
                "Retention: %{z:.2f}%<extra></extra>"
            ),
            colorbar=dict(title="Retention %", ticksuffix="%"),
        )
    )
    fig.update_layout(
        title="Monthly Cohort Retention Heatmap % (Dec 2011 Partial: Ends 2011-12-09)",
        xaxis_title="Months Since First Qualifying Purchase",
        yaxis_title="Cohort Month",
        yaxis=dict(autorange="reversed"),
        height=540,
    )
    return _apply_common_layout(fig, right_margin=30, top_margin=65)


def build_cohort_size_chart(df: pd.DataFrame) -> go.Figure:
    """Build a bar chart of Month 0 cohort sizes."""
    cohort_sizes = (
        df[df["month_number"] == 0][["cohort_month", "cohort_size"]]
        .drop_duplicates()
        .copy()
    )
    cohort_sizes["cohort_dt"] = pd.to_datetime(cohort_sizes["cohort_month"])
    cohort_sizes = cohort_sizes.sort_values("cohort_dt")
    cohort_sizes["cohort_label"] = cohort_sizes["cohort_dt"].apply(_format_cohort_label)
    max_y = float(cohort_sizes["cohort_size"].max()) if not cohort_sizes.empty else 0.0

    fig = px.bar(
        cohort_sizes,
        x="cohort_label",
        y="cohort_size",
        title="Cohort Size (Month 0 Qualifying Customers)",
        labels={"cohort_label": "Cohort Month", "cohort_size": "Customers (Month 0)"},
        text="cohort_size",
    )
    fig.update_traces(
        marker_color="#2c7fb8",
        texttemplate="%{text:,}",
        textposition="outside",
        cliponaxis=False,
    )
    fig.update_layout(
        yaxis_tickformat=",",
        yaxis_range=[0, max_y * 1.15] if max_y > 0 else None,
    )
    return _apply_common_layout(fig, right_margin=30, top_margin=60)
