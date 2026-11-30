"""Run the whole analysis end to end.

    python run_pipeline.py

Steps
1. Build olist.duckdb from data/raw/ if it does not exist (load_data.py).
2. Run every sql/NN_*.sql file in order.
3. Export every rpt_* table to outputs/<name>.csv.
4. Export Power BI model tables to dashboard/data/.
5. Draw the README charts into reports/figures/.
"""
from pathlib import Path
import time

import duckdb

import load_data

ROOT = Path(__file__).parent
DB = ROOT / "olist.duckdb"
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "outputs"
PBI_DIR = ROOT / "dashboard" / "data"

# Power BI star schema: table name -> query
POWER_BI_TABLES = {
    "fact_orders": """
        SELECT order_id, customer_unique_id, customer_state, order_status,
               purchase_date, purchase_month, n_items, product_revenue, freight, gmv,
               main_payment_type, review_score, is_valid_purchase, is_delivered,
               delivery_days, days_vs_estimate, is_on_time
        FROM fct_orders WHERE in_window
    """,
    "fact_order_items": """
        SELECT oi.order_id, oi.order_item_id, oi.product_id, oi.seller_id,
               oi.price, oi.freight_value
        FROM order_items oi JOIN fct_orders o USING (order_id)
        WHERE o.in_window
    """,
    "dim_customer": """
        SELECT r.customer_unique_id, r.customer_state, r.recency_days, r.frequency,
               r.monetary, r.r_score, r.f_score, r.m_score, r.rfm_code, r.segment,
               f.cohort_month, f.n_orders, f.eligible_180d, f.repeat_180d
        FROM rpt_rfm_customers r
        JOIN int_customer_first_order f USING (customer_unique_id)
    """,
    "dim_product": "SELECT product_id, category, product_weight_g, product_photos_qty FROM stg_products",
    "dim_seller": "SELECT seller_id, seller_city, seller_state FROM sellers",
    "dim_date": """
        SELECT d::DATE AS date, YEAR(d) AS year, MONTH(d) AS month,
               STRFTIME(d, '%Y-%m') AS year_month, STRFTIME(d, '%b') AS month_name,
               DAYOFWEEK(d) AS day_of_week, STRFTIME(d, '%a') AS day_name
        FROM range(DATE '2017-01-01', DATE '2018-09-01', INTERVAL 1 DAY) t(d)
    """,
    "cohort_retention": "SELECT * FROM rpt_cohort_retention",
    "rfm_segments": "SELECT * FROM rpt_rfm_segments",
}


def run_sql(con: duckdb.DuckDBPyConnection) -> None:
    for path in sorted(SQL_DIR.glob("[0-9][0-9]_*.sql")):
        t0 = time.perf_counter()
        con.execute(path.read_text(encoding="utf-8"))
        print(f"  ran {path.name:<32} {time.perf_counter() - t0:5.2f}s")


def export_reports(con: duckdb.DuckDBPyConnection) -> None:
    OUT_DIR.mkdir(exist_ok=True)
    tables = [r[0] for r in con.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_name LIKE 'rpt\\_%' ESCAPE '\\' ORDER BY 1").fetchall()]
    for t in tables:
        if t == "rpt_rfm_customers":      # customer-level detail goes to Power BI instead
            continue
        con.execute(f"COPY {t} TO '{(OUT_DIR / (t[4:] + '.csv')).as_posix()}' (HEADER)")
    print(f"  exported {len(tables) - 1} report tables -> outputs/")


def export_power_bi(con: duckdb.DuckDBPyConnection) -> None:
    PBI_DIR.mkdir(parents=True, exist_ok=True)
    for name, query in POWER_BI_TABLES.items():
        con.execute(f"COPY ({query}) TO '{(PBI_DIR / (name + '.csv')).as_posix()}' (HEADER)")
    print(f"  exported {len(POWER_BI_TABLES)} Power BI tables -> dashboard/data/")


def main() -> None:
    if not DB.exists():
        print("Building database ...")
        load_data.main()
    con = duckdb.connect(str(DB))
    print("Running SQL ...")
    run_sql(con)
    print("Exporting ...")
    export_reports(con)
    export_power_bi(con)
    con.close()

    import make_charts            # imported late so the pipeline runs even without matplotlib
    print("Drawing charts ...")
    make_charts.main()
    print("Done.")


if __name__ == "__main__":
    main()
