# Olist E-Commerce End-to-End Data Processing Workflow

Pipeline pemrosesan data *end-to-end* untuk mengolah dataset publik e-commerce Brasil (**Olist**) dari file CSV mentah menjadi *analytical data warehouse* berbasis **DuckDB** dengan model **Star Schema**, diorkestrasi menggunakan **Apache Airflow**, serta dilengkapi validasi kontrak data, karantina otomatis, pengujian kualitas, dan pipeline CI berbasis **GitHub Actions**.

---

## 1. Latar Belakang & Rumusan Masalah

Pertumbuhan transaksi e-commerce menghasilkan data pesanan, item produk, pelanggan, dan katalog produk yang saling terpisah. Sebelum digunakan untuk analitik bisnis maupun pemodelan Sains Data, data mentah harus melalui proses *ingestion* yang *idempotent*, validasi skema dan rentang nilai, pembersihan, serta pemodelan dimensional agar konsisten dan mudah ditelusuri.

Proyek ini menjawab pertanyaan bisnis utama berikut pada data hasil pipeline:
1. Bagaimana tren pertumbuhan penjualan bulanan, distribusi nilai pesanan (*AOV*), dan performa kategori produk?
2. Bagaimana konsentrasi geografis pendapatan serta disparitas rasio ongkos kirim antar negara bagian?
3. Bagaimana segmentasi pelanggan berdasarkan **RFM** (*Recency, Frequency, Monetary*) dan potensi retensinya?
4. Seberapa banyak anomali harga/ongkos kirim dan sejauh mana dimensi fisik produk dapat memprediksi `freight_value`?

---

## 2. Dataset & Dokumentasi Sumber

- **Nama Dataset**: Brazilian E-Commerce Public Dataset by Olist
- **Pemilik / Penerbit**: Olist
- **Tautan Sumber**: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
- **Lisensi**: CC BY-NC-SA 4.0
- **Tanggal Akses / Unduh**: 12 Desember 2026
- **Periode Data**: 4 September 2016 – 3 September 2018
- **Unit Observasi**: Pesanan (`order_id`), item pesanan (`order_id`, `order_item_id`), pelanggan (`customer_id`), dan SKU produk (`product_id`)
- **Keterbatasan**: Identitas pelanggan/penjual dianonimkan; 775 pesanan pada `orders` tidak memiliki item di `order_items`; 610 produk belum memiliki kategori; serta tabel pembayaran dan ulasan tidak termasuk dalam 4 tabel yang diproses.

Dataset mentah yang digunakan (`data/raw/`):
- `olist_orders_dataset.csv` — 99.441 baris, 8 kolom
- `olist_order_items_dataset.csv` — 112.650 baris, 7 kolom
- `olist_customers_dataset.csv` — 99.441 baris, 5 kolom
- `olist_products_dataset.csv` — 32.951 baris, 9 kolom

Detail skema, kontrak data, dan dampak *cleaning* tersedia pada [docs/data_dictionary.md](docs/data_dictionary.md).

---

## 3. Arsitektur & Alur Data

```text
CSV Raw (data/raw/)
   │  [src/ingestion/ingest.py]
   ▼
Bronze Parquet + SHA-256 Manifest (data/bronze/)
   │  [src/transformation/load_to_duckdb.py]
   ▼
DuckDB Staging: stg_* (data/warehouse/olist.duckdb)
   │  [src/validation/validate_data.py]
   ├──► Validated Tables: validated_*
   └──► Quarantine Tables: quarantine_* (+ rejection_reason)
   │  [src/modeling/build_star_schema.py]
   ▼
Star Schema: fact_sales, dim_customer, dim_product, dim_date
   │  [src/validation/check_transformed_data.py]
   ▼
SQL Quality Gate & Analisis Sains Data (reports/final_report.md)
```

Dokumentasi lengkap arsitektur, diagram Mermaid, dan *data lineage* dapat dilihat di:
- [docs/architecture.md](docs/architecture.md)
- [docs/data_lineage.md](docs/data_lineage.md)
- [docs/data_dictionary.md](docs/data_dictionary.md)

---

## 4. Teknologi yang Digunakan

- **Bahasa & Runtime**: Python 3.12
- **Data Processing & Storage**: Pandas 3.1.2, PyArrow 26.0.1 (Parquet), DuckDB 2.0.1
- **Orkestrasi Workflow**: Apache Airflow 3.4.0 (`olist_data_pipeline`)
- **Testing & Code Quality**: Pytest 9.2.0, Ruff 0.17.7
- **CI/CD**: GitHub Actions (`.github/workflows/ci.yml`)

---

## 5. Struktur Repository

```text
final-project/
├── .github/workflows/ci.yml           # Pipeline CI (Ruff + Pytest)
├── dags/data_pipeline_dag.py          # DAG Airflow (olist_data_pipeline)
├── data/
│   ├── raw/                           # 4 file CSV sumber Olist
│   ├── bronze/                        # File Parquet + ingestion_manifest.json
│   └── warehouse/olist.duckdb         # Analytical storage DuckDB
├── docs/
│   ├── architecture.md                # Arsitektur sistem & alur CI/CD
│   ├── data_dictionary.md             # Metadata, kontrak data, kamus tabel
│   └── data_lineage.md                # Ringkasan lineage data
├── reports/
│   └── final_report.md                # Laporan akhir & hasil analitik
├── src/
│   ├── ingestion/ingest.py            # CSV -> Parquet atomik + SHA-256
│   ├── transformation/
│   │   ├── load_to_duckdb.py          # Parquet -> DuckDB staging
│   │   └── transform_data.py          # Alternatif transformasi Star Schema
│   ├── validation/
│   │   ├── validate_data.py           # Validasi kontrak & karantina
│   │   └── check_transformed_data.py  # Quality check pasca-modeling
│   ├── modeling/build_star_schema.py  # Pembentukan fact_sales & dimensi
│   └── analytics/check_warehouse.py   # Inspeksi skema & relasi warehouse
├── tests/
│   ├── dags/test_data_pipeline_dag.py # Pengujian DAG & dependensi task
│   └── data_quality/test_validation.py# Unit test aturan kualitas data
├── .env.example
└── requirements.txt
```

---

## 6. Cara Instalasi

1. **Clone repository dan masuk ke folder proyek**:
   ```bash
   cd final-project
   ```

2. **Buat dan aktifkan virtual environment (Python 3.12)**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Instal seluruh dependensi**:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Siapkan konfigurasi environment** (opsional jika menggunakan variabel environment khusus):
   ```bash
   cp .env.example .env
   ```

---

## 7. Cara Menjalankan Pipeline

### A. Eksekusi Manual per Modul (Tanpa Airflow)

Jalankan tahapan secara berurutan dari root `final-project/`:

```bash
python -m src.ingestion.ingest
python -m src.transformation.load_to_duckdb
python -m src.validation.validate_data
python -m src.modeling.build_star_schema
python -m src.validation.check_transformed_data
python -m src.analytics.check_warehouse
```

Seluruh tahap bersifat *idempotent* (penulisan Parquet secara atomik via `.tmp` dan `CREATE OR REPLACE TABLE` di DuckDB), sehingga aman dijalankan ulang tanpa duplikasi data.

### B. Eksekusi Terorkestrasi dengan Apache Airflow (Manual & Terjadwal)

DAG `olist_data_pipeline` didefinisikan di `dags/data_pipeline_dag.py` dengan jadwal otomatis harian pukul `02:00 UTC` (`schedule="0 2 * * *"`, `catchup=False`) dan urutan task:

`ingestion >> load_to_warehouse >> validate_data >> build_star_schema >> quality_check`

1. Set `AIRFLOW_HOME` ke direktori `.airflow` lokal proyek dan jalankan layanan Airflow:
   ```bash
   export AIRFLOW_HOME="$(pwd)/.airflow"
   airflow standalone
   ```
2. **Trigger manual** melalui UI Airflow (`http://localhost:8080`) atau CLI:
   ```bash
   airflow dags trigger olist_data_pipeline
   ```
3. **Eksekusi terjadwal** berjalan otomatis sesuai ekspresi cron `0 2 * * *` ketika scheduler aktif dan DAG dalam status *unpaused*.

---

## 8. Pengujian, Monitoring Kegagalan, dan CI/CD

### Linting & Automated Tests

```bash
ruff check src dags tests
pytest -q
```

Status pengujian terbaru pada proyek ini:
- `ruff check src dags tests`: **All checks passed!**
- `pytest -q`: **7 passed** (3 pengujian DAG di `tests/dags/test_data_pipeline_dag.py` dan 4 pengujian kualitas data di `tests/data_quality/test_validation.py`).

### Monitoring & Penanganan Kegagalan

- **Failure Callback**: `dags/data_pipeline_dag.py` menerapkan `on_failure_callback=notify_failure` yang mencatat error `PIPELINE TASK FAILED | DAG | TASK | RUN` ke log Airflow.
- **Karantina Data**: Data yang gagal memenuhi `CONTRACTS` di `src/validation/validate_data.py` dipisahkan ke `quarantine_<dataset>` dengan kolom `rejection_reason` tanpa mencemari tabel analitik.
- **Demonstrasi Pemulihan**: Pada log `.airflow/logs/dag_id=olist_data_pipeline/`, eksekusi awal (`manual__2026-12-12T12:18:07.112944+00:00`) gagal di task `ingestion` karena Execution API Server Airflow (`http://localhost:8080/execution/`) mengalami *timeout*. Setelah layanan API tersedia dan DAG dijalankan ulang (`manual__2026-12-12T12:37:44.406332+00:00`), seluruh 5 task berhasil selesai tanpa duplikasi data.

### Alur CI/CD (`.github/workflows/ci.yml`)

Setiap `push` atau `pull_request` ke branch `main` memicu workflow **Data Workflow CI** di GitHub Actions (`ubuntu-latest`, Python 3.12) untuk menginstal `requirements.txt`, menjalankan `ruff check src dags tests`, dan menjalankan `pytest -q`.

---

## 9. Ringkasan Hasil Analitik

Berdasarkan Star Schema di `data/warehouse/olist.duckdb` (`fact_sales`: 112.650 baris; `dim_customer`: 99.441; `dim_product`: 32.951; `dim_date`: 634):

- **Total Nilai Transaksi**: **R\$ 15.843.553,24** (produk R\$ 13.591.643,70 + ongkir R\$ 2.251.909,54) dari **98.666 pesanan beritem** dan **95.420 pelanggan unik**.
- **Kategori Teratas**: `beleza_saude` (R\$ 1.441.248,07 / 9,10%), `relogios_presentes` (R\$ 1.305.541,61 / 8,24%), dan `cama_mesa_banho` (R\$ 1.241.681,72 / 7,84%).
- **Konsentrasi Wilayah**: `SP` menyumbang **37,38%** pendapatan dengan rasio ongkir/harga rata-rata **26,54%**, jauh lebih rendah dibanding wilayah Utara/Timur Laut (`RO` 59,42%, `RR` 58,90%, `MA` 54,93%).
- **Segmentasi RFM**: Hanya **3,05%** pelanggan merupakan *repeat buyer*; segmen **Recent High-Spender** (12,06% pelanggan, 19,44% pendapatan) menjadi target utama program retensi.
- **Model Prediksi Ongkos Kirim (OLS)**: Regresi linear menggunakan harga, berat, dan volume produk menghasilkan $R^2 = 0{,}4447$ dan $\text{MAE} = \text{R\$ } 6{,}79$.

Pembahasan lengkap, visualisasi, SQL reproduksibilitas, keterbatasan, dan rekomendasi dapat dibaca di [reports/final_report.md](reports/final_report.md).
