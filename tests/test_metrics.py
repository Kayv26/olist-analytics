"""Data and metric validation tests.

    python -m pytest -q

Each test guards an assumption the analysis depends on. If the data or SQL
changes and one of these breaks, the published numbers can no longer be trusted.
"""
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "olist.duckdb"


@pytest.fixture(scope="session")
def con():
    if not DB.exists():
        pytest.skip("olist.duckdb not built - run `python run_pipeline.py` first")
    c = duckdb.connect(str(DB))
    for path in sorted((ROOT / "sql").glob("[0-9][0-9]_*.sql")):
        c.execute(path.read_text(encoding="utf-8"))
    yield c
    c.close()


def one(con, sql):
    return con.execute(sql).fetchone()[0]


# --- Staging layer ------------------------------------------------------------------
def test_fct_orders_has_one_row_per_order(con):
    assert one(con, "SELECT COUNT(*) FROM fct_orders") == one(con, "SELECT COUNT(*) FROM orders")
    assert one(con, "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM fct_orders") == 0


def test_gmv_reconciles_to_order_items(con):
    diff = one(con, """SELECT ABS((SELECT SUM(gmv) FROM fct_orders)
                                - (SELECT SUM(price + freight_value) FROM order_items))""")
    assert diff < 0.01


def test_every_product_has_a_category(con):
    assert one(con, "SELECT COUNT(*) FROM stg_products WHERE category IS NULL") == 0


def test_one_review_per_order_after_dedup(con):
    assert one(con, "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM stg_reviews") == 0


def test_customer_orders_only_valid_in_window(con):
    bad = one(con, """SELECT COUNT(*) FROM fct_customer_orders c
                      JOIN fct_orders o USING (order_id)
                      WHERE NOT (o.is_valid_purchase AND o.in_window)""")
    assert bad == 0


# --- Cohorts --------------------------------------------------------------------------
def test_each_customer_has_exactly_one_cohort(con):
    assert one(con, """SELECT COUNT(*) FROM (
                         SELECT customer_unique_id FROM fct_customer_orders
                         GROUP BY 1 HAVING COUNT(DISTINCT cohort_month) > 1)""") == 0


def test_month_zero_retention_is_100_percent(con):
    assert one(con, "SELECT MIN(retention_rate) FROM rpt_cohort_retention WHERE month_number = 0") == 1.0
    assert one(con, "SELECT MAX(retention_rate) FROM rpt_cohort_retention WHERE month_number = 0") == 1.0


def test_retention_rates_are_valid_proportions(con):
    assert one(con, """SELECT COUNT(*) FROM rpt_cohort_retention
                       WHERE retention_rate < 0 OR retention_rate > 1""") == 0


def test_no_unobservable_cohort_cells(con):
    # cohort_month + k must never be after the last month of the window
    assert one(con, """SELECT COUNT(*) FROM rpt_cohort_retention, params
                       WHERE cohort_month + INTERVAL (month_number) MONTH
                             > DATE_TRUNC('month', window_end)""") == 0


def test_cohort_sizes_sum_to_customer_count(con):
    total = one(con, """SELECT SUM(cohort_customers) FROM rpt_cohort_retention
                        WHERE month_number = 0""")
    assert total == one(con, "SELECT customers FROM rpt_kpis")


# --- Repeat purchase ------------------------------------------------------------------
def test_return_rate_never_exceeds_repeat_rate(con):
    # a "return" (later day) is a subset of "2+ orders"
    assert one(con, "SELECT overall_return_rate <= overall_repeat_rate FROM rpt_repeat_summary")


def test_180d_metric_only_uses_eligible_customers(con):
    assert one(con, """SELECT COUNT(*) FROM int_customer_first_order
                       WHERE repeat_180d AND days_to_return > 180""") == 0


def test_confidence_intervals_contain_point_estimate(con):
    assert one(con, """SELECT COUNT(*) FROM rpt_repeat_by_first_experience
                       WHERE return_rate_180d < ci95_low OR return_rate_180d > ci95_high""") == 0


# --- RFM ---------------------------------------------------------------------------------
def test_rfm_one_row_per_customer(con):
    n = one(con, "SELECT COUNT(*) FROM rpt_rfm_customers")
    assert n == one(con, "SELECT COUNT(DISTINCT customer_unique_id) FROM rpt_rfm_customers")
    assert n == one(con, "SELECT customers FROM rpt_kpis")


def test_rfm_scores_in_range(con):
    assert one(con, """SELECT COUNT(*) FROM rpt_rfm_customers
                       WHERE r_score NOT BETWEEN 1 AND 5
                          OR f_score NOT BETWEEN 1 AND 3
                          OR m_score NOT BETWEEN 1 AND 5""") == 0


def test_rfm_segments_partition_customers_and_gmv(con):
    assert abs(one(con, "SELECT SUM(share_of_customers) FROM rpt_rfm_segments") - 1) < 0.001
    assert abs(one(con, "SELECT SUM(share_of_gmv) FROM rpt_rfm_segments") - 1) < 0.001


def test_tied_values_get_the_same_score(con):
    # quintile cut-offs (not NTILE) => same recency/monetary -> same score
    assert one(con, """SELECT COUNT(*) FROM (
                         SELECT recency_days FROM rpt_rfm_customers
                         GROUP BY 1 HAVING COUNT(DISTINCT r_score) > 1)""") == 0
    assert one(con, """SELECT COUNT(*) FROM (
                         SELECT monetary FROM rpt_rfm_customers
                         GROUP BY 1 HAVING COUNT(DISTINCT m_score) > 1)""") == 0


# --- Funnel & reviews -----------------------------------------------------------------
def test_funnel_is_monotonic(con):
    rows = [r[0] for r in con.execute("SELECT orders FROM rpt_funnel ORDER BY stage_no").fetchall()]
    assert rows == sorted(rows, reverse=True)


def test_review_buckets_cover_all_reviewed_deliveries(con):
    assert one(con, "SELECT SUM(orders) FROM rpt_review_by_delivery") == one(con, """
        SELECT COUNT(*) FROM fct_orders
        WHERE in_window AND is_delivered AND review_score IS NOT NULL""")
