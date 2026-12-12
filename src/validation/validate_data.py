
from pathlib import Path

import duckdb
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_DIR / "data" / "warehouse" / "olist.duckdb"

# Aturan data contract
CONTRACTS = {
    "stg_orders": {
        "name": "orders",
        "required": [
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
        ],
        "primary_key": ["order_id"],
        "date_columns": ["order_purchase_timestamp"],
        "numeric_columns": [],
    },
    "stg_order_items": {
        "name": "order_items",
        "required": [
            "order_id",
            "order_item_id",
            "product_id",
            "price",
            "freight_value",
        ],
        "primary_key": ["order_id", "order_item_id"],
        "date_columns": ["shipping_limit_date"],
        "numeric_columns": ["order_item_id", "price", "freight_value"],
    },
    "stg_customers": {
        "name": "customers",
        "required": [
            "customer_id",
            "customer_unique_id",
        ],
        "primary_key": ["customer_id"],
        "date_columns": [],
        "numeric_columns": [],
    },
    "stg_products": {
        "name": "products",
        "required": ["product_id"],
        "primary_key": ["product_id"],
        "date_columns": [],
        "numeric_columns": [
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ],
    },
}


def validate_table(con, table_name, contract):
    df = con.execute(
        f"SELECT * FROM {table_name}"
    ).fetchdf()

    reasons = [[] for _ in range(len(df))]

    # 1. Periksa kolom wajib
    for column in contract["required"]:
        missing = df[column].isna()
        for index in df.index[missing]:
            reasons[index].append(f"{column} kosong")

    # 2. Periksa duplikasi primary key
    duplicate = df.duplicated(
        subset=contract["primary_key"],
        keep="first"
    )

    for index in df.index[duplicate]:
        reasons[index].append("Duplikasi primary key")

    # 3. Konversi dan validasi kolom numerik
    for column in contract["numeric_columns"]:
        original = df[column]
        converted = pd.to_numeric(original, errors="coerce")

        invalid = original.notna() & converted.isna()

        for index in df.index[invalid]:
            reasons[index].append(
                f"{column} bukan angka yang valid"
            )

        df[column] = converted

    # 4. Periksa rentang nilai
    if "price" in df.columns:
        invalid = df["price"].notna() & (df["price"] <= 0)
        for index in df.index[invalid]:
            reasons[index].append("price harus lebih dari 0")

    if "freight_value" in df.columns:
        invalid = (
            df["freight_value"].notna()
            & (df["freight_value"] < 0)
        )
        for index in df.index[invalid]:
            reasons[index].append(
                "freight_value tidak boleh negatif"
            )

    if "order_item_id" in df.columns:
        invalid = (
            df["order_item_id"].notna()
            & (df["order_item_id"] < 1)
        )
        for index in df.index[invalid]:
            reasons[index].append(
                "order_item_id harus minimal 1"
            )

    # 5. Konversi dan validasi tanggal
    for column in contract["date_columns"]:
        if column not in df.columns:
            continue

        original = df[column]
        converted = pd.to_datetime(
            original,
            errors="coerce"
        )

        invalid = original.notna() & converted.isna()

        for index in df.index[invalid]:
            reasons[index].append(
                f"{column} memiliki format tanggal tidak valid"
            )

        df[column] = converted

    # Pisahkan data valid dan tidak valid
    invalid_mask = pd.Series(
        [bool(reason) for reason in reasons],
        index=df.index
    )

    valid_df = df.loc[~invalid_mask].copy()
    quarantine_df = df.loc[invalid_mask].copy()

    quarantine_df["rejection_reason"] = [
        "; ".join(reasons[index])
        for index in quarantine_df.index
    ]

    # Simpan hasil validasi ke DuckDB
    valid_table = f"validated_{contract['name']}"
    quarantine_table = f"quarantine_{contract['name']}"

    con.register("valid_df", valid_df)
    con.execute(
        f"CREATE OR REPLACE TABLE {valid_table} AS "
        "SELECT * FROM valid_df"
    )
    con.unregister("valid_df")

    con.register("quarantine_df", quarantine_df)
    con.execute(
        f"CREATE OR REPLACE TABLE {quarantine_table} AS "
        "SELECT * FROM quarantine_df"
    )
    con.unregister("quarantine_df")

    print(f"\nDataset: {contract['name']}")
    print(f"Total data    : {len(df)}")
    print(f"Data valid    : {len(valid_df)}")
    print(f"Data karantina: {len(quarantine_df)}")


def run_validation():
    con = duckdb.connect(str(DB_PATH))

    try:
        for table_name, contract in CONTRACTS.items():
            validate_table(con, table_name, contract)

        print("\nValidasi data selesai.")

    finally:
        con.close()


if __name__ == "__main__":
    run_validation()
