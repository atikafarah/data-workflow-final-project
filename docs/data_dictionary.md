# Data Dictionary & Kontrak Data

Dokumen ini mencatat metadata sumber dataset, kontrak kualitas data, dampak pembersihan (*cleaning*), serta kamus data lengkap untuk seluruh lapisan tabel pada `data/warehouse/olist.duckdb`.

## 1. Metadata Sumber Dataset

- **Nama Dataset**: Brazilian E-Commerce Public Dataset by Olist
- **Pemilik / Penerbit**: Olist (platform marketplace Brasil)
- **Tautan Sumber**: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
- **Lisensi / Ketentuan Penggunaan**: CC BY-NC-SA 4.0 (Attribution-NonCommercial-ShareAlike 4.0 International)
- **Tanggal Akses / Unduh**: 12 Desember 2026
- **Periode Data Tercatat**: 4 September 2016 s.d. 3 September 2018 (`2016-09-04` – `2018-09-03`)
- **Unit Observasi**:
  - `orders` & `customers`: 1 baris per pesanan (`order_id`) / identitas pelanggan per pesanan (`customer_id`)
  - `order_items`: 1 baris per item produk di dalam pesanan (`order_id`, `order_item_id`)
  - `products`: 1 baris per SKU produk (`product_id`)
- **Keterbatasan Dataset**:
  1. Identitas pelanggan dan penjual dianonimkan (`customer_id`, `customer_unique_id`, `seller_id`), tanpa data demografis maupun profil biaya/margin penjual.
  2. Nilai moneter tercatat dalam mata uang Real Brasil (BRL) pada periode historis 2016–2018 dan tidak mencakup data retur aktual atau biaya akuisisi pelanggan.
  3. Sebanyak 775 pesanan pada `validated_orders` (terutama berstatus `unavailable` dan `canceled`) tidak memiliki baris item pada `validated_order_items`, sehingga tidak masuk ke `fact_sales`.
  4. Sebanyak 610 produk tidak memiliki `product_category_name`, dan 2 produk tidak memiliki dimensi fisik (`product_weight_g`, `product_length_cm`, `product_height_cm`, `product_width_cm`).

## 2. Inventaris Sumber Mentah & Bronze Layer

Data mentah (`data/raw/*.csv`) dikonversi menjadi Parquet (`data/bronze/*.parquet`) sebagaimana tercatat pada `data/bronze/ingestion_manifest.json` (`ingestion_time`: `2026-12-12T14:24:09.341602+00:00`):

| Dataset Sumber | File Output Bronze | Jumlah Baris | Jumlah Kolom | Ukuran CSV (Bytes) | SHA-256 Checksum |
| --- | --- | ---: | ---: | ---: | --- |
| `olist_orders_dataset.csv` | `olist_orders_dataset.parquet` | 99.441 | 8 | 17.654.914 | `8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf` |
| `olist_order_items_dataset.csv` | `olist_order_items_dataset.parquet` | 112.650 | 7 | 15.438.671 | `0bc4d068c4fe38cbb01bd90e8746e3c613fe7b4baef75fab7b0e329701c3e279` |
| `olist_customers_dataset.csv` | `olist_customers_dataset.parquet` | 99.441 | 5 | 9.033.957 | `983a422239e1712ded753b3bf9ecf47dc73f144d306029dcfa99e70a226883d2` |
| `olist_products_dataset.csv` | `olist_products_dataset.parquet` | 32.951 | 9 | 2.379.446 | `3e6569628a17fbc75fd206ee357b59e20364b9afa90f5b6cd5b4d624c58aa9cc` |

## 3. Kontrak Data & Hasil Validasi

Aturan kontrak data didefinisikan pada `CONTRACTS` di [validate_data.py](file:///d:/farah/proyek-akhir/final-project/src/validation/validate_data.py):

| Tabel Staging | Primary Key | Kolom Wajib (`NOT NULL`) | Aturan Tipe & Rentang Nilai | Total Baris | Valid | Karantina |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `stg_orders` | `order_id` | `order_id`, `customer_id`, `order_status`, `order_purchase_timestamp` | `order_purchase_timestamp` bertipe tanggal valid | 99.441 | 99.441 | 0 |
| `stg_order_items` | `order_id`, `order_item_id` | `order_id`, `order_item_id`, `product_id`, `price`, `freight_value` | `order_item_id >= 1`, `price > 0`, `freight_value >= 0`, `shipping_limit_date` tanggal valid | 112.650 | 112.650 | 0 |
| `stg_customers` | `customer_id` | `customer_id`, `customer_unique_id` | Tidak ada duplikasi `customer_id` | 99.441 | 99.441 | 0 |
| `stg_products` | `product_id` | `product_id` | Kolom berat & dimensi produk bertipe numerik valid jika terisi | 32.951 | 32.951 | 0 |

### Dampak Keputusan Cleaning terhadap Analisis

1. **Imputasi Kategori Produk Kosong (`Unknown`)**: Pada `stg_products`, terdapat 610 baris dengan `product_category_name` bernilai `NULL`. Pada pembentukan `dim_product`, nilai kosong diisi `'Unknown'` agar agregasi pendapatan per kategori di `fact_sales` tetap merepresentasikan 100% transaksi (tidak terbuang saat *grouping*).
2. **Penanganan Nilai Kosong Lokasi Pelanggan**: `COALESCE(customer_city, 'Unknown')` dan `COALESCE(customer_state, 'Unknown')` diterapkan pada `dim_customer`; hasil pengecekan aktual menunjukkan 0 nilai `NULL` pada kedua kolom tersebut.
3. **Preservasi Nilai `NULL` Dimensi Fisik Produk**: Sebanyak 2 SKU produk di `dim_product` memiliki nilai `NULL` pada berat dan dimensi (`product_weight_g`, `product_length_cm`, `product_height_cm`, `product_width_cm`), yang berdampak pada 18 baris item di `fact_sales` (`112.632` dari `112.650` baris memiliki data fisik lengkap). Baris tetap dipertahankan untuk keutuhan metrik finansial, dan hanya dikecualikan saat pemodelan regresi dimensi fisik.
4. **Join `validated_order_items` sebagai Basis `fact_sales`**: Karena `fact_sales` menggunakan `LEFT JOIN` dari `validated_order_items` ke `validated_orders`, 775 pesanan tanpa item tidak masuk ke tabel fakta. Metrik tingkat pesanan di laporan analitik harus dibedakan antara total pesanan pada `validated_orders` (`99.441`) dan pesanan yang memiliki item pada `fact_sales` (`98.666`).
5. **Konservasi Status Pesanan**: Seluruh status pesanan (`delivered`, `shipped`, `canceled`, `unavailable`, `invoiced`, `processing`, `approved`) tetap dipertahankan di `fact_sales` sehingga analisis dapat memisahkan GMV kotor (*all statuses*) dan pendapatan terealisasi (*delivered*).

## 4. Kamus Data Star Schema (`data/warehouse/olist.duckdb`)

### 4.1 `fact_sales` (112.650 baris, 0 nilai `NULL`)

*Grain*: 1 baris per item dalam pesanan (`order_id`, `order_item_id`).

| Kolom | Tipe Data | Null Count | Peran / Relasi | Deskripsi |
| --- | --- | ---: | --- | --- |
| `order_id` | `VARCHAR` | 0 | Composite Key | Pengenal unik pesanan |
| `order_item_id` | `BIGINT` | 0 | Composite Key | Nomor urut item di dalam satu pesanan (`>= 1`) |
| `customer_id` | `VARCHAR` | 0 | FK -> `dim_customer.customer_id` | Pengenal pelanggan pada transaksi pesanan |
| `product_id` | `VARCHAR` | 0 | FK -> `dim_product.product_id` | Pengenal SKU produk yang dibeli |
| `date_key` | `INTEGER` | 0 | FK -> `dim_date.date_key` | Kunci tanggal pembelian format `YYYYMMDD` |
| `order_status` | `VARCHAR` | 0 | Atribut | Status pesanan (`delivered`, `shipped`, `canceled`, dll.) |
| `price` | `DOUBLE` | 0 | Metrik | Harga satuan item (BRL), tervalidasi `> 0` |
| `freight_value` | `DOUBLE` | 0 | Metrik | Biaya ongkos kirim item (BRL), tervalidasi `>= 0` |
| `total_item_value` | `DOUBLE` | 0 | Metrik Turunan | Total nilai item (`price + freight_value`) dalam BRL |

### 4.2 `dim_customer` (99.441 baris, 0 nilai `NULL`)

| Kolom | Tipe Data | Null Count | Peran | Deskripsi |
| --- | --- | ---: | --- | --- |
| `customer_id` | `VARCHAR` | 0 | Primary Key | Pengenal pelanggan per pesanan (unik per order) |
| `customer_unique_id` | `VARCHAR` | 0 | Atribut | Pengenal unik individu pelanggan lintas pesanan |
| `customer_city` | `VARCHAR` | 0 | Atribut | Nama kota pelanggan (default `'Unknown'` jika kosong) |
| `customer_state` | `VARCHAR` | 0 | Atribut | Kode negara bagian Brasil 2 huruf (mis. `SP`, `RJ`, `MG`) |

### 4.3 `dim_product` (32.951 baris)

| Kolom | Tipe Data | Null Count | Peran | Deskripsi |
| --- | --- | ---: | --- | --- |
| `product_id` | `VARCHAR` | 0 | Primary Key | Pengenal unik produk |
| `product_category` | `VARCHAR` | 0 | Atribut | Kategori produk (bahasa Portugis; `'Unknown'` untuk 610 SKU) |
| `product_weight_g` | `DOUBLE` | 2 | Atribut Fisik | Berat produk dalam gram |
| `product_length_cm` | `DOUBLE` | 2 | Atribut Fisik | Panjang kemasan produk dalam sentimeter |
| `product_height_cm` | `DOUBLE` | 2 | Atribut Fisik | Tinggi kemasan produk dalam sentimeter |
| `product_width_cm` | `DOUBLE` | 2 | Atribut Fisik | Lebar kemasan produk dalam sentimeter |

### 4.4 `dim_date` (634 baris, 0 nilai `NULL`)

| Kolom | Tipe Data | Null Count | Peran | Deskripsi |
| --- | --- | ---: | --- | --- |
| `date_key` | `INTEGER` | 0 | Primary Key | Surrogate key tanggal format `YYYYMMDD` |
| `full_date` | `DATE` | 0 | Atribut | Tanggal kalender pembelian (`order_purchase_timestamp`) |
| `year` | `BIGINT` | 0 | Atribut | Tahun pembelian (2016–2018) |
| `month` | `BIGINT` | 0 | Atribut | Bulan pembelian (1–12) |

## 5. Tabel Pendukung di Warehouse (`stg_*`, `validated_*`, `quarantine_*`)

- **Staging (`stg_orders`, `stg_order_items`, `stg_customers`, `stg_products`)**: Salinan mentah hasil pemuatan Parquet. Pada `stg_orders`, nilai `NULL` terdapat pada `order_approved_at` (160), `order_delivered_carrier_date` (1.783), dan `order_delivered_customer_date` (2.965) karena sebagian pesanan belum terkirim atau dibatalkan.
- **Validated (`validated_orders`, `validated_order_items`, `validated_customers`, `validated_products`)**: Data hasil validasi dengan tipe `TIMESTAMP` pada `order_purchase_timestamp` dan `shipping_limit_date` serta tipe `DOUBLE` pada kolom metrik numerik.
- **Quarantine (`quarantine_orders`, `quarantine_order_items`, `quarantine_customers`, `quarantine_products`)**: Menampung baris yang gagal kontrak beserta kolom `rejection_reason`. Pada eksekusi dataset saat ini seluruh tabel karantina berjumlah **0 baris**.
