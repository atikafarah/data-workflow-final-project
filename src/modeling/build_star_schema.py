
from pathlib import Path

import duckdb

PROJECT_DIR = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_DIR / "data" / "warehouse" / "olist.duckdb"


def build_star_schema():
    con = duckdb.connect(str(DB_PATH))

    try:
        # 1. Dimension Customer
        con.execute("""
            CREATE OR REPLACE TABLE dim_customer AS
            SELECT DISTINCT
                customer_id,
                customer_unique_id,
                COALESCE(customer_city, 'Unknown') AS customer_city,
                COALESCE(customer_state, 'Unknown') AS customer_state
            FROM validated_customers
        """)

        # 2. Dimension Product
        con.execute("""
            CREATE OR REPLACE TABLE dim_product AS
            SELECT
                product_id,
                COALESCE(product_category_name, 'Unknown')
                    AS product_category,
                product_weight_g,
                product_length_cm,
                product_height_cm,
                product_width_cm
            FROM validated_products
        """)

        # 3. Dimension Date
        con.execute("""
            CREATE OR REPLACE TABLE dim_date AS
            SELECT DISTINCT
                CAST(strftime(
                    CAST(order_purchase_timestamp AS DATE),
                    '%Y%m%d'
                ) AS INTEGER) AS date_key,
                CAST(order_purchase_timestamp AS DATE) AS full_date,
                EXTRACT(YEAR FROM order_purchase_timestamp) AS year,
                EXTRACT(MONTH FROM order_purchase_timestamp) AS month
            FROM validated_orders
        """)

        # 4. Fact Sales
        con.execute("""
            CREATE OR REPLACE TABLE fact_sales AS
            SELECT
                o.order_id,
                i.order_item_id,
                c.customer_id,
                p.product_id,

                CAST(strftime(
                    CAST(o.order_purchase_timestamp AS DATE),
                    '%Y%m%d'
                ) AS INTEGER) AS date_key,

                o.order_status,
                i.price,
                i.freight_value,
                i.price + i.freight_value AS total_item_value

            FROM validated_order_items i

            LEFT JOIN validated_orders o
                ON i.order_id = o.order_id

            LEFT JOIN validated_customers c
                ON o.customer_id = c.customer_id

            LEFT JOIN validated_products p
                ON i.product_id = p.product_id
        """)

        print("Star Schema berhasil dibangun!")

        # 5. Tampilkan hasil
        tables = [
            "dim_customer",
            "dim_product",
            "dim_date",
            "fact_sales"
        ]

        for table in tables:
            total = con.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {total} baris")

        print("\nContoh data fact_sales:")
        print(
            con.execute(
                "SELECT * FROM fact_sales LIMIT 5"
            ).df().to_string(index=False)
        )

    finally:
        con.close()


if __name__ == "__main__":
    build_star_schema()
