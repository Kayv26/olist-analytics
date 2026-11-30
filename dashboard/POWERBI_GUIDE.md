# Power BI dashboard

The dashboard is a **Power BI Project (PBIP)** generated from code by [`build_pbip.py`](build_pbip.py):

| Part | Format | What's in it |
|---|---|---|
| `Olist.SemanticModel/` | TMDL | 10 tables (star schema), 5 relationships, date table, 39 DAX measures in display folders |
| `Olist.Report/` | PBIR | 4 pages, 134 visuals, custom "Olist Slate" theme |
| `data/*.parquet` | Parquet | Model tables exported by `run_pipeline.py`, loaded from GitHub at refresh |

## Open it
1. Install **Power BI Desktop** (free, Microsoft Store). It must be a version from 2024 or later.
2. Clone the repo to a **short path**, e.g. `C:\dev\olist-analytics`. Windows has a 260-character path limit, and PBIP folders are deep, so a long path makes Power BI fail silently.
3. Double-click `dashboard\Olist.pbip`.
4. Click **Refresh**. When asked how to connect to `raw.githubusercontent.com`, choose **Anonymous → Connect**.
5. In **Edit** mode, Ctrl+click the sidebar to move between pages (plain click once published).

**Check:** the Overview cards must show **R$ 15.7M** GMV, **97.9K** orders and **94.7K** customers.

## Pages
| Page | Visuals |
|---|---|
| **Overview** | 5 KPI tiles · monthly GMV area · top-10 categories (ranked colour) · orders-by-region donut · on-time gauge vs 95% target · Year / Region / State filters |
| **Retention** | Return-rate KPIs · cohort heatmap (M1–M12, colour by retention level) · average retention curve · time to 2nd order |
| **Delivery** | On-time, late and review KPIs · review score by delivery timing · monthly late rate · late rate by state (red ≥ 12%, amber ≥ 8%) |
| **Segments** | RFM KPIs · customers vs GMV share · recency-vs-spend bubbles · segment playbook table |

## Design system
- **Surfaces:** charcoal page `#18181C`, sidebar `#0F0F12`, cards `#25252B` with 12 px rounded corners
- **Accents:** teal `#2EC4B6` (primary / good), amber `#FFB547`, blue `#4D8FF7`, orange `#FF7A45`, violet `#9B7BF0`, red `#FF5C6C` (late / bad)
- **Rules:** red only means "late or bad"; each chart title takes its chart's accent colour; numbers are big and labels are short

## Change it
Edit `build_pbip.py`, run it, and reopen `Olist.pbip`:
```powershell
python dashboard/build_pbip.py
```
If you change the data, run `python run_pipeline.py`, commit `dashboard/data/` and push. The dashboard reads the Parquet files from GitHub.

## Key DAX measures
```DAX
GMV              = CALCULATE ( SUM ( fact_orders[gmv] ), fact_orders[is_valid_purchase] = TRUE () )
Late Rate        = DIVIDE ( [Late Orders], [Delivered Orders] )
Return Rate 180d = DIVIDE ( CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[eligible_180d] = TRUE (),
                       dim_customer[repeat_180d] = TRUE () ),
                   CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[eligible_180d] = TRUE () ) )
Retention %      = VAR m = SELECTEDVALUE ( cohort_retention[month_number] )
                   RETURN IF ( m >= 1 && m <= 12, DIVIDE ( SUM ( cohort_retention[active_customers] ),
                                                           SUM ( cohort_retention[cohort_customers] ) ) )
Category Revenue Top 10 = VAR r = RANKX ( ALLSELECTED ( dim_product[category] ), [Product Revenue], , DESC )
                          RETURN IF ( NOT ISBLANK ( [Product Revenue] ) && r <= 10, [Product Revenue] )
```
All 39 measures are in [`Olist.SemanticModel/definition/tables/_Measures.tmdl`](Olist.SemanticModel/definition/tables/_Measures.tmdl).
