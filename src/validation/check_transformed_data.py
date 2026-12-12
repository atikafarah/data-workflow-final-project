
from pathlib import Path

import duckdb

PROJECT_DIR = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_DIR / "data" / "warehouse" / "olist.duckdb"


def run_quality_check():
    con = duckdb.connect(str(DB_PATH))

    checks = {
        "Jumlah baris fact_sales sesuai order items": """
            SELECT
                (SELECT COUNT(*) FROM fact_sales) =
                (SELECT COUNT(*) FROM validated_order_items)
        """,

        "Tidak ada duplikasi item pesanan": """
            SELECT COUNT(*) = 0
            FROM (
                SELECT order_id, order_item_id
                FROM fact_sales
                GROUP BY order_id, order_item_id
                HAVING COUNT(*) > 1
            )
        """,

        "Tidak ada ID penting yang kosong": """
            SELECT COUNT(*) = 0
            FROM fact_sales
            WHERE order_id IS NULL
               OR order_item_id IS NULL
               OR customer_id IS NULL
               OR product_id IS NULL
               OR date_key IS NULL
        """,

        "Tidak ada harga atau ongkir negatif": """
            SELECT COUNT(*) = 0
            FROM fact_sales
            WHERE price <= 0
               OR freight_value < 0
        """,
    }

    try:
        print("HASIL PENGUJIAN KUALITAS DATA\n")

        for description, query in checks.items():
            result = con.execute(query).fetchone()[0]
            status = "PASS" if result else "FAIL"

            print(f"{description}: {status}")

        print("\nJumlah data fact_sales:")
        print(
            con.execute(
                "SELECT COUNT(*) FROM fact_sales"
            ).fetchone()[0]
        )

        print("\nJumlah data dimensi:")
        for table in ["dim_customer", "dim_product", "dim_date"]:
            count = con.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {count}")

    finally:
        con.close()


if __name__ == "__main__":
    run_quality_check()
