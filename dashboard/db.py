"""Database connection management and read-only query helpers for Streamlit."""

from __future__ import annotations

import os
from typing import Any

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError


def get_database_url() -> str:
    """Load DATABASE_URL from Streamlit secrets or local .env/environment."""
    database_url = ""
    try:
        if "DATABASE_URL" in st.secrets:
            database_url = str(st.secrets["DATABASE_URL"]).strip()
    except Exception:
        database_url = ""

    if not database_url:
        load_dotenv()
        database_url = os.getenv("DATABASE_URL", "").strip()

    if not database_url:
        raise ValueError(
            "DATABASE_URL is not configured. Set DATABASE_URL in Streamlit secrets "
            "or in your local .env file / environment before launching the dashboard."
        )
    return database_url


@st.cache_resource(show_spinner=False)
def get_engine() -> Engine:
    """Create and cache a SQLAlchemy 2.x Engine for read-only dashboard queries."""
    database_url = get_database_url()
    return create_engine(database_url, pool_pre_ping=True, future=True)


def test_connection() -> None:
    """Verify PostgreSQL connectivity using a lightweight read-only check."""
    engine = get_engine()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise RuntimeError(
            "Unable to connect to PostgreSQL. Verify that the database service is "
            "running and DATABASE_URL in .env is valid."
        ) from exc


def run_read_only_query(
    query: str,
    params: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Execute a parameterized read-only SQL query and return a DataFrame."""
    engine = get_engine()
    try:
        with engine.connect() as conn:
            result = conn.execute(text(query), params or {})
            rows = result.fetchall()
            columns = list(result.keys())
        return pd.DataFrame(rows, columns=columns)
    except SQLAlchemyError as exc:
        raise RuntimeError(f"Database query failed: {exc.__class__.__name__}") from exc
