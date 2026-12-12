
from pathlib import Path

import duckdb

PROJECT_DIR = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_DIR / "data" / "warehouse" / "olist.duckdb"


def run_transformation():
    con = duckdb.connect(str(DB_PATH))

    try:
        # 1. Membersihkan dan membentuk dimensi pelanggan
        con.execute("""
            CREATE OR REPLACE TABLE dim_customer AS
            SELECT DISTINCT
                customer_id,
                customer_unique_id,
                COALESCE(customer_city, 'Unknown') AS customer_city,
                COALESCE(customer_state, 'Unknown') AS customer_state
            FROM validated_customers
        """)

        # 2. Membentuk dimensi produk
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

        # 3. Membentuk dimensi tanggal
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

        # 4. Menggabungkan data menjadi fact_sales
        con.execute("""
            CREATE OR REPLACE TABLE fact_sales AS
            SELECT
                o.order_id,
                i.order_item_id,
                c.customer_id,
                c.customer_unique_id,
                p.product_id,

                CAST(strftime(
                    CAST(o.order_purchase_timestamp AS DATE),
                    '%Y%m%d'
                ) AS INTEGER) AS date_key,

                o.order_status,
                COALESCE(p.product_category_name, 'Unknown')
                    AS product_category,

                COALESCE(c.customer_city, 'Unknown')
                    AS customer_city,

                COALESCE(c.customer_state, 'Unknown')
                    AS customer_state,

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

        print("Transformasi selesai.")

    finally:
        con.close()


if __name__ == "__main__":
    run_transformation()
