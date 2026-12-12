
from pathlib import Path

import duckdb

PROJECT_DIR = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_DIR / "data" / "warehouse" / "olist.duckdb"

TABLES = [
    "fact_sales",
    "dim_customer",
    "dim_product",
    "dim_date",
]


def check_warehouse():
    con = duckdb.connect(str(DB_PATH), read_only=True)

    try:
        print("=== ANALYTICAL STORAGE ===")

        for table in TABLES:
            print(f"\n--- {table} ---")

            columns = con.execute(
                f"DESCRIBE {table}"
            ).fetchdf()

            print(columns[["column_name", "column_type"]].to_string(index=False))

            total = con.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"Total baris: {total}")

        print("\n=== RELASI STAR SCHEMA ===")

        relationships = [
            ("fact_sales.customer_id", "dim_customer.customer_id"),
            ("fact_sales.product_id", "dim_product.product_id"),
            ("fact_sales.date_key", "dim_date.date_key"),
        ]

        for source, target in relationships:
            print(f"{source} -> {target}")

    finally:
        con.close()


if __name__ == "__main__":
    check_warehouse()
