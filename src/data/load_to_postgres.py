"""ETL script to load the PostgreSQL staging table into the analytical star schema.

Reads ``analytics.stg_online_retail`` and populates:
  - ``analytics.dim_customer``
  - ``analytics.dim_product``
  - ``analytics.fact_transaction_line``

The entire load and validation run inside a single database transaction so any
failure or validation mismatch rolls back cleanly.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError


@dataclass(frozen=True)
class ETLValidationResult:
    """Summary of loaded row counts and post-load integrity checks."""

    staging_rows: int
    dim_customer_rows: int
    dim_product_rows: int
    fact_rows: int
    orphaned_product_fks: int
    orphaned_customer_fks: int
    null_customer_id_rows: int

    @property
    def is_valid(self) -> bool:
        """Return True if row counts match staging and no orphaned FKs exist."""
        return (
            self.fact_rows == self.staging_rows
            and self.orphaned_product_fks == 0
            and self.orphaned_customer_fks == 0
        )


def get_database_url() -> str:
    """Load and validate the DATABASE_URL environment variable."""
    load_dotenv()
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError(
            "DATABASE_URL environment variable is not set. "
            "Set it in your environment or .env file before running the ETL."
        )
    return database_url


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy 2.x Engine and validate database connectivity."""
    engine = create_engine(database_url, future=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        engine.dispose()
        raise RuntimeError(f"Failed to connect to PostgreSQL: {exc}") from exc
    return engine


def clear_analytical_tables(conn: Connection) -> None:
    """Clear analytical tables in dependency order without touching staging."""
    conn.execute(
        text(
            """
            TRUNCATE TABLE
                analytics.fact_transaction_line,
                analytics.dim_product,
                analytics.dim_customer
            RESTART IDENTITY;
            """
        )
    )


def load_dim_customer(conn: Connection) -> int:
    """Populate analytics.dim_customer with distinct non-null CustomerIDs."""
    result = conn.execute(
        text(
            """
            INSERT INTO analytics.dim_customer (
                customer_id,
                first_invoice_date,
                last_invoice_date
            )
            SELECT
                customer_id,
                MIN(invoice_date) FILTER (WHERE is_ordinary_purchase IS TRUE) AS first_invoice_date,
                MAX(invoice_date) FILTER (WHERE is_ordinary_purchase IS TRUE) AS last_invoice_date
            FROM analytics.stg_online_retail
            WHERE customer_id IS NOT NULL
            GROUP BY customer_id;
            """
        )
    )
    return int(result.rowcount or 0)


def load_dim_product(conn: Connection) -> int:
    """Populate analytics.dim_product with distinct (stock_code, description) pairs."""
    result = conn.execute(
        text(
            """
            INSERT INTO analytics.dim_product (
                stock_code,
                description
            )
            SELECT DISTINCT
                stock_code,
                description
            FROM analytics.stg_online_retail;
            """
        )
    )
    return int(result.rowcount or 0)


def load_fact_transaction_line(conn: Connection) -> int:
    """Populate analytics.fact_transaction_line with all staging rows."""
    result = conn.execute(
        text(
            """
            INSERT INTO analytics.fact_transaction_line (
                invoice_no,
                product_key,
                customer_id,
                invoice_date,
                quantity,
                unit_price,
                line_amount,
                country,
                is_cancellation,
                is_customer_identifiable,
                is_ordinary_purchase,
                is_unattributed_negative_quantity,
                is_negative_price_adjustment,
                is_zero_price
            )
            SELECT
                s.invoice_no,
                p.product_key,
                s.customer_id,
                s.invoice_date,
                s.quantity,
                s.unit_price,
                s.line_amount,
                s.country,
                s.is_cancellation,
                s.is_customer_identifiable,
                s.is_ordinary_purchase,
                s.is_unattributed_negative_quantity,
                s.is_negative_price_adjustment,
                s.is_zero_price
            FROM analytics.stg_online_retail AS s
            INNER JOIN analytics.dim_product AS p
                ON s.stock_code = p.stock_code
               AND s.description IS NOT DISTINCT FROM p.description;
            """
        )
    )
    return int(result.rowcount or 0)


def validate_load(conn: Connection) -> ETLValidationResult:
    """Verify loaded row counts against staging and check for orphaned foreign keys."""
    staging_rows = int(
        conn.execute(text("SELECT COUNT(*) FROM analytics.stg_online_retail")).scalar_one()
    )
    dim_customer_rows = int(
        conn.execute(text("SELECT COUNT(*) FROM analytics.dim_customer")).scalar_one()
    )
    dim_product_rows = int(
        conn.execute(text("SELECT COUNT(*) FROM analytics.dim_product")).scalar_one()
    )
    fact_rows = int(
        conn.execute(text("SELECT COUNT(*) FROM analytics.fact_transaction_line")).scalar_one()
    )
    orphaned_product_fks = int(
        conn.execute(
            text(
                """
                SELECT COUNT(*)
                FROM analytics.fact_transaction_line AS f
                LEFT JOIN analytics.dim_product AS p
                    ON f.product_key = p.product_key
                WHERE p.product_key IS NULL;
                """
            )
        ).scalar_one()
    )
    orphaned_customer_fks = int(
        conn.execute(
            text(
                """
                SELECT COUNT(*)
                FROM analytics.fact_transaction_line AS f
                LEFT JOIN analytics.dim_customer AS c
                    ON f.customer_id = c.customer_id
                WHERE f.customer_id IS NOT NULL
                  AND c.customer_id IS NULL;
                """
            )
        ).scalar_one()
    )
    null_customer_id_rows = int(
        conn.execute(
            text(
                """
                SELECT COUNT(*)
                FROM analytics.fact_transaction_line
                WHERE customer_id IS NULL;
                """
            )
        ).scalar_one()
    )

    result = ETLValidationResult(
        staging_rows=staging_rows,
        dim_customer_rows=dim_customer_rows,
        dim_product_rows=dim_product_rows,
        fact_rows=fact_rows,
        orphaned_product_fks=orphaned_product_fks,
        orphaned_customer_fks=orphaned_customer_fks,
        null_customer_id_rows=null_customer_id_rows,
    )

    if not result.is_valid:
        raise RuntimeError(
            "ETL validation failed: "
            f"staging_rows={result.staging_rows}, "
            f"fact_rows={result.fact_rows}, "
            f"orphaned_product_fks={result.orphaned_product_fks}, "
            f"orphaned_customer_fks={result.orphaned_customer_fks}"
        )

    return result


def run_etl(engine: Engine) -> ETLValidationResult:
    """Execute the full staging-to-analytics ETL inside a single transaction."""
    with engine.begin() as conn:
        clear_analytical_tables(conn)
        load_dim_customer(conn)
        load_dim_product(conn)
        load_fact_transaction_line(conn)
        return validate_load(conn)


def print_summary(result: ETLValidationResult) -> None:
    """Print a clear summary of ETL row counts and validation checks."""
    print("PostgreSQL ETL completed successfully.")
    print(f"  - Staging rows (source):       {result.staging_rows:,}")
    print(f"  - dim_customer rows loaded:    {result.dim_customer_rows:,}")
    print(f"  - dim_product rows loaded:     {result.dim_product_rows:,}")
    print(f"  - fact_transaction_line rows:  {result.fact_rows:,}")
    print("Validation:")
    print(f"  - Row count matches staging:   {result.fact_rows == result.staging_rows}")
    print(f"  - Orphaned product_key FKs:    {result.orphaned_product_fks}")
    print(f"  - Orphaned customer_id FKs:    {result.orphaned_customer_fks}")
    print(f"  - Fact rows with NULL customer:{result.null_customer_id_rows:,}")


def main() -> int:
    """CLI entry point for the staging-to-analytics PostgreSQL ETL."""
    engine: Engine | None = None
    try:
        database_url = get_database_url()
        engine = create_db_engine(database_url)
        result = run_etl(engine)
    except (ValueError, RuntimeError, SQLAlchemyError) as exc:
        print(f"ETL Error (transaction rolled back): {exc}", file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()

    print_summary(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
