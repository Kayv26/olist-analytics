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

# Power BI star schema: table name -> query (written as Parquet to dashboard/data/)
STATES = [  # code, name, region
    ("AC", "Acre", "North"), ("AL", "Alagoas", "Northeast"), ("AP", "Amapá", "North"),
    ("AM", "Amazonas", "North"), ("BA", "Bahia", "Northeast"), ("CE", "Ceará", "Northeast"),
    ("DF", "Distrito Federal", "Center-West"), ("ES", "Espírito Santo", "Southeast"),
    ("GO", "Goiás", "Center-West"), ("MA", "Maranhão", "Northeast"), ("MT", "Mato Grosso", "Center-West"),
    ("MS", "Mato Grosso do Sul", "Center-West"), ("MG", "Minas Gerais", "Southeast"), ("PA", "Pará", "North"),
    ("PB", "Paraíba", "Northeast"), ("PR", "Paraná", "South"), ("PE", "Pernambuco", "Northeast"),
    ("PI", "Piauí", "Northeast"), ("RJ", "Rio de Janeiro", "Southeast"),
    ("RN", "Rio Grande do Norte", "Northeast"), ("RS", "Rio Grande do Sul", "South"),
    ("RO", "Rondônia", "North"), ("RR", "Roraima", "North"), ("SC", "Santa Catarina", "South"),
    ("SP", "São Paulo", "Southeast"), ("SE", "Sergipe", "Northeast"), ("TO", "Tocantins", "North"),
]
_STATE_VALUES = ", ".join(f"('{c}', '{n}', '{r}')" for c, n, r in STATES)

SEGMENT_ORDER = """CASE segment WHEN 'Champions' THEN 1 WHEN 'Loyal' THEN 2 WHEN 'Repeaters at risk' THEN 3
    WHEN 'New high-value' THEN 4 WHEN 'Big spenders cooling' THEN 5 WHEN 'Lost big spenders' THEN 6
    WHEN 'New low-value' THEN 7 WHEN 'One-timers cooling' THEN 8 ELSE 9 END"""

POWER_BI_TABLES = {
    "fact_orders": """
        SELECT order_id, customer_unique_id, customer_state, order_status,
               purchase_date, ROUND(gmv, 2) AS gmv, ROUND(product_revenue, 2) AS product_revenue,
               ROUND(freight, 2) AS freight, review_score,
               is_valid_purchase, is_delivered, is_on_time, delivery_days, days_vs_estimate,
               CASE WHEN days_vs_estimate IS NULL THEN NULL
                    WHEN days_vs_estimate <= -7 THEN '7+ days early'
                    WHEN days_vs_estimate <=  0 THEN '0-6 days early'
                    WHEN days_vs_estimate <=  3 THEN '1-3 days late'
                    WHEN days_vs_estimate <=  7 THEN '4-7 days late'
                    ELSE '8+ days late' END                       AS delivery_bucket,
               CASE WHEN days_vs_estimate IS NULL THEN NULL
                    WHEN days_vs_estimate <= -7 THEN 1 WHEN days_vs_estimate <= 0 THEN 2
                    WHEN days_vs_estimate <= 3 THEN 3 WHEN days_vs_estimate <= 7 THEN 4
                    ELSE 5 END                                    AS delivery_bucket_order
        FROM fct_orders WHERE in_window
    """,
    "fact_order_items": """
        SELECT oi.order_id, oi.product_id, oi.price, oi.freight_value
        FROM order_items oi JOIN fct_orders o USING (order_id)
        WHERE o.in_window
    """,
    "dim_customer": f"""
        SELECT r.customer_unique_id, r.recency_days, r.frequency, r.monetary,
               r.r_score, r.f_score, r.m_score, r.segment, {SEGMENT_ORDER.replace('segment', 'r.segment', 1)} AS segment_order,
               f.cohort_month, f.n_orders, f.eligible_180d, f.repeat_180d,
               f.return_purchased_at IS NOT NULL AS returned_ever
        FROM rpt_rfm_customers r
        JOIN int_customer_first_order f USING (customer_unique_id)
    """,
    "dim_product": "SELECT product_id, REPLACE(category, '_', ' ') AS category FROM stg_products",
    "dim_state": f"""
        SELECT code AS state, name AS state_name, region, code || ' · ' || name AS state_label
        FROM (VALUES {_STATE_VALUES}) t(code, name, region)
    """,
    "dim_date": """
        SELECT d::DATE AS date, YEAR(d) AS year, MONTH(d) AS month,
               DATE_TRUNC('month', d)::DATE AS month_start,
               STRFTIME(d, '%b %Y') AS month_label,
               YEAR(d) * 100 + MONTH(d) AS month_sort
        FROM range(DATE '2017-01-01', DATE '2018-09-01', INTERVAL 1 DAY) t(d)
    """,
    "cohort_retention": """
        SELECT cohort_month,
               STRFTIME(cohort_month, '%b %Y') || '  ·  n=' || FORMAT('{:,}', cohort_customers) AS cohort_label,
               YEAR(cohort_month) * 100 + MONTH(cohort_month) AS cohort_sort,
               cohort_customers, month_number, 'M' || month_number AS month_label,
               active_customers, retention_rate
        FROM rpt_cohort_retention
    """,
    "rfm_segments": f"SELECT *, {SEGMENT_ORDER} AS segment_order FROM rpt_rfm_segments",
    "time_to_second_order": """
        SELECT SUBSTR(bucket, 4) AS bucket, CAST(SUBSTR(bucket, 1, 1) AS INT) AS bucket_order,
               repeat_customers, share
        FROM rpt_time_to_second_order
    """,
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
    for old in PBI_DIR.glob("*.csv"):
        old.unlink()
    for name, query in POWER_BI_TABLES.items():
        target = (PBI_DIR / (name + ".parquet")).as_posix()
        con.execute(f"COPY ({query}) TO '{target}' (FORMAT PARQUET, COMPRESSION ZSTD)")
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
