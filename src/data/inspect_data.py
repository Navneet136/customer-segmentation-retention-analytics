"""Read-only data-quality inspection script for the UCI Online Retail dataset.

This script inspects ``data/raw/Online Retail.xlsx`` without modifying it and
writes structured and human-readable quality reports under ``reports/``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd


DEFAULT_INPUT_PATH = Path("data/raw/Online Retail.xlsx")
DEFAULT_REPORTS_DIR = Path("reports")


def load_raw_dataset(file_path: Path) -> pd.DataFrame:
    """Load the raw Excel dataset in read-only mode.

    Args:
        file_path: Relative or absolute path to the raw Excel file.

    Returns:
        DataFrame containing the raw dataset.

    Raises:
        FileNotFoundError: If ``file_path`` does not exist or is not a file.
        RuntimeError: If the Excel file cannot be read or parsed.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"Dataset not found at '{file_path}'.")
    if not file_path.is_file():
        raise FileNotFoundError(f"Expected a file at '{file_path}', but found a directory or other object.")

    try:
        return pd.read_excel(file_path)
    except Exception as exc:
        raise RuntimeError(f"Failed to read Excel dataset '{file_path}': {exc}") from exc


def compute_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """Compute missing-value counts and percentages for each column.

    Args:
        df: Raw dataset DataFrame.

    Returns:
        DataFrame indexed by column name with ``missing_count`` and
        ``missing_percentage`` columns.
    """
    total_rows = len(df)
    missing_counts = df.isna().sum()
    if total_rows > 0:
        missing_pct = (missing_counts / total_rows) * 100.0
    else:
        missing_pct = pd.Series(0.0, index=df.columns)

    missing_df = pd.DataFrame(
        {
            "column": df.columns.astype(str),
            "missing_count": missing_counts.astype(int).values,
            "missing_percentage": missing_pct.round(4).astype(float).values,
        }
    )
    return missing_df


def _safe_numeric_series(df: pd.DataFrame, column: str) -> pd.Series | None:
    """Return a numeric Series for ``column`` if present, else ``None``."""
    if column not in df.columns:
        return None
    return pd.to_numeric(df[column], errors="coerce")


def _sign_breakdown(series: pd.Series | None) -> dict[str, int] | None:
    """Count negative, zero, and positive values in a numeric Series."""
    if series is None:
        return None
    valid = series.dropna()
    return {
        "negative": int((valid < 0).sum()),
        "zero": int((valid == 0).sum()),
        "positive": int((valid > 0).sum()),
    }


def _min_max_numeric(series: pd.Series | None) -> dict[str, float | None] | None:
    """Return min and max values for a numeric Series as native floats."""
    if series is None:
        return None
    valid = series.dropna()
    if valid.empty:
        return {"min": None, "max": None}
    return {
        "min": float(valid.min()),
        "max": float(valid.max()),
    }


def compute_summary_metrics(df: pd.DataFrame, missing_df: pd.DataFrame) -> dict[str, Any]:
    """Run all required data-quality checks and return a JSON-serializable summary.

    Args:
        df: Raw dataset DataFrame.
        missing_df: Precomputed missing-values table from ``compute_missing_values``.

    Returns:
        Dictionary containing all data-quality metrics.
    """
    rows, cols = df.shape
    dtypes = {str(col): str(dtype) for col, dtype in df.dtypes.items()}

    exact_duplicate_rows = int(df.duplicated().sum())

    unique_counts = {
        col: int(df[col].nunique(dropna=True)) if col in df.columns else None
        for col in ("InvoiceNo", "CustomerID", "StockCode", "Country")
    }

    cancellation_info: dict[str, int | None]
    if "InvoiceNo" in df.columns:
        invoice_str = df["InvoiceNo"].dropna().astype(str).str.strip()
        cancel_mask = invoice_str.str.startswith("C")
        cancellation_info = {
            "rows_starting_with_C": int(cancel_mask.sum()),
            "unique_invoices_starting_with_C": int(invoice_str[cancel_mask].nunique()),
        }
    else:
        cancellation_info = {
            "rows_starting_with_C": None,
            "unique_invoices_starting_with_C": None,
        }

    quantity_series = _safe_numeric_series(df, "Quantity")
    unit_price_series = _safe_numeric_series(df, "UnitPrice")

    quantity_signs = _sign_breakdown(quantity_series)
    unit_price_signs = _sign_breakdown(unit_price_series)

    quantity_min_max = _min_max_numeric(quantity_series)
    unit_price_min_max = _min_max_numeric(unit_price_series)

    missing_description_rows = (
        int(df["Description"].isna().sum()) if "Description" in df.columns else None
    )
    missing_customer_id_rows = (
        int(df["CustomerID"].isna().sum()) if "CustomerID" in df.columns else None
    )

    if "InvoiceDate" in df.columns:
        parsed_dates = pd.to_datetime(df["InvoiceDate"], errors="coerce").dropna()
        if not parsed_dates.empty:
            invoice_date_range = {
                "min": parsed_dates.min().isoformat(),
                "max": parsed_dates.max().isoformat(),
            }
        else:
            invoice_date_range = {"min": None, "max": None}
    else:
        invoice_date_range = {"min": None, "max": None}

    numeric_df = df.select_dtypes(include="number")
    numeric_stats: dict[str, dict[str, float | int | None]] = {}
    if not numeric_df.empty:
        desc = numeric_df.describe().T
        for col_name, row in desc.iterrows():
            numeric_stats[str(col_name)] = {
                stat: (None if pd.isna(val) else float(val))
                for stat, val in row.items()
            }

    missing_summary = {
        str(row["column"]): {
            "missing_count": int(row["missing_count"]),
            "missing_percentage": float(row["missing_percentage"]),
        }
        for _, row in missing_df.iterrows()
    }

    return {
        "dimensions": {"rows": int(rows), "columns": int(cols)},
        "columns": list(df.columns.astype(str)),
        "dtypes": dtypes,
        "missing_values": missing_summary,
        "exact_duplicate_rows": exact_duplicate_rows,
        "unique_counts": unique_counts,
        "cancellations": cancellation_info,
        "quantity_breakdown": quantity_signs,
        "unit_price_breakdown": unit_price_signs,
        "missing_description_rows": missing_description_rows,
        "missing_customer_id_rows": missing_customer_id_rows,
        "invoice_date_range": invoice_date_range,
        "quantity_range": quantity_min_max,
        "unit_price_range": unit_price_min_max,
        "numerical_statistics": numeric_stats,
    }


def format_text_report(summary: dict[str, Any], df: pd.DataFrame) -> str:
    """Format the inspection summary into a readable plain-text report.

    Args:
        summary: Structured summary dictionary from ``compute_summary_metrics``.
        df: Raw dataset DataFrame (used to render the numerical statistics table).

    Returns:
        Formatted multi-section text report.
    """
    lines: list[str] = [
        "=" * 72,
        "UCI ONLINE RETAIL - RAW DATA QUALITY INSPECTION REPORT",
        "=" * 72,
        "",
        "1. DATASET DIMENSIONS",
        f"   Rows:    {summary['dimensions']['rows']:,}",
        f"   Columns: {summary['dimensions']['columns']}",
        "",
        "2. COLUMNS AND DATA TYPES",
    ]

    for col, dtype in summary["dtypes"].items():
        lines.append(f"   - {col}: {dtype}")

    lines.extend(["", "3. MISSING VALUES (COUNT & PERCENTAGE)"])
    for col, info in summary["missing_values"].items():
        lines.append(
            f"   - {col}: {info['missing_count']:,} ({info['missing_percentage']:.4f}%)"
        )

    lines.extend(
        [
            "",
            "4. EXACT DUPLICATE ROWS",
            f"   Exact duplicate rows (excluding first occurrence): {summary['exact_duplicate_rows']:,}",
            "",
            "5. UNIQUE VALUE COUNTS",
        ]
    )
    for col, count in summary["unique_counts"].items():
        display_val = f"{count:,}" if count is not None else "N/A (column missing)"
        lines.append(f"   - {col}: {display_val}")

    cancel = summary["cancellations"]
    lines.extend(
        [
            "",
            "6. POTENTIAL CANCELLATIONS (INVOICES STARTING WITH 'C')",
            f"   Rows with InvoiceNo starting with 'C': {cancel['rows_starting_with_C']:,}"
            if cancel["rows_starting_with_C"] is not None
            else "   Rows with InvoiceNo starting with 'C': N/A",
            f"   Unique InvoiceNo starting with 'C':   {cancel['unique_invoices_starting_with_C']:,}"
            if cancel["unique_invoices_starting_with_C"] is not None
            else "   Unique InvoiceNo starting with 'C':   N/A",
        ]
    )

    qty = summary["quantity_breakdown"]
    lines.extend(["", "7. QUANTITY SIGN BREAKDOWN (NOTE: NEGATIVE VALUES MAY BE RETURNS/ADJUSTMENTS)"])
    if qty is not None:
        lines.extend(
            [
                f"   - Negative (< 0): {qty['negative']:,}",
                f"   - Zero (== 0):    {qty['zero']:,}",
                f"   - Positive (> 0): {qty['positive']:,}",
            ]
        )
    else:
        lines.append("   N/A (Quantity column missing)")

    price = summary["unit_price_breakdown"]
    lines.extend(["", "8. UNIT PRICE SIGN BREAKDOWN"])
    if price is not None:
        lines.extend(
            [
                f"   - Negative (< 0): {price['negative']:,}",
                f"   - Zero (== 0):    {price['zero']:,}",
                f"   - Positive (> 0): {price['positive']:,}",
            ]
        )
    else:
        lines.append("   N/A (UnitPrice column missing)")

    desc_missing = summary["missing_description_rows"]
    cust_missing = summary["missing_customer_id_rows"]
    lines.extend(
        [
            "",
            "9. MISSING PRODUCT DESCRIPTIONS & CUSTOMER IDS",
            f"   - Missing Description rows: {desc_missing:,}"
            if desc_missing is not None
            else "   - Missing Description rows: N/A",
            f"   - Missing CustomerID rows:  {cust_missing:,}"
            if cust_missing is not None
            else "   - Missing CustomerID rows:  N/A",
            "",
            "10. INVOICE DATE RANGE",
            f"   - Min InvoiceDate: {summary['invoice_date_range']['min']}",
            f"   - Max InvoiceDate: {summary['invoice_date_range']['max']}",
            "",
            "11. QUANTITY & UNIT PRICE MIN / MAX",
        ]
    )

    if summary["quantity_range"] is not None:
        lines.append(
            f"   - Quantity:  min={summary['quantity_range']['min']}, max={summary['quantity_range']['max']}"
        )
    else:
        lines.append("   - Quantity:  N/A")

    if summary["unit_price_range"] is not None:
        lines.append(
            f"   - UnitPrice: min={summary['unit_price_range']['min']}, max={summary['unit_price_range']['max']}"
        )
    else:
        lines.append("   - UnitPrice: N/A")

    lines.extend(["", "12. BASIC NUMERICAL STATISTICS"])
    numeric_df = df.select_dtypes(include="number")
    if not numeric_df.empty:
        stats_table = numeric_df.describe().to_string()
        for table_line in stats_table.splitlines():
            lines.append(f"   {table_line}")
    else:
        lines.append("   No numerical columns found.")

    lines.append("")
    return "\n".join(lines)


def save_reports(
    reports_dir: Path,
    report_text: str,
    missing_df: pd.DataFrame,
    summary: dict[str, Any],
) -> tuple[Path, Path, Path]:
    """Write the text report, missing-values CSV, and JSON summary to disk.

    Args:
        reports_dir: Output directory for generated reports.
        report_text: Formatted plain-text inspection report.
        missing_df: DataFrame of missing-value counts and percentages.
        summary: Structured inspection summary dictionary.

    Returns:
        Tuple of paths ``(txt_path, csv_path, json_path)``.
    """
    reports_dir.mkdir(parents=True, exist_ok=True)

    txt_path = reports_dir / "data_quality_report.txt"
    csv_path = reports_dir / "missing_values.csv"
    json_path = reports_dir / "data_quality_summary.json"

    txt_path.write_text(report_text, encoding="utf-8")
    missing_df.to_csv(csv_path, index=False)
    with json_path.open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    return txt_path, csv_path, json_path


def run_inspection(
    input_path: Path = DEFAULT_INPUT_PATH,
    reports_dir: Path = DEFAULT_REPORTS_DIR,
) -> tuple[Path, Path, Path]:
    """Execute the full read-only data-quality inspection pipeline.

    Args:
        input_path: Path to the raw Excel dataset.
        reports_dir: Directory where report artifacts will be saved.

    Returns:
        Tuple of generated report paths ``(txt_path, csv_path, json_path)``.
    """
    df = load_raw_dataset(input_path)
    missing_df = compute_missing_values(df)
    summary = compute_summary_metrics(df, missing_df)
    report_text = format_text_report(summary, df)
    return save_reports(reports_dir, report_text, missing_df, summary)


def main() -> int:
    """CLI entry point for running the raw data inspection."""
    try:
        txt_path, csv_path, json_path = run_inspection()
    except (FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print("Data-quality inspection completed successfully.")
    print(f"  - Text report:     {txt_path}")
    print(f"  - Missing values:  {csv_path}")
    print(f"  - JSON summary:    {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
