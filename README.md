# Olist E-commerce: Retention, Delivery & Customer Segmentation

**SQL (DuckDB) · Python · Power BI** | ~100K orders, 9 relational tables, Jan 2017 – Aug 2018

### ▶ [Open the live interactive dashboard](https://app.powerbi.com/view?r=eyJrIjoiNmY5YjExNzEtMTQ2Zi00ZjQ2LTgyZGYtOGRmNDMzNWE1OTg4IiwidCI6IjM4ZjYyOTI2LTc1NTktNGFlZi04NGFlLWNiNWUxNzI0MDZmYiJ9) (no login needed)

> **TL;DR:** Olist is an acquisition business. **97% of customers never place a second order**, and only **2.0% return within 180 days**. The biggest controllable problem isn't retention, it's **late deliveries**. Only **6.8%** of deliveries are late, but they produce **33% of all 1–2★ reviews**, and they cluster in the Northeast and in the months after the Nov 2017 peak.

![Monthly GMV](reports/figures/01_monthly_gmv.png)

---

## 1. Business questions

Olist is a Brazilian marketplace that connects small sellers to large e-commerce channels. This analysis answers four questions a growth or ops lead would ask:

1. **Do customers come back?** What are the cohort retention and repeat-purchase rates?
2. **How well do we fulfil orders?** Where do orders drop out, and how often are we late?
3. **What drives a bad customer experience?** Is it delivery? Does a bad first order stop people returning?
4. **Who are our customers?** Which segments hold the revenue, and what should we do with each?

## 2. Headline numbers (Jan 2017 – Aug 2018)

| Metric | Value |
|---|---|
| Valid orders | **97,905** |
| Customers (unique people) | **94,703** |
| GMV (items + freight) | **R$ 15.68M** |
| Average order value | **R$ 160** |
| Delivered on or before the estimated date | **93.2%** |
| Median purchase-to-delivery time | **10 days** |
| Average review score | **4.16 / 5** |
| Customers with 2+ orders | **3.0%** |
| 180-day return rate | **2.0%** |
| GMV from repeat customers | **5.7%** |

## 3. Key findings

### Finding 1: Retention is near zero, and it's structural
![Cohort retention](reports/figures/02_cohort_retention_heatmap.png)

- **Month-1 retention averages 0.48%**, and falls to about 0.2% by month 6. No cohort ever goes above 0.8% in any month.
- Only **3.0%** of customers ever place 2+ orders, and **30% of those second orders are placed the same day** as the first. Those are split checkouts or re-orders after a payment problem, not a customer coming back. Counting only purchases on a later day, the **180-day return rate is 2.0%**.
- Repeat customers account for just **5.7% of GMV**.
- The pattern is flat across cohorts, states (1.1%–2.9%) and payment types. Nothing in the data points to a segment that "works". This looks like a property of the business model: customers buy from a marketplace listing, not from an "Olist" brand.

### Finding 2: Late deliveries cause a third of all negative reviews
![Review by delivery](reports/figures/03_review_by_delivery.png)

- Orders that arrive **7+ days early average 4.31★**. Orders that arrive **8+ days late average 1.70★**.
- **62% of late orders get a 1–2★ review**, compared with 13% of all orders. Late orders are **6.8% of deliveries but 33% of all 1–2★ reviews** (3,981 of 12,228).
- Lateness is concentrated:
  - **By region:** Alagoas (21.5% late, 24.5-day average delivery), Maranhão (17.5%), Sergipe (15.4%). São Paulo averages 8.7 days.
  - **By time:** late rate rose to **14.1% in Feb 2018 and 19.0% in Mar 2018**, the months after the Nov 2017 Black Friday peak. That points to a capacity problem, not random noise.

### Finding 3: Delivery estimates are heavily padded
- The median order is **promised in 24 days and delivered in 10**, so it arrives a median of **12 days early**.
- The padding hides the regional problem: the same blanket buffer is far too generous for São Paulo and still not enough for the Northeast.

### Finding 4: A late first order reduces the chance of returning, but only slightly
![Return rate by first delivery](reports/figures/04_return_rate_by_first_delivery.png)

- Customers whose first order arrived late returned within 180 days at **1.58%**, vs **2.03%** for on-time first orders. That is a **22% relative drop** (two-proportion z-test: z = 1.93, **p = 0.053**).
- The direction is consistent, but the effect is borderline significant and small in absolute terms. **Fixing delivery should be justified by reviews (Finding 2), not by retention.** This is correlation, not proof of cause.

### Finding 5: Most revenue comes from one-time, high-value buyers
![RFM segments](reports/figures/05_rfm_segments.png)

| Segment | Customers | Share of GMV | Recommended action |
|---|---|---|---|
| New high-value | 15.5% | 28.4% | 2nd-order nudge within 30 days |
| Lost big spenders | 14.6% | 27.3% | One reactivation attempt, then suppress |
| Big spenders cooling | 7.5% | 12.6% | Voucher on their previous category |
| Champions + Loyal + Repeaters at risk | 3.0% | 5.7% | Reward and protect |
| Low-value one-timers (3 segments) | 59.4% | 26.1% | Low-cost CRM only, or suppress from paid retargeting |

The two one-time, high-value segments hold **56% of GMV**. The classic "Champions" segment is only 1.3% of customers.

### Fulfilment funnel
![Funnel](reports/figures/06_fulfilment_funnel.png)

97.1% of placed orders are delivered. The biggest drop-off isn't cancellation, it's **lateness**: 6.8% of delivered orders miss the promised date.

## 4. Recommendations

| # | Recommendation | Why | Expected impact (rough sizing) |
|---|---|---|---|
| 1 | **Fix carrier capacity in the Northeast and plan for the post-peak months** | Late orders drive 33% of 1–2★ reviews. Lateness is regional (AL, MA, SE, PI, CE, BA) and seasonal (Feb–Mar). | Halving the late rate removes **~1,600 negative reviews per year**, which protects seller ratings and listing conversion. |
| 2 | **Set delivery estimates by region instead of one blanket buffer** | SP orders arrive ~12 days early; the Northeast is still late. | Shorter promises in the Southeast can lift checkout conversion. **Validate with an A/B test** before rollout. |
| 3 | **Measure growth on first-order economics (CAC vs. first-order margin), not LTV** | 97% of customers buy once, so LTV ≈ first order. | Stops over-spending on acquisition based on retention that never happens. |
| 4 | **Run a 30-day second-order campaign for "New high-value", with a holdout group** | It's the largest GMV segment, and returns happen early: 30% within 30 days, 55% within 90 (median 74 days). | +1 pp return rate on ~78K new customers per year ≈ **780 orders ≈ R$125K GMV per year (~1% of GMV)**. Worth testing, but not a growth strategy on its own. |
| 5 | **Track the 180-day return rate as a standing KPI** (not "repeat rate") | Same-day re-orders inflate the naive repeat rate by about 40%. | Makes the retention number honest and easy to compare over time. |

## 5. Method

### Data model
```mermaid
erDiagram
    customers ||--o{ orders : "customer_id (1 per order)"
    orders ||--|{ order_items : contains
    orders ||--o{ payments : "paid by"
    orders ||--o{ reviews : receives
    order_items }o--|| products : is
    order_items }o--|| sellers : "sold by"
    products }o--|| category_translation : "category"
```

### Metric definitions (all in `sql/00_staging.sql`)
| Term | Definition |
|---|---|
| Customer | `customer_unique_id`. `customer_id` is issued **per order**; using it would make every customer look like a one-time buyer. |
| Valid purchase | An order with ≥1 item and status not in (`canceled`, `unavailable`). |
| GMV | Σ(item price + freight) from `order_items`. Reconciles to the cent (tested). |
| Analysis window | 2017-01-01 to 2018-08-31. Months outside it have fewer than 400 orders. |
| Return | A valid purchase on a **later calendar day** than the customer's first purchase. |
| 180-day return rate | Returned within 180 days. Only customers whose first order was ≥180 days before the end of the data count, so every customer has the same observation time. |
| On-time | Delivered date ≤ estimated delivery date. |

### Analytical choices worth defending
- **Right-censoring in cohorts.** A cohort cell is only shown if that month is fully observed. Unobserved cells are left blank, not shown as 0%.
- **RFM with quintile cut-offs, not `NTILE`.** `NTILE` puts customers with identical values into different buckets. Frequency isn't quintiled at all, because 97% of customers have exactly 1 order. It's scored by rule instead (1 / 2 / 3+ orders).
- **Confidence intervals.** Group comparisons use 95% Wilson intervals (a SQL macro), and the key comparison has a significance test.
- **Duplicate reviews.** 547 orders have more than one review. The latest one is kept.

### Data quality log
Full log: [`outputs/data_quality.csv`](outputs/data_quality.csv). Highlights:
- 3,345 `customer_id`s are repeat orders by the same 96,096 people
- 775 orders have no items (canceled or unavailable)
- 610 products have no category
- 2 categories had no English name (translated manually)
- 8 orders are marked "delivered" but have no delivery date

## 6. Limitations
- **No cost, margin or marketing data**, so CAC, contribution margin and true LTV can't be computed. Impact sizes are GMV-based and approximate.
- **Observational data.** The delivery → retention link is correlational. Recommendations 2 and 4 should be A/B tested.
- **20 months of data.** Long-term retention (12+ months) is only observable for the earliest, smallest cohorts.
- `customer_unique_id` may still split one person across accounts, so repeat rates are a lower bound.

## 7. Reproduce it
```bash
pip install -r requirements.txt
python download_data.py      # Kaggle -> data/raw/ (no login needed)
python run_pipeline.py       # builds DB, runs SQL, exports CSVs, draws charts (~3s)
python -m pytest -q          # 19 data & metric validation tests
```

### Project structure
```
├── sql/
│   ├── 00_staging.sql             clean layer, metric definitions, CI macros
│   ├── 01_data_quality.sql        12 documented data checks
│   ├── 02_funnel_delivery.sql     KPIs, monthly trend, funnel, delivery by state
│   ├── 03_cohort_retention.sql    cohorts with right-censoring
│   ├── 04_repeat_purchase.sql     return rate, drivers, CIs, time to 2nd order
│   ├── 05_rfm.sql                 RFM scores + rule-based segments + actions
│   └── 06_reviews_categories.sql  reviews vs. delivery, category performance
├── outputs/                       every report table as CSV
├── reports/figures/               charts used in this README
├── dashboard/                     Power BI project (generated by build_pbip.py) + Parquet model data
├── tests/test_metrics.py          19 validation tests
├── download_data.py · load_data.py · run_pipeline.py · make_charts.py
```

## 8. Power BI dashboard
**[▶ Live dashboard](https://app.powerbi.com/view?r=eyJrIjoiNmY5YjExNzEtMTQ2Zi00ZjQ2LTgyZGYtOGRmNDMzNWE1OTg4IiwidCI6IjM4ZjYyOTI2LTc1NTktNGFlZi04NGFlLWNiNWUxNzI0MDZmYiJ9)**: published with Power BI "Publish to web". Click the sidebar to switch pages; the filters work.

A 4-page interactive report, **built entirely as code**: [`dashboard/build_pbip.py`](dashboard/build_pbip.py) generates the Power BI Project (TMDL semantic model + PBIR report). That gives 10 tables, 5 relationships, 39 DAX measures, a custom theme and 134 visuals, all version-controlled and reproducible. Data loads straight from this repo's Parquet files, so it opens and refreshes on any machine. How to open it: [`dashboard/POWERBI_GUIDE.md`](dashboard/POWERBI_GUIDE.md).

![Executive overview](reports/figures/dashboard_1_overview.jpg)
![Customer retention](reports/figures/dashboard_2_retention.jpg)
![Delivery experience](reports/figures/dashboard_3_delivery.jpg)
![Customer segments](reports/figures/dashboard_4_segments.jpg)

---
*Data: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0).*
