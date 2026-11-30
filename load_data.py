"""Load the 9 Olist CSVs from data/raw/ into a single DuckDB database (olist.duckdb).

Run from the project folder:
    python load_data.py
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
DB = ROOT / "olist.duckdb"

# CSV file name -> clean table name
TABLES = {
    "olist_customers_dataset.csv": "customers",
    "olist_geolocation_dataset.csv": "geolocation",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "payments",
    "olist_order_reviews_dataset.csv": "reviews",
    "olist_orders_dataset.csv": "orders",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "product_category_name_translation.csv": "category_translation",
}


def main() -> None:
    missing = [f for f in TABLES if not (RAW / f).exists()]
    if missing:
        raise SystemExit(
            f"Missing files in {RAW}:\n  " + "\n  ".join(missing)
            + "\nDownload the Olist dataset from Kaggle and unzip it into data/raw/."
        )

    con = duckdb.connect(str(DB))
    for csv, table in TABLES.items():
        con.execute(
            f"CREATE OR REPLACE TABLE {table} AS "
            f"SELECT * FROM read_csv_auto(?, header=true)",
            [str(RAW / csv)],
        )
        rows = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table:<22} {rows:>9,} rows")
    con.close()
    print(f"\nDone -> {DB.name}")


if __name__ == "__main__":
    main()
