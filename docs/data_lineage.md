
# Data Lineage - Olist

## Sumber Data
Empat dataset CSV dari Olist:
- orders
- order_items
- customers
- products

## Alur Pengolahan

1. CSV dibaca melalui proses ingestion.
2. Data disimpan dalam format Parquet pada folder data/bronze.
3. Parquet dimuat ke tabel staging DuckDB.
4. Data divalidasi dan dipisahkan menjadi tabel validated dan quarantine.
5. Data tervalidasi dibersihkan dan digabungkan.
6. Data dimodelkan menjadi Star Schema.

## Output Akhir

- dim_customer
- dim_product
- dim_date
- fact_sales

## Penyimpanan

Database: data/warehouse/olist.duckdb
