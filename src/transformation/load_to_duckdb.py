
from pathlib import Path

import duckdb

PROJECT_DIR = Path(__file__).resolve().parents[2]
BRONZE_DIR = PROJECT_DIR / "data" / "bronze"
WAREHOUSE_DIR = PROJECT_DIR / "data" / "warehouse"

DB_PATH = WAREHOUSE_DIR / "olist.duckdb"

def load_to_duckdb():
    WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(DB_PATH))

    datasets = {
        "stg_orders": "olist_orders_dataset.parquet",
        "stg_order_items": "olist_order_items_dataset.parquet",
        "stg_customers": "olist_customers_dataset.parquet",
        "stg_products": "olist_products_dataset.parquet",
    }

    for table_name, filename in datasets.items():
        parquet_path = BRONZE_DIR / filename

        if not parquet_path.exists():
            raise FileNotFoundError(
                f"File tidak ditemukan: {parquet_path}"
            )

        con.execute(f"""
            CREATE OR REPLACE TABLE {table_name} AS
            SELECT *
            FROM read_parquet('{parquet_path.as_posix()}')
        """)

        count = con.execute(
            f"SELECT COUNT(*) FROM {table_name}"
        ).fetchone()[0]

        print(f"{table_name}: {count} baris berhasil dimuat")

    con.close()
    print("Loading ke DuckDB selesai.")

if __name__ == "__main__":
    load_to_duckdb()
