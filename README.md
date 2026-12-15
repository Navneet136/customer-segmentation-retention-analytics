# Customer Segmentation & Retention Analytics

End-to-end analytics portfolio project built with **Python**, **PostgreSQL 18**, **SQL**, and **Streamlit** (+ **Plotly**) using the UCI Online Retail dataset (`541,909` raw rows).

## Project Structure

```text
├── dashboard/              # Streamlit + Plotly interactive dashboard
│   ├── app.py
│   ├── charts.py
│   ├── db.py
│   ├── queries.py
│   └── README.md
├── notebooks/              # Exploratory data analysis
│   └── 01_exploratory_data_analysis.ipynb
├── powerbi/                # Power BI reference measures & guide
├── reports/                # Data quality and cleaning summaries
├── sql/                    # PostgreSQL DDL, business queries, RFM & cohort views
│   ├── 01_create_staging_table.sql
│   ├── 02_create_analytics_tables.sql
│   ├── 03_business_analysis.sql
│   ├── 04_rfm_segmentation.sql
│   ├── 05_cohort_retention.sql
│   └── 06_rfm_segment_summary.sql
├── src/data/               # Inspection, cleaning, and PostgreSQL ETL scripts
│   ├── inspect_data.py
│   ├── clean_data.py
│   └── load_to_postgres.py
├── .env.example            # Environment variable template (DATABASE_URL)
├── .gitignore
└── requirements.txt
```

## Quick Start (Windows PowerShell)

1. **Create/activate virtual environment and install dependencies:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. **Configure environment variables:**
   Copy `.env.example` to `.env` and set `DATABASE_URL`.
3. **Run data inspection, cleaning, and PostgreSQL ETL:**
   - `python src/data/inspect_data.py`
   - `python src/data/clean_data.py`
   - Apply `sql/01_create_staging_table.sql` & `sql/02_create_analytics_tables.sql`, load staging, then run `python src/data/load_to_postgres.py`
   - Apply `sql/04_rfm_segmentation.sql`, `sql/05_cohort_retention.sql`, and `sql/06_rfm_segment_summary.sql`
4. **Launch the Streamlit dashboard:**
   ```powershell
   streamlit run dashboard/app.py
   ```
   See [dashboard/README.md](dashboard/README.md) for detailed launch and troubleshooting steps.

## Analytical Scope & Data Caveats

- **Executive Overview (`analytics.fact_transaction_line`)**: Uses `is_ordinary_purchase = TRUE` (gross ordinary purchase value, not realized net revenue; excludes cancellations and adjustments).
- **RFM & Cohort Retention (`analytics.vw_customer_rfm`, `analytics.vw_rfm_segment_summary`, `analytics.vw_cohort_retention`)**: Restricted to **qualifying merchandise purchases** (`4,333` customers across `7` segments), excluding 16 non-merchandise/special-pricing stock codes and confirmed bulk-reversal invoices `581483` and `541431`.
- **Partial Final Month (December 2011)**: The dataset ends on **2011-12-09**, so December 2011 is an incomplete month in both monthly sales trends and cohort retention.
## 🚀 Live Dashboard

Explore the interactive Customer Segmentation & Retention Analytics dashboard:

👉 [Open Live Dashboard](https://customer-segmentation-retention-analytics-jye6ppdpkqsjngqjiqbe.streamlit.app/)

