# Arsitektur Sistem & Aliran Data

Dokumen ini menjelaskan rancangan arsitektur, alur pemrosesan data (*data flow*), desain keandalan, orkestrasi, pemantauan kegagalan, serta alur CI/CD pada pipeline **Olist E-Commerce Data Processing Workflow**.

## 1. Ringkasan Arsitektur

Pipeline dibangun dengan pola **Medallion-style Lakehouse / Analytical Warehouse** lokal berbasis file Parquet dan **DuckDB** (`data/warehouse/olist.duckdb`), yang diorkestrasi oleh **Apache Airflow 3.4.0**:

1. **Source / Raw Layer (`data/raw/`)**: 4 dataset CSV mentah Olist (`orders`, `order_items`, `customers`, `products`).
2. **Bronze Layer (`data/bronze/`)**: Konversi CSV ke format kolumnar **Parquet** (PyArrow) secara atomik melalui file `.tmp`, disertai perhitungan checksum SHA-256 dan pencatatan metadata di `ingestion_manifest.json`.
3. **Staging Layer (DuckDB `stg_*`)**: Pemuatan Parquet ke tabel staging di DuckDB menggunakan `CREATE OR REPLACE TABLE` agar proses bersifat *idempotent*.
4. **Validation & Quarantine Layer (DuckDB `validated_*` & `quarantine_*`)**: Penerapan *data contract* (kolom wajib, keunikan *primary key*, konversi tipe numerik & tanggal, serta aturan rentang nilai). Baris yang gagal dipisahkan ke tabel karantina beserta kolom `rejection_reason`.
5. **Analytical Star Schema Layer (DuckDB `dim_*` & `fact_sales`)**: Pemodelan dimensional menjadi **Star Schema** (`fact_sales`, `dim_customer`, `dim_product`, `dim_date`) dengan standardisasi nilai kosong (`COALESCE(..., 'Unknown')`).
6. **Quality Gate & Analytics (`check_transformed_data.py` & `check_warehouse.py`)**: Pengujian kualitas pasca-transformasi sebelum data dikonsumsi untuk analisis Sains Data.

## 2. Diagram Arsitektur & Aliran Data

```mermaid
flowchart LR
    subgraph Source["1. Raw Source (data/raw/)"]
        CSV1["olist_orders_dataset.csv<br/>(99.441 baris)"]
        CSV2["olist_order_items_dataset.csv<br/>(112.650 baris)"]
        CSV3["olist_customers_dataset.csv<br/>(99.441 baris)"]
        CSV4["olist_products_dataset.csv<br/>(32.951 baris)"]
    end

    subgraph Ingestion["2. Bronze Layer (src/ingestion/ingest.py)"]
        PARQ["Parquet Files + SHA-256<br/>(data/bronze/*.parquet)"]
        MAN["ingestion_manifest.json"]
    end

    subgraph Staging["3. DuckDB Staging (load_to_duckdb.py)"]
        STG["stg_orders<br/>stg_order_items<br/>stg_customers<br/>stg_products"]
    end

    subgraph Validation["4. Data Contract Gate (validate_data.py)"]
        VAL["validated_orders (99.441)<br/>validated_order_items (112.650)<br/>validated_customers (99.441)<br/>validated_products (32.951)"]
        QUAR["quarantine_* (0 baris)<br/>+ rejection_reason"]
    end

    subgraph Warehouse["5. Star Schema (build_star_schema.py)"]
        DIMC["dim_customer (99.441)"]
        DIMP["dim_product (32.951)"]
        DIMD["dim_date (634)"]
        FACT["fact_sales (112.650)"]
    end

    subgraph Quality["6. Quality Check & Analytics"]
        QC["check_transformed_data.py<br/>(4 SQL Assertions: PASS)"]
        ANA["check_warehouse.py &<br/>Laporan Analitik"]
    end

    CSV1 & CSV2 & CSV3 & CSV4 --> PARQ --> MAN
    PARQ --> STG
    STG --> VAL
    STG -.->|Gagal Kontrak| QUAR
    VAL --> DIMC & DIMP & DIMD & FACT
    DIMC & DIMP & DIMD --> FACT
    FACT --> QC --> ANA
```

## 3. Model Dimensional (Star Schema)

Model analitik di `data/warehouse/olist.duckdb` menggunakan **Star Schema** dengan `fact_sales` pada *grain* **per item pesanan (`order_id`, `order_item_id`)**:

```mermaid
erDiagram
    fact_sales {
        VARCHAR order_id
        BIGINT order_item_id
        VARCHAR customer_id FK
        VARCHAR product_id FK
        INTEGER date_key FK
        VARCHAR order_status
        DOUBLE price
        DOUBLE freight_value
        DOUBLE total_item_value
    }

    dim_customer {
        VARCHAR customer_id PK
        VARCHAR customer_unique_id
        VARCHAR customer_city
        VARCHAR customer_state
    }

    dim_product {
        VARCHAR product_id PK
        VARCHAR product_category
        DOUBLE product_weight_g
        DOUBLE product_length_cm
        DOUBLE product_height_cm
        DOUBLE product_width_cm
    }

    dim_date {
        INTEGER date_key PK
        DATE full_date
        BIGINT year
        BIGINT month
    }

    dim_customer ||--o{ fact_sales : "customer_id"
    dim_product ||--o{ fact_sales : "product_id"
    dim_date ||--o{ fact_sales : "date_key"
```

> [!NOTE]
> Repository ini juga memiliki modul `src/transformation/transform_data.py` yang menghasilkan varian `fact_sales` terdenormalisasi (menyertakan `customer_unique_id`, `product_category`, `customer_city`, `customer_state`), sedangkan DAG Airflow aktif (`dags/data_pipeline_dag.py`) memanggil `src/modeling/build_star_schema.py` untuk membentuk Star Schema ternormalisasi.

## 4. Orkestrasi Workflow (Apache Airflow)

Orkestrasi didefinisikan di [data_pipeline_dag.py](file:///d:/farah/proyek-akhir/final-project/dags/data_pipeline_dag.py) dengan konfigurasi berikut:

- **DAG ID**: `olist_data_pipeline`
- **Jadwal**: `0 2 * * *` (setiap hari pukul 02:00 UTC) dengan `catchup=False`
- **Dependensi Task**:
  `ingestion >> load_to_warehouse >> validate_data >> build_star_schema >> quality_check`
- **Idempotensi**:
  - `ingestion`: menulis ke file `.tmp` lalu melakukan `replace` atomik ke `.parquet`, serta menimpa `ingestion_manifest.json`.
  - `load_to_warehouse`, `validate_data`, `build_star_schema`: menggunakan `CREATE OR REPLACE TABLE` di DuckDB sehingga eksekusi ulang tidak menciptakan duplikasi baris.

## 5. Keandalan, Monitoring, dan Penanganan Kegagalan

- **Monitoring & Alerting**:
  - Setiap proses ingestion mencatat log terstruktur (jumlah baris, durasi, error) dan menghasilkan `ingestion_manifest.json` berisi ukuran file serta hash SHA-256.
  - DAG `olist_data_pipeline` memasang `on_failure_callback=notify_failure` yang mencatat error ke log Airflow dengan format:
    `PIPELINE TASK FAILED | DAG: <dag_id> | TASK: <task_id> | RUN: <run_id>`.
- **Isolasi Data Tidak Valid**:
  - Data yang melanggar kontrak pada `validate_data.py` tidak menghentikan keseluruhan pemrosesan data valid; baris bermasalah dikarantina ke `quarantine_<dataset>` dengan alasan eksplisit di `rejection_reason`.
- **Skenario Kegagalan & Pemulihan yang Tercatat**:
  - Pada log eksekusi awal Airflow (`.airflow/logs/dag_id=olist_data_pipeline/run_id=manual__2026-12-12T12:18:07.112944+00:00` dan `run_id=scheduled__2026-12-12T02:00:00+00:00`), task `ingestion` gagal karena *Execution API Server* Airflow (`http://localhost:8080/execution/`) belum terjangkau (*timed out*).
  - Setelah layanan Airflow API berjalan penuh dan DAG dipicu ulang (`run_id=manual__2026-12-12T12:37:44.406332+00:00`), seluruh 5 task (`ingestion` -> `load_to_warehouse` -> `validate_data` -> `build_star_schema` -> `quality_check`) berhasil tereksekusi dengan status `success` tanpa duplikasi data.

## 6. Alur CI/CD dan Reproducibility

Pipeline CI didefinisikan di [.github/workflows/ci.yml](file:///d:/farah/proyek-akhir/final-project/.github/workflows/ci.yml):

1. Pengembang melakukan `commit` dan `push` atau `pull_request` ke branch `main`.
2. GitHub Actions (`Data Workflow CI`) menyiapkan lingkungan Python 3.12 di `ubuntu-latest`.
3. Menginstal seluruh dependensi dari `requirements.txt`.
4. Menjalankan *linting* statis dengan `ruff check src dags tests`.
5. Menjalankan seluruh unit test, data quality test, dan DAG integrity test dengan `pytest -q`.
