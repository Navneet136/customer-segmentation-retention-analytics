"""Data cleaning and transaction-classification script for UCI Online Retail.

This script reads ``data/raw/Online Retail.xlsx`` without modifying it, removes
exact duplicate rows across all original columns, normalizes ``CustomerID`` to a
nullable integer type, adds non-destructive classification flags and
``LineAmount``, and writes the cleaned dataset and cleaning report to disk.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


DEFAULT_INPUT_PATH = Path("data/raw/Online Retail.xlsx")
DEFAULT_OUTPUT_DATA_PATH = Path("data/processed/online_retail_cleaned.csv")
DEFAULT_REPORT_PATH = Path("reports/cleaning_report.txt")

REQUIRED_COLUMNS = (
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
)


def load_raw_dataset(file_path: Path) -> pd.DataFrame:
    """Load the raw Excel dataset in read-only mode and validate required columns.

    Args:
        file_path: Relative or absolute path to the raw Excel file.

    Returns:
        Raw dataset DataFrame.

    Raises:
        FileNotFoundError: If ``file_path`` does not exist or is not a file.
        ValueError: If required columns are missing from the dataset.
        RuntimeError: If the Excel file cannot be read or parsed.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"Dataset not found at '{file_path}'.")
    if not file_path.is_file():
        raise FileNotFoundError(
            f"Expected a file at '{file_path}', but found a directory or other object."
        )

    try:
        df = pd.read_excel(file_path)
    except Exception as exc:
        raise RuntimeError(f"Failed to read Excel dataset '{file_path}': {exc}") from exc

    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns in dataset: {missing_cols}")

    return df


def remove_exact_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Remove exact duplicate rows across all original columns.

    Args:
        df: Raw dataset DataFrame.

    Returns:
        Tuple of ``(deduplicated_df, duplicates_removed_count)``.
    """
    duplicates_removed = int(df.duplicated().sum())
    deduped_df = df.drop_duplicates(keep="first").copy()
    return deduped_df, duplicates_removed


def normalize_customer_id(series: pd.Series) -> pd.Series:
    """Normalize CustomerID to pandas nullable integer (Int64) without filling NAs.

    Args:
        series: Raw ``CustomerID`` Series.

    Returns:
        Series with dtype ``Int64``, preserving missing values as ``<NA>``.
    """
    numeric_ids = pd.to_numeric(series, errors="coerce")
    return numeric_ids.astype("Int64")


def add_classification_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Preserve original columns, normalize CustomerID, and add classification flags.

    Note:
        ``IsOrdinaryPurchase`` is a row-level eligibility flag for ordinary
        customer purchases (positive quantity, positive unit price, non-cancellation
        invoice, and known CustomerID). It does not imply that each row is a
        distinct customer purchase; RFM frequency must aggregate by distinct
        ``InvoiceNo``.

    Args:
        df: Deduplicated dataset DataFrame.

    Returns:
        DataFrame with normalized ``CustomerID`` and classification columns added.
    """
    cleaned = df.copy()
    cleaned["CustomerID"] = normalize_customer_id(cleaned["CustomerID"])

    invoice_str = cleaned["InvoiceNo"].fillna("").astype(str).str.strip()
    quantity = pd.to_numeric(cleaned["Quantity"], errors="coerce")
    unit_price = pd.to_numeric(cleaned["UnitPrice"], errors="coerce")

    is_cancellation = invoice_str.str.startswith("C")
    is_customer_identifiable = cleaned["CustomerID"].notna()

    cleaned["IsCancellation"] = is_cancellation
    cleaned["IsCustomerIdentifiable"] = is_customer_identifiable
    cleaned["IsOrdinaryPurchase"] = (
        (quantity > 0)
        & (unit_price > 0)
        & (~is_cancellation)
        & is_customer_identifiable
    )
    cleaned["IsUnattributedNegativeQuantity"] = (
        (quantity < 0)
        & (~is_cancellation)
        & (~is_customer_identifiable)
    )
    cleaned["IsNegativePriceAdjustment"] = unit_price < 0
    cleaned["IsZeroPrice"] = unit_price == 0
    cleaned["LineAmount"] = quantity * unit_price

    return cleaned


def build_cleaning_report(
    original_rows: int,
    duplicates_removed: int,
    cleaned_df: pd.DataFrame,
) -> str:
    """Build a human-readable cleaning summary report.

    Args:
        original_rows: Row count before duplicate removal.
        duplicates_removed: Number of exact duplicate rows removed.
        cleaned_df: Final cleaned DataFrame with classification columns.

    Returns:
        Formatted plain-text cleaning report.
    """
    final_rows = len(cleaned_df)
    quantity = pd.to_numeric(cleaned_df["Quantity"], errors="coerce")
    unit_price = pd.to_numeric(cleaned_df["UnitPrice"], errors="coerce")

    flag_columns = (
        "IsCancellation",
        "IsCustomerIdentifiable",
        "IsOrdinaryPurchase",
        "IsUnattributedNegativeQuantity",
        "IsNegativePriceAdjustment",
        "IsZeroPrice",
    )

    lines = [
        "=" * 72,
        "UCI ONLINE RETAIL - DATA CLEANING REPORT",
        "=" * 72,
        "",
        "1. ROW COUNTS",
        f"   - Original row count:            {original_rows:,}",
        f"   - Exact duplicate rows removed:  {duplicates_removed:,}",
        f"   - Final row count:               {final_rows:,}",
        "",
        "2. CLASSIFICATION FLAG COUNTS (TRUE RECORDS IN CLEANED DATASET)",
    ]

    for flag in flag_columns:
        lines.append(f"   - {flag}: {int(cleaned_df[flag].sum()):,}")

    lines.extend(
        [
            "",
            "3. MISSING VALUES IN CLEANED DATASET",
            f"   - Missing CustomerID:  {int(cleaned_df['CustomerID'].isna().sum()):,}",
            f"   - Missing Description: {int(cleaned_df['Description'].isna().sum()):,}",
            "",
            "4. UNIT PRICE BREAKDOWN",
            f"   - Positive (> 0): {int((unit_price > 0).sum()):,}",
            f"   - Zero (== 0):    {int((unit_price == 0).sum()):,}",
            f"   - Negative (< 0): {int((unit_price < 0).sum()):,}",
            "",
            "5. QUANTITY BREAKDOWN",
            f"   - Positive (> 0): {int((quantity > 0).sum()):,}",
            f"   - Zero (== 0):    {int((quantity == 0).sum()):,}",
            f"   - Negative (< 0): {int((quantity < 0).sum()):,}",
            "",
        ]
    )

    return "\n".join(lines)


def save_outputs(
    cleaned_df: pd.DataFrame,
    report_text: str,
    output_data_path: Path,
    report_path: Path,
) -> tuple[Path, Path]:
    """Save the cleaned dataset CSV and cleaning report to disk.

    Args:
        cleaned_df: Final cleaned DataFrame.
        report_text: Formatted cleaning report text.
        output_data_path: Destination CSV path.
        report_path: Destination text report path.

    Returns:
        Tuple of ``(output_data_path, report_path)``.
    """
    output_data_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    cleaned_df.to_csv(output_data_path, index=False)
    report_path.write_text(report_text, encoding="utf-8")

    return output_data_path, report_path


def run_cleaning(
    input_path: Path = DEFAULT_INPUT_PATH,
    output_data_path: Path = DEFAULT_OUTPUT_DATA_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
) -> tuple[Path, Path]:
    """Execute the full data-cleaning pipeline without altering the raw file.

    Args:
        input_path: Path to the raw Excel dataset.
        output_data_path: Destination path for the cleaned CSV.
        report_path: Destination path for the cleaning report.

    Returns:
        Tuple of ``(output_data_path, report_path)``.
    """
    raw_df = load_raw_dataset(input_path)
    original_rows = len(raw_df)

    deduped_df, duplicates_removed = remove_exact_duplicates(raw_df)
    cleaned_df = add_classification_columns(deduped_df)
    report_text = build_cleaning_report(original_rows, duplicates_removed, cleaned_df)

    return save_outputs(cleaned_df, report_text, output_data_path, report_path)


def main() -> int:
    """CLI entry point for running the data-cleaning pipeline."""
    try:
        output_data_path, report_path = run_cleaning()
    except (FileNotFoundError, ValueError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print("Data cleaning completed successfully.")
    print(f"  - Cleaned dataset: {output_data_path}")
    print(f"  - Cleaning report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
