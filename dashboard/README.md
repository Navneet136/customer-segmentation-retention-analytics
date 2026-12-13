# Customer Segmentation & Retention Analytics — Streamlit Dashboard

Interactive portfolio dashboard powered by **Streamlit**, **Plotly**, **SQLAlchemy**, and **PostgreSQL** (`customer_analytics`, schema `analytics`).

## Dashboard Sections

1. **Executive Overview** (`analytics.fact_transaction_line`, `is_ordinary_purchase = TRUE`)
   - KPI cards: Gross Ordinary Purchase Value, Total Customers, Total Orders, Average Order Value
   - Monthly Gross Ordinary Purchase Value trend (explicitly marking December 2011 as incomplete)
   - Top Countries by Gross Ordinary Purchase Value
2. **Customer Segmentation** (`analytics.vw_rfm_segment_summary`)
   - All 7 RFM segments totaling 4,333 qualifying merchandise customers
   - Customer count and total monetary value charts plus average recency, frequency, and monetary table
3. **Retention Analysis** (`analytics.vw_cohort_retention`)
   - Cohort retention heatmap (leaving unobserved future months blank)
   - Cohort size chart (Month 0) with December 2011 clearly labeled as partial

---

## Required Dependencies

Listed in root `requirements.txt`:
- `pandas>=2.0.0`
- `sqlalchemy>=2.0.0`
- `psycopg2-binary>=2.9.0`
- `python-dotenv>=1.0.0`
- `streamlit>=1.32.0`
- `plotly>=5.18.0`

---

## Setup & Run Instructions (Windows PowerShell)

Run these commands from the **project root** (`Customer Segmentation & Retention Analytics`):

1. **Activate the virtual environment:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install required dependencies (if not already installed):**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Verify `.env` contains `DATABASE_URL`:**
   ```env
   DATABASE_URL=postgresql+psycopg2://<user>:<password>@localhost:5432/customer_analytics
   ```

4. **Launch the Streamlit dashboard:**
   ```powershell
   streamlit run dashboard/app.py
   ```

---

## Troubleshooting PostgreSQL Connection Failures

- **`DATABASE_URL is not configured`**: Ensure `.env` exists in the project root and defines `DATABASE_URL`.
- **Connection refused / timeout**: Confirm the PostgreSQL service is running on Windows (`services.msc` or `pg_isready`) and listening on port `5432` (or your configured port).
- **Authentication failed**: Double-check the username, password, and database name (`customer_analytics`) in `.env`. If your password contains special characters (`@`, `:`, `/`, `#`), URL-encode them.
- **UndefinedTable / UndefinedView error**: Verify that `sql/01_create_staging_table.sql`, `sql/02_create_analytics_tables.sql`, `sql/04_rfm_segmentation.sql`, `sql/05_cohort_retention.sql`, and `sql/06_rfm_segment_summary.sql` have been executed against `customer_analytics` and that `src/data/load_to_postgres.py` has populated the tables.
