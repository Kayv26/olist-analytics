# Power BI build guide

Builds a 3-page report on the star schema that `run_pipeline.py` exports to `dashboard/data/`.
Allow 3–4 hours the first time. Save the result as `dashboard/olist_dashboard.pbix`.

---

## Step 1: Load the data
1. Run `python run_pipeline.py` so `dashboard/data/` is up to date.
2. In Power BI Desktop, go to **Home → Get data → Text/CSV** and load all 8 files:
   `fact_orders`, `fact_order_items`, `dim_customer`, `dim_product`, `dim_seller`, `dim_date`, `cohort_retention`, `rfm_segments`.
3. Open **Transform data** and check the column types:
   - `true/false` columns → **True/False**
   - `purchase_date`, `date` → **Date**
   - `purchase_month`, `cohort_month` → **Date**
   - `gmv`, `price`, `freight*`, `monetary`, `product_revenue` → **Fixed decimal number**
   - `customer_unique_id`, `order_id`, `product_id`, `seller_id` → **Text**
4. **Close & Apply**.

## Step 2: Model (Model view)

| From (many) | To (one) | Cross-filter |
|---|---|---|
| `fact_orders[purchase_date]` | `dim_date[date]` | Single |
| `fact_orders[customer_unique_id]` | `dim_customer[customer_unique_id]` | Single |
| `fact_order_items[order_id]` | `fact_orders[order_id]` | Single |
| `fact_order_items[product_id]` | `dim_product[product_id]` | Single |
| `fact_order_items[seller_id]` | `dim_seller[seller_id]` | Single |

- Right-click `dim_date` → **Mark as date table** → choose `date`.
- `cohort_retention` and `rfm_segments` are pre-aggregated and stay unrelated.
- `dim_customer` only contains customers with at least one valid purchase. Orders from customers who only ever canceled will show under "(Blank)". That's expected.
- Sort `dim_date[month_name]` by `dim_date[month]` (Column tools → Sort by column).

## Step 3: DAX measures

Create an empty table called `_Measures` (**Home → Enter data → Load**) and add these measures to it:

```DAX
Valid Orders =
CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[is_valid_purchase] = TRUE () )

GMV =
CALCULATE ( SUM ( fact_orders[gmv] ), fact_orders[is_valid_purchase] = TRUE () )

AOV =
DIVIDE ( [GMV], [Valid Orders] )

Customers =
CALCULATE (
    DISTINCTCOUNT ( fact_orders[customer_unique_id] ),
    fact_orders[is_valid_purchase] = TRUE ()
)

Delivered Orders =
CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[is_delivered] = TRUE () )

On-time Rate =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[is_on_time] = TRUE () ),
    [Delivered Orders]
)

Late Rate =
1 - [On-time Rate]

Avg Delivery Days =
CALCULATE ( AVERAGE ( fact_orders[delivery_days] ), fact_orders[is_delivered] = TRUE () )

Avg Review =
CALCULATE ( AVERAGE ( fact_orders[review_score] ), fact_orders[is_delivered] = TRUE () )

Negative Review Rate =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[review_score] <= 2, fact_orders[is_delivered] = TRUE () ),
    CALCULATE ( COUNTROWS ( fact_orders ), NOT ISBLANK ( fact_orders[review_score] ), fact_orders[is_delivered] = TRUE () )
)

GMV MoM % =
VAR Cur  = [GMV]
VAR Prev = CALCULATE ( [GMV], DATEADD ( dim_date[date], -1, MONTH ) )
RETURN DIVIDE ( Cur - Prev, Prev )

Return Rate 180d =
DIVIDE (
    CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[eligible_180d] = TRUE (), dim_customer[repeat_180d] = TRUE () ),
    CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[eligible_180d] = TRUE () )
)

Repeat Customer Share =
DIVIDE (
    CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[n_orders] >= 2 ),
    COUNTROWS ( dim_customer )
)

Retention % =
DIVIDE ( SUM ( cohort_retention[active_customers] ), SUM ( cohort_retention[cohort_customers] ) )
```

Formats: `GMV` and `AOV` → currency R$ with 0 decimals. All `Rate`, `%` and `Share` measures → percentage (1 decimal; `Retention %` and `Return Rate 180d` → 2 decimals). `Avg Review` → 2 decimals.

**Check the model:** a card with `[GMV]` and no filters must show **R$ 15,683,707**. `[Valid Orders]` must show **97,905**, and `[On-time Rate]` **93.2%**. If any of these differ, a relationship or column type is wrong.

## Step 4: Pages

Use one theme across all pages: blue `#2a78d6` as the main colour, red `#d03b3b` **only** for "late" or "bad", and a light background `#fcfcfb`. Put slicers in one row at the top of every page: **Year-Month** (`dim_date[year_month]`) and **State** (`fact_orders[customer_state]`).

### Page 1: Overview
| Visual | Fields |
|---|---|
| 5 KPI cards | GMV · Valid Orders · Customers · AOV · Avg Review |
| Line chart | X `dim_date[year_month]`, Y `[GMV]` (title: "Monthly GMV") |
| Clustered bar | Y `dim_product[category]` (Top N = 10 by `[GMV]`), X `[GMV]`. Category GMV comes through `fact_order_items`, so use `SUM(fact_order_items[price])` as a `Product Revenue` measure here. |
| Filled map or bar | `fact_orders[customer_state]` by `[Valid Orders]` |

### Page 2: Retention & Cohorts
| Visual | Fields |
|---|---|
| KPI cards | Return Rate 180d (≈ 2.0%) · Repeat Customer Share (≈ 3.0%) |
| **Matrix (cohort heatmap)** | Rows `cohort_retention[cohort_month]` (format `mmm yyyy`), Columns `cohort_retention[month_number]`, Values `[Retention %]`. Add a filter `month_number` between 1 and 12. **Conditional formatting → Background colour → Gradient** from `#f0efec` (lowest) to `#184f95` (highest). |
| Line chart | X `cohort_retention[month_number]` (1–12), Y `[Retention %]` (the average retention curve) |
| Text box | "97% of customers never place a 2nd order. Growth is acquisition-driven." |

### Page 3: Delivery & Customer Segments
| Visual | Fields |
|---|---|
| KPI cards | On-time Rate · Avg Delivery Days · Negative Review Rate |
| Bar chart | X `fact_orders[customer_state]`, Y `[Late Rate]`, sorted descending, bars in red |
| Line chart | X `dim_date[year_month]`, Y `[Late Rate]` (shows the Feb–Mar 2018 spike) |
| Column chart | Review by lateness: add a calculated column `Delivery Bucket` (below), X = bucket, Y = `[Avg Review]` |
| Table | `rfm_segments`: segment · customers · share_of_customers · share_of_gmv · avg_monetary · recommended_action |
| Donut or bar | `dim_customer[segment]` by `COUNTROWS(dim_customer)` |

Calculated column on `fact_orders`:
```DAX
Delivery Bucket =
SWITCH (
    TRUE (),
    ISBLANK ( fact_orders[days_vs_estimate] ), BLANK (),
    fact_orders[days_vs_estimate] <= -7, "1. 7+ days early",
    fact_orders[days_vs_estimate] <= 0,  "2. 0-6 days early",
    fact_orders[days_vs_estimate] <= 3,  "3. 1-3 days late",
    fact_orders[days_vs_estimate] <= 7,  "4. 4-7 days late",
    "5. 8+ days late"
)
```

## Step 5: Finish
1. Add a page navigator (**Insert → Buttons → Navigator → Page navigator**).
2. Save as `dashboard/olist_dashboard.pbix`.
3. Export a screenshot of each page to `reports/figures/dashboard_p1.png`, `_p2.png` and `_p3.png`, and add them to section 8 of the README.
4. Optional: **Publish to web** (needs a Power BI account) and put the link in the README. A live link is a big plus on a resume.
