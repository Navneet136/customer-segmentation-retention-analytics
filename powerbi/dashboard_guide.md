# Power BI Dashboard Construction Guide

**Project:** Customer Segmentation & Retention Analytics  
**PBIX File:** `powerbi/Customer_Segmentation_Retention_Analytics.pbix`  
**Measures Reference:** `powerbi/measures.dax`

---

## 0. Model & Measure Setup (One-Time Preparation)

### A. Verify Relationships (Model View)
Open **Model View** in Power BI Desktop and confirm only these relationships are active:

| From Table (Many / Detail) | Column | To Table (One) | Column | Cardinality | Cross-Filter |
|---|---|---|---|---|---|
| `analytics fact_transaction_line` | `customer_id` | `analytics dim_customer` | `customer_id` | Many-to-One (`*:1`) | Single |
| `analytics fact_transaction_line` | `product_key` | `analytics dim_product` | `product_key` | Many-to-One (`*:1`) | Single |
| `analytics vw_customer_rfm` | `customer_id` | `analytics dim_customer` | `customer_id` | One-to-One (`1:1`) | Both or Single |

- **`analytics vw_cohort_retention` must remain disconnected** (no relationships). It is a pre-aggregated cohort summary view.
- Delete any auto-detected relationships involving `analytics vw_cohort_retention` or `invoice_date`.

### B. Create the `_Measures` Table
1. Go to **Home → Enter Data**, name the table `_Measures`, and click **Load**.
2. For each measure in `powerbi/measures.dax`, right-click `_Measures` → **New measure**, paste the DAX definition, and press **Enter**.
3. Right-click `Column1` inside `_Measures` → **Hide** so `_Measures` acts as a clean measures folder.

### C. Recommended Measure Formatting
Set these formats in the **Measure tools** ribbon:
- **Currency (`£#,##0` or `£#,##0.00`)**: `Ordinary Purchase Value`, `Average Order Value`, `Revenue by RFM Segment`, `Average Monetary Value`
- **Whole Number (`#,##0`)**: `Total Customers`, `Total Orders`, `RFM Customer Count`, `Repeat Customers`, `One-Time Customers`, `Customer Count by RFM Segment`, `Cohort Active Customers`, `Cohort Initial Size`
- **Decimal (`0.0`)**: `Average Recency (Days)`, `Average Frequency (Orders)`
- **Percentage (`0.0%`)**: `Repeat Customer Percentage`, `Cohort Retention Percentage`

### D. Important Scope & Data Caveats
1. **Ordinary Purchases vs. Merchandise-Only RFM/Cohort Scope**:
   - **Executive Overview** KPIs and sales visuals use `analytics fact_transaction_line` (`is_ordinary_purchase = TRUE`), which includes all ordinary customer purchases (including eligible non-merchandise codes) and excludes cancellations and adjustments.
   - **Customer Segmentation** (`analytics vw_customer_rfm`, 4,333 customers across 7 segments) and **Retention Analysis** (`analytics vw_cohort_retention`) are restricted to **qualifying merchandise purchases**, excluding the 16 non-merchandise/special-pricing stock codes and confirmed bulk-reversal invoices `581483` and `541431`.
2. **Ordinary Purchase Value vs. Realized Revenue**: `Ordinary Purchase Value` is gross ordinary purchase value, not realized net revenue.
3. **Partial Final Month (December 2011)**: The dataset ends on **2011-12-09**. Both the monthly trend and cohort retention visuals show lower volume/retention in December 2011 because only 9 days are observed.

---

## Page 1: Executive Overview

**Page Goal:** High-level KPIs, monthly sales trend, country performance, and top products for ordinary purchases.

### Slicers (Top Bar)
- **Slicer 1 — Date Range**
  - **Visual Type:** Slicer (Between)
  - **Field:** `'analytics fact_transaction_line'[invoice_date]`
  - **Placement:** Top-left header bar
- **Slicer 2 — Country**
  - **Visual Type:** Slicer (Dropdown, Multi-select)
  - **Field:** `'analytics fact_transaction_line'[country]`
  - **Placement:** Top-right header bar

### Visual 1.1: Executive KPI Cards
- **Title:** *(Turn off individual titles; use Category labels)*
- **Visual Type:** 4 × **Card** (or 1 **New Card** visual)
- **Placement:** Top row below slicers (4 equal-width cards)
- **Measures:** `Ordinary Purchase Value`, `Total Orders`, `Total Customers`, `Average Order Value`

### Visual 1.2: Monthly Ordinary Purchase Value & Order Volume
- **Title:** `Monthly Ordinary Purchase Value & Order Volume (Dec 2011 Partial)`
- **Visual Type:** **Line and stacked column chart**
- **Placement:** Middle-left (approx. 60% width)
- **Fields & Measures:**
  - **X-axis:** `'analytics fact_transaction_line'[invoice_date]` → Date Hierarchy (`Year`, `Month`)
  - **Column Y-axis:** `Ordinary Purchase Value`
  - **Line Y-axis:** `Total Orders`
- **Formatting:** Add subtitle: *"Note: December 2011 includes data through 2011-12-09 only."*

### Visual 1.3: Top 10 Countries by Ordinary Purchase Value
- **Title:** `Top 10 Countries by Ordinary Purchase Value`
- **Visual Type:** **Clustered bar chart**
- **Placement:** Middle-right (approx. 40% width)
- **Fields & Measures:**
  - **Y-axis:** `'analytics fact_transaction_line'[country]`
  - **X-axis:** `Ordinary Purchase Value`
  - **Tooltips:** `Total Orders`, `Total Customers`, `Average Order Value`
- **Formatting:** Visual-level Top N filter on `country`: Top 10 by `Ordinary Purchase Value`.

### Visual 1.4: Top 15 Products by Ordinary Purchase Value
- **Title:** `Top 15 Products by Ordinary Purchase Value`
- **Visual Type:** **Table**
- **Placement:** Bottom full width
- **Fields & Measures:**
  - `'analytics dim_product'[stock_code]`
  - `'analytics dim_product'[description]`
  - `Ordinary Purchase Value`
  - `Total Orders`
- **Formatting:** Sort descending by `Ordinary Purchase Value`; apply Top N filter on `stock_code` (Top 15 by `Ordinary Purchase Value`).

---

## Page 2: Customer Segmentation

**Page Goal:** Explore the 4,333 qualifying merchandise customers across the 7 RFM segments using `analytics vw_customer_rfm`.

### Slicers (Top Bar)
- **Slicer 1 — RFM Segment**
  - **Visual Type:** Slicer (Dropdown, Multi-select)
  - **Field:** `'analytics vw_customer_rfm'[segment]`
  - **Placement:** Top-left header bar
- **Slicer 2 — R / F / M Scores (Optional)**
  - **Visual Type:** 3 × Slicer (Tile / Dropdown)
  - **Fields:** `'analytics vw_customer_rfm'[r_score]`, `[f_score]`, `[m_score]`
  - **Placement:** Top-right header bar

### Visual 2.1: RFM KPI Cards
- **Visual Type:** 4 × **Card**
- **Placement:** Top row below slicers (4 equal-width cards)
- **Measures:** `RFM Customer Count`, `Average Recency (Days)`, `Average Frequency (Orders)`, `Average Monetary Value`

### Visual 2.2: Customer Count by RFM Segment
- **Title:** `Customer Count by RFM Segment`
- **Visual Type:** **Clustered bar chart**
- **Placement:** Middle-left (approx. 50% width)
- **Fields & Measures:**
  - **Y-axis:** `'analytics vw_customer_rfm'[segment]`
  - **X-axis:** `Customer Count by RFM Segment` *(uses `DISTINCTCOUNT` of `customer_id`, **never** `SUM`)*
  - **Tooltips:** `Revenue by RFM Segment`, `Average Recency (Days)`, `Average Frequency (Orders)`, `Average Monetary Value`
- **Formatting:** Turn **ON** Data labels; sort descending by `Customer Count by RFM Segment`.

### Visual 2.3: Revenue by RFM Segment
- **Title:** `Merchandise Purchase Value by RFM Segment`
- **Visual Type:** **Clustered bar chart**
- **Placement:** Middle-right (approx. 50% width)
- **Fields & Measures:**
  - **Y-axis:** `'analytics vw_customer_rfm'[segment]`
  - **X-axis:** `Revenue by RFM Segment`
  - **Tooltips:** `Customer Count by RFM Segment`, `Average Monetary Value`
- **Formatting:** Turn **ON** Data labels; sort descending by `Revenue by RFM Segment`.

### Visual 2.4: Segment Summary & Recency vs. Frequency Matrix
- **Title:** `RFM Segment Profile`
- **Visual Type:** **Table** (or **Matrix** with `r_score` on Rows, `f_score` on Columns, and `Customer Count by RFM Segment` in Values)
- **Placement:** Bottom full width
- **Fields & Measures (Table option):**
  - `'analytics vw_customer_rfm'[segment]`
  - `Customer Count by RFM Segment`
  - `Revenue by RFM Segment`
  - `Average Recency (Days)`
  - `Average Frequency (Orders)`
  - `Average Monetary Value`
- **Formatting:** Sort descending by `Revenue by RFM Segment`.

---

## Page 3: Retention Analysis

**Page Goal:** Track one-time vs. repeat buyer share and monthly cohort retention using `analytics vw_customer_rfm` and `analytics vw_cohort_retention`.

### Slicers (Top Bar)
- **Slicer 1 — Cohort Month**
  - **Visual Type:** Slicer (Dropdown, Multi-select)
  - **Field:** `'analytics vw_cohort_retention'[cohort_month]`
  - **Placement:** Top-left header bar
- **Slicer 2 — Month Offset**
  - **Visual Type:** Slicer (Between)
  - **Field:** `'analytics vw_cohort_retention'[month_number]`
  - **Placement:** Top-right header bar

### Visual 3.1: Repeat & Retention KPI Cards
- **Visual Type:** 4 × **Card**
- **Placement:** Top row below slicers (4 equal-width cards)
- **Measures:** `RFM Customer Count`, `Repeat Customers`, `One-Time Customers`, `Repeat Customer Percentage`

### Visual 3.2: One-Time vs. Repeat Customer Split
- **Title:** `One-Time vs. Repeat Customers (Merchandise Scope)`
- **Visual Type:** **Donut chart**
- **Placement:** Middle-left (approx. 30% width)
- **Values:** `One-Time Customers`, `Repeat Customers`
- **Formatting:** Display Data labels as **Category, Percent of total**.

### Visual 3.3: Monthly Cohort Retention Heatmap
- **Title:** `Monthly Cohort Retention % (Dec 2011 Partial)`
- **Visual Type:** **Matrix**
- **Placement:** Middle-right (approx. 70% width)
- **Fields & Measures:**
  - **Rows:** `'analytics vw_cohort_retention'[cohort_month]` (format as `yyyy-MM`, sort ascending)
  - **Columns:** `'analytics vw_cohort_retention'[month_number]` (sort ascending: `0, 1, 2, ...`)
  - **Values:** `Cohort Retention Percentage`
  - **Tooltips:** `Cohort Active Customers`, `Cohort Initial Size`
- **Critical Formatting Steps:**
  1. Turn **OFF** **Row subtotals** (a total across `month_number` is meaningless; `Cohort Retention Percentage` returns `BLANK()` there).
  2. Enable **Cell elements → Background color** gradient on `Cohort Retention Percentage`.
  3. Add subtitle: *"Note: December 2011 ends on 2011-12-09 (9 days observed), lowering final-diagonal retention."*

### Visual 3.4: Retention Curve by Month Offset
- **Title:** `Cohort Retention Curve by Month Offset`
- **Visual Type:** **Line chart**
- **Placement:** Bottom full width
- **Fields & Measures:**
  - **X-axis:** `'analytics vw_cohort_retention'[month_number]`
  - **Y-axis:** `Cohort Retention Percentage`
  - **Legend (optional):** `'analytics vw_cohort_retention'[cohort_month]` (or omit Legend to show the weighted average curve across selected cohorts)
- **Formatting:** Set Y-axis range from `0` to `1` (`0%` to `100%`).
