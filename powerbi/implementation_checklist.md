# Power BI Implementation Checklist

Use this checklist to assemble `powerbi/Customer_Segmentation_Retention_Analytics.pbix` from `powerbi/measures.dax` and `powerbi/dashboard_guide.md`.

## 1. Refresh & Verify Data Model
- [ ] Click **Home → Refresh** in Power BI Desktop so `analytics vw_customer_rfm` pulls the new `segment` column.
- [ ] In **Model View**, confirm only these 3 relationships exist:
  - `analytics fact_transaction_line[customer_id]` $\rightarrow$ `analytics dim_customer[customer_id]` (`*:1`)
  - `analytics fact_transaction_line[product_key]` $\rightarrow$ `analytics dim_product[product_key]` (`*:1`)
  - `analytics vw_customer_rfm[customer_id]` $\rightarrow$ `analytics dim_customer[customer_id]` (`1:1`)
- [ ] Confirm `analytics vw_cohort_retention` has **no** relationships.

## 2. Load & Format Measures
- [ ] Create a blank `_Measures` table (**Home → Enter Data**), add all measures from `powerbi/measures.dax`, and hide `Column1`.
- [ ] Format currency (`£#,##0` / `£#,##0.00`), integers (`#,##0`), decimals (`0.0`), and percentages (`0.0%`).

## 3. Build Report Pages
- [ ] **Page 1: Executive Overview** — Date & Country slicers, 4 KPI cards (`Ordinary Purchase Value`, `Total Orders`, `Total Customers`, `Average Order Value`), Monthly Combo Chart (with Dec 2011 partial-month subtitle), Top 10 Countries bar chart, Top 15 Products table.
- [ ] **Page 2: Customer Segmentation** — `segment` (and optional `r_score` / `f_score` / `m_score`) slicers, 4 RFM KPI cards, `Customer Count by RFM Segment` bar chart, `Revenue by RFM Segment` bar chart, RFM Segment Profile table.
- [ ] **Page 3: Retention Analysis** — `cohort_month` & `month_number` slicers, 4 Retention KPI cards, One-Time vs. Repeat Donut chart, Cohort Retention Matrix (Row subtotals **OFF**, background color gradient **ON**, Dec 2011 partial-month subtitle), Retention Curve line chart.

## 4. Final Visual Verification
- [ ] Confirm **Customer Count by RFM Segment** totals **4,333** and matches:
  - Hibernating: `1,354` | Champions: `891` | Needs Attention: `756` | Potential Loyalists: `473` | At Risk: `401` | Loyal Customers: `391` | New Customers: `67`
- [ ] Confirm **Total Orders** uses `DISTINCTCOUNT(invoice_no)` (not line count) and **Customer Count** uses `DISTINCTCOUNT(customer_id)` (never `SUM`).
- [ ] Save `Customer_Segmentation_Retention_Analytics.pbix`.
