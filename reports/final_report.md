# Laporan Akhir Analisis Data E-Commerce Olist

**Sumber Data Terverifikasi**: `data/warehouse/olist.duckdb` (Star Schema: `fact_sales`, `dim_customer`, `dim_product`, `dim_date`, serta tabel `validated_orders` untuk metrik pemenuhan pengiriman).  
**Periode Observasi**: 4 September 2016 – 3 September 2018 (634 hari transaksi unik).

---

## 1. Ringkasan Eksekutif

Setelah melalui seluruh tahapan *Data Processing Workflow* (ingestion ke Parquet, validasi kontrak data, pembersihan, pemodelan Star Schema di DuckDB, dan *quality check*), dataset Olist menghasilkan **112.650 baris item terjual** dari **98.666 pesanan beritem** dan **95.420 pelanggan unik** (`customer_unique_id`).

Temuan utama dari data hasil pipeline:

- **Total Nilai Transaksi (`total_item_value`)**: **R\$ 15.843.553,24**, terdiri dari nilai produk (`price`) sebesar **R\$ 13.591.643,70** (85,79%) dan biaya ongkos kirim (`freight_value`) sebesar **R\$ 2.251.909,54** (14,21%).
- **Dominasi Pesanan Terkirim**: **97,02%** dari seluruh pesanan (`96.478` dari `99.441` di `validated_orders`) berstatus `delivered`, menyumbang **R\$ 15.419.773,75** (97,33% total nilai di `fact_sales`). Rata-rata waktu pengiriman adalah **12,50 hari** (median **10,00 hari**) dengan tingkat keterlambatan **8,11%** (`7.826` pesanan).
- **Retensi Pelanggan Rendah**: Hanya **3,05%** pelanggan (`2.913` dari `95.420`) yang melakukan pembelian ulang (`repeat_customers`). Sebanyak **96,95%** merupakan pembeli satu kali (*one-time buyers*).
- **Konsentrasi Geografis & Beban Logistik**: Negara bagian **São Paulo (`SP`)** menyumbang **37,38%** pendapatan (**R\$ 5.921.678,12**) dengan rasio ongkir terhadap harga rata-rata terendah (**26,54%**), sedangkan wilayah Utara/Timur Laut seperti `RO` (**59,42%**), `RR` (**58,90%**), dan `MA` (**54,93%**) menghadapi rasio ongkir lebih dari dua kali lipat.
- **Model Prediksi Ongkos Kirim (OLS)**: Regresi linear sederhana berbasis harga, berat (`product_weight_g`), dan volume kemasan menjelaskan **44,47% varians biaya kirim** ($R^2 = 0{,}4447$, MAE = **R\$ 6,79**, RMSE = **R\$ 11,78**), yang mengonfirmasi bahwa faktor jarak geografis/rute pengiriman juga berperan signifikan di luar dimensi fisik barang.

---

## 2. Pertanyaan Analitik

Analisis ini dirancang untuk menjawab lima pertanyaan utama berbasis Star Schema `olist.duckdb`:

1. **Tren & Distribusi Penjualan**: Bagaimana pertumbuhan volume pesanan dan pendapatan bulanan selama periode 2016–2018, serta bagaimana distribusi nilai pesanan (*Average Order Value* / AOV)?
2. **Performa Kategori Produk**: Kategori produk mana yang menjadi kontributor utama pendapatan dan volume unit terjual?
3. **Konsentrasi Geografis & Efisiensi Ongkir**: Bagaimana sebaran pendapatan antar negara bagian (`customer_state`) dan seberapa besar disparitas beban ongkos kirimnya?
4. **Segmentasi Pelanggan (RFM)**: Bagaimana profil pelanggan berdasarkan *Recency*, *Frequency*, dan *Monetary*, dan kelompok mana yang perlu diprioritaskan untuk retensi?
5. **Deteksi Anomali & Pemodelan Biaya Kirim**: Seberapa banyak transaksi ekstrem (*outlier*) pada harga maupun ongkos kirim, dan sejauh mana karakteristik fisik produk dapat memprediksi `freight_value`?

---

## 3. Ringkasan Kualitas & Keterlacakan Dataset Pipeline

Seluruh angka pada laporan ini diturunkan langsung dari tabel di `data/warehouse/olist.duckdb` setelah lulus 4 pemeriksaan kualitas pada `src/validation/check_transformed_data.py` (`PASS`):

| Tabel Warehouse | Jumlah Baris | Null pada Kolom Kunci | Keterangan |
| --- | ---: | ---: | --- |
| `fact_sales` | 112.650 | 0 | Grain per `(order_id, order_item_id)` |
| `dim_customer` | 99.441 | 0 | 95.420 `customer_unique_id` unik |
| `dim_product` | 32.951 | 0 | 610 SKU kategori `'Unknown'`; 2 SKU dimensi fisik `NULL` |
| `dim_date` | 634 | 0 | Rentang `2016-09-04` s.d. `2018-09-03` |
| `quarantine_*` | 0 | — | 0 baris ditolak oleh kontrak data |

> [!NOTE]
> Terdapat **775 pesanan** pada `validated_orders` (`99.441` total pesanan vs `98.666` pesanan di `fact_sales`) yang tidak memiliki catatan item pada `validated_order_items` (mayoritas berstatus `unavailable` dan `canceled`).

---

## 4. Analisis Eksploratif (EDA)

### 4.1 Statistik Deskriptif Harga, Ongkir, dan Nilai Pesanan

| Metrik | Rata-rata | Median | Min | Q1 (P25) | Q3 (P75) | P95 | Maks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Harga Item (`price`, BRL) | 120,65 | 74,99 | 0,85 | 39,90 | 134,90 | — | 6.735,00 |
| Ongkos Kirim Item (`freight_value`, BRL) | 19,99 | 16,26 | — | 13,08 | 21,15 | — | — |
| Total Item (`total_item_value`, BRL) | 140,64 | — | — | — | — | — | — |
| Total Nilai per Pesanan (AOV, BRL) | 160,58 | 105,29 | — | 61,98 | 176,87 | 450,53 | 13.664,08 |

- Rata-rata jumlah item per pesanan adalah **1,1417 item** (maksimum **21 item** dalam satu pesanan).
- Distribusi nilai pesanan miring ke kanan (*right-skewed*, simpangan baku **R\$ 220,47**, median **R\$ 105,29** vs rata-rata **R\$ 160,58**), menandakan sebagian kecil pesanan bernilai tinggi mengerek nilai rata-rata.

### 4.2 Distribusi Status Pesanan

| Status (`order_status`) | Pesanan (`validated_orders`) | Persentase Pesanan | Item (`fact_sales`) | Total Nilai (`fact_sales`, BRL) | Pangsa Nilai |
| --- | ---: | ---: | ---: | ---: | ---: |
| `delivered` | 96.478 | 97,02% | 110.197 | 15.419.773,75 | 97,33% |
| `shipped` | 1.107 | 1,11% | 1.185 | 177.129,34 | 1,12% |
| `canceled` | 625 | 0,63% | 542 | 105.885,72 | 0,67% |
| `unavailable` | 609 | 0,61% | 7 | 2.140,49 | 0,01% |
| `invoiced` | 314 | 0,32% | 359 | 68.988,75 | 0,44% |
| `processing` | 301 | 0,30% | 357 | 69.394,11 | 0,44% |
| `created` | 5 | 0,01% | 0 | 0,00 | 0,00% |
| `approved` | 2 | 0,00% | 3 | 241,08 | 0,00% |

### 4.3 Tren Penjualan Bulanan (2017–2018)

Penjualan tumbuh pesat sepanjang 2017 dan memuncak pada **November 2017** (periode *Black Friday*) dengan **7.451 pesanan** dan total nilai **R\$ 1.179.143,77**, lalu stabil di kisaran **R\$ 0,99 juta – R\$ 1,16 juta/bulan** pada Januari–Agustus 2018.

```mermaid
xychart-beta
    title "Tren Total Pendapatan Bulanan Jan 2017 - Agu 2018 (Ribu BRL)"
    x-axis ["17-01", "17-02", "17-03", "17-04", "17-05", "17-06", "17-07", "17-08", "17-09", "17-10", "17-11", "17-12", "18-01", "18-02", "18-03", "18-04", "18-05", "18-06", "18-07", "18-08"]
    y-axis "Total Nilai (Ribu BRL)" 0 --> 1300
    bar [137.2, 286.3, 432.0, 412.4, 586.2, 503.0, 585.0, 668.2, 720.4, 769.3, 1179.1, 863.5, 1107.3, 986.9, 1155.1, 1159.7, 1149.8, 1022.7, 1058.7, 1003.3]
    line [137.2, 286.3, 432.0, 412.4, 586.2, 503.0, 585.0, 668.2, 720.4, 769.3, 1179.1, 863.5, 1107.3, 986.9, 1155.1, 1159.7, 1149.8, 1022.7, 1058.7, 1003.3]
```

*(Catatan: Bulan parsial berada di awal/akhir dataset: `2016-09` = 3 pesanan / R\$ 354,75; `2016-10` = 308 pesanan / R\$ 56.808,84; `2016-12` = 1 pesanan / R\$ 19,62; dan `2018-09` = 1 pesanan / R\$ 166,46).*

### 4.4 Top 10 Kategori Produk Berdasarkan Pendapatan

| Peringkat | Kategori (`product_category`) | Item Terjual | Pesanan | Total Harga (BRL) | Total Ongkir (BRL) | Total Nilai (BRL) | Rata-rata Harga | Pangsa |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `beleza_saude` | 9.670 | 8.836 | 1.258.681,34 | 182.566,73 | 1.441.248,07 | 130,16 | 9,10% |
| 2 | `relogios_presentes` | 5.991 | 5.624 | 1.205.005,68 | 100.535,93 | 1.305.541,61 | 201,14 | 8,24% |
| 3 | `cama_mesa_banho` | 11.115 | 9.417 | 1.036.988,68 | 204.693,04 | 1.241.681,72 | 93,30 | 7,84% |
| 4 | `esporte_lazer` | 8.641 | 7.720 | 988.048,97 | 168.607,51 | 1.156.656,48 | 114,34 | 7,30% |
| 5 | `informatica_acessorios` | 7.827 | 6.689 | 911.954,32 | 147.318,08 | 1.059.272,40 | 116,51 | 6,69% |
| 6 | `moveis_decoracao` | 8.334 | 6.449 | 729.762,49 | 172.749,30 | 902.511,79 | 87,56 | 5,70% |
| 7 | `utilidades_domesticas` | 6.964 | 5.884 | 632.248,66 | 146.149,11 | 778.397,77 | 90,79 | 4,91% |
| 8 | `cool_stuff` | 3.796 | 3.632 | 635.290,85 | 84.039,10 | 719.329,95 | 167,36 | 4,54% |
| 9 | `automotivo` | 4.235 | 3.897 | 592.720,11 | 92.664,21 | 685.384,32 | 139,96 | 4,33% |
| 10 | `ferramentas_jardim` | 4.347 | 3.518 | 485.256,46 | 98.962,75 | 584.219,21 | 111,63 | 3,69% |

Sepuluh kategori teratas menyumbang **62,34%** dari total pendapatan platform. `beleza_saude` memimpin secara nilai transaksi, sementara `cama_mesa_banho` memimpin secara volume unit (`11.115` item).

### 4.5 Sebaran Geografis & Rasio Beban Ongkos Kirim

Tiga negara bagian di wilayah Tenggara Brasil (`SP`, `RJ`, `MG`) menyumbang **62,54%** dari total nilai transaksi:

| Negara Bagian | Pelanggan Unik | Pesanan | Total Nilai (BRL) | Pangsa Pendapatan | Rata-rata Rasio Ongkir/Harga |
| --- | ---: | ---: | ---: | ---: | ---: |
| `SP` (São Paulo) | 39.981 | 41.375 | 5.921.678,12 | 37,38% | 26,54% |
| `RJ` (Rio de Janeiro) | 12.303 | 12.762 | 2.129.681,98 | 13,44% | 32,73% |
| `MG` (Minas Gerais) | 11.178 | 11.544 | 1.856.161,49 | 11,72% | 33,04% |
| `RS` (Rio Grande do Sul) | 5.249 | 5.432 | 885.826,76 | 5,59% | 35,58% |
| `PR` (Paraná) | 4.840 | 4.998 | 800.935,44 | 5,06% | 34,50% |
| `BA` (Bahia) | 3.257 | 3.358 | 611.506,67 | 3,86% | 39,49% |
| `SC` (Santa Catarina) | 3.513 | 3.612 | 610.213,60 | 3,85% | 34,60% |
| `DF` (Distrito Federal) | 2.062 | 2.125 | 353.229,44 | 2,23% | 34,31% |
| `GO` (Goiás) | 1.942 | 2.007 | 347.706,93 | 2,19% | 35,16% |
| `ES` (Espírito Santo) | 1.956 | 2.025 | 324.801,91 | 2,05% | 35,23% |

Pada tingkat kota, tiga kota teratas adalah `sao paulo` (`15.402` pesanan, R\$ 2.170.227,12), `rio de janeiro` (`6.834` pesanan, R\$ 1.154.234,02), dan `belo horizonte` (`2.750` pesanan, R\$ 416.733,39).

---

## 5. Keluaran Analitik Utama

### 5.1 Segmentasi Pelanggan Berbasis RFM (*Recency, Frequency, Monetary*)

Dengan mengelompokkan `95.420` pelanggan unik berdasarkan tanggal referensi `2018-09-03` (`MAX(full_date)` pada `dim_date`), kuartil *Recency*, *Frequency*, dan *Monetary* menghasilkan 6 segmen pelanggan berikut:

| Segmen RFM | Jumlah Pelanggan | % Pelanggan | Rata-rata Recency (Hari) | Rata-rata Frekuensi | Rata-rata Monetary (BRL) | Total Pendapatan (BRL) | % Pendapatan |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Active One-Time** | 34.597 | 36,26% | 178,7 | 1,00 | 127,16 | 4.399.214,18 | 27,77% |
| **Dormant One-Time** | 23.250 | 24,37% | 502,0 | 1,00 | 162,01 | 3.766.823,95 | 23,78% |
| **At-Risk / Cooling** | 23.148 | 24,26% | 326,4 | 1,00 | 159,51 | 3.692.337,15 | 23,30% |
| **Recent High-Spender** | 11.512 | 12,06% | 107,3 | 1,00 | 267,61 | 3.080.731,71 | 19,44% |
| **Loyal High-Value** | 1.422 | 1,49% | 161,5 | 2,16 | 343,67 | 488.697,99 | 3,08% |
| **Repeat Buyer** | 1.491 | 1,56% | 373,6 | 2,07 | 278,84 | 415.748,26 | 2,62% |

**Insight Segmentasi**:

- Pelanggan *Loyal High-Value* (1,49% populasi) memiliki nilai belanja rata-rata **2,7x lebih tinggi** (**R\$ 343,67**) dibanding *Active One-Time* (**R\$ 127,16**).
- Segmen **Recent High-Spender** (`11.512` pelanggan, rata-rata baru berbelanja ~107 hari lalu dengan nilai rata-rata **R\$ 267,61**) menyumbang **19,44% pendapatan** dan menjadi target paling potensial untuk dikonversi menjadi pelanggan loyal sebelum memasuki fase *cooling/dormant*.

### 5.2 Deteksi Anomali & Model Prediksi Biaya Pengiriman (OLS)

Pada `112.650` item di `fact_sales`, analisis IQR ($Q_3 + 1{,}5 \times \text{IQR}$) dan evaluasi rasio ongkir menunjukkan:

- **Outlier Harga (`price` > R\$ 277,40)**: **8.427 item** (7,48%), mencerminkan penjualan kategori elektronik, jam tangan, dan furnitur bernilai tinggi (maksimum R\$ 6.735,00).
- **Outlier Ongkos Kirim (`freight_value` > R\$ 33,25)**: **11.613 item** (10,31%).
- **Anomali Beban Ongkir Tinggi (`freight_value > price`)**: Terdapat **4.124 transaksi item** di mana biaya pengiriman lebih mahal daripada harga barangnya sendiri.

Selanjutnya, pada `112.632` baris yang memiliki dimensi fisik lengkap di `dim_product`, korelasi Pearson terhadap `freight_value` adalah:
- Berat produk (`product_weight_g`): **$r = 0{,}6104$**
- Volume kemasan ($L \times H \times W$ $\text{cm}^3$): **$r = 0{,}5873$**
- Harga barang (`price`): **$r = 0{,}4143$**

Model regresi linear berganda (*Ordinary Least Squares* / OLS) untuk memprediksi `freight_value` menghasilkan persamaan:

$$\widehat{\text{freight\_value}} = 12{,}1047 + 0{,}019515 \cdot \text{price} + 0{,}001381 \cdot \text{weight\_g} + 0{,}000173 \cdot \text{volume\_cm}^3$$

- **Evaluasi Performa Model OLS**:
  - $R^2 = 0{,}4447$ (menjelaskan 44,47% varians biaya kirim)
  - $\text{RMSE} = \text{R\$ } 11{,}78$
  - $\text{MAE} = \text{R\$ } 6{,}79$

### 5.3 Query SQL Reproduksibilitas (DuckDB)

Seluruh temuan utama di atas dapat ditelusuri langsung pada `data/warehouse/olist.duckdb`, misalnya melalui query berikut:

```sql
-- Ringkasan pendapatan & performa per kategori produk
SELECT
    p.product_category,
    COUNT(*) AS items_sold,
    COUNT(DISTINCT f.order_id) AS orders,
    ROUND(SUM(f.price), 2) AS total_price,
    ROUND(SUM(f.freight_value), 2) AS total_freight,
    ROUND(SUM(f.total_item_value), 2) AS total_value
FROM fact_sales f
JOIN dim_product p ON f.product_id = p.product_id
GROUP BY p.product_category
ORDER BY total_value DESC
LIMIT 10;
```

---

## 6. Evaluasi Performa Pipeline & Pengujian

1. **Eksekusi Pipeline End-to-End (Airflow)**:
   - Run sukses penuh (`manual__2026-12-12T12:37:44.406332+00:00`) mengeksekusi 5 task (`ingestion` -> `load_to_warehouse` -> `validate_data` -> `build_star_schema` -> `quality_check`) dalam ~1 menit 45 detik total (`12:39:03Z` – `12:40:48Z`).
2. **Pengujian Otomatis & Linting**:
   - `ruff check src dags tests`: **All checks passed!**
   - `pytest -q`: **7 passed** (3 pengujian struktur & dependensi DAG di `tests/dags/test_data_pipeline_dag.py` + 4 pengujian aturan kualitas data di `tests/data_quality/test_validation.py`).
   - `check_transformed_data.py`: **4/4 SQL quality checks PASS** (`Jumlah baris fact_sales sesuai order items`, `Tidak ada duplikasi item pesanan`, `Tidak ada ID penting yang kosong`, `Tidak ada harga atau ongkir negatif`).

---

## 7. Keterbatasan & Rekomendasi

### Keterbatasan

1. **Ketidaklengkapan Fitur Logistik pada Star Schema**: `fact_sales` saat ini belum menyertakan `seller_id` maupun koordinat `zip_code_prefix` penjual/pembeli (lokasi penjual tidak di-ingest pada tahap awal), sehingga model prediksi ongkos kirim hanya mencapai $R^2 = 0{,}4447$ karena belum memperhitungkan jarak pengiriman antarkota/negara bagian.
2. **Cakupan Atribut Kualitas Produk**: Sebanyak 610 produk tidak memiliki kategori (`'Unknown'`) dan 2 produk tidak memiliki dimensi berat/ukuran.
3. **Ketiadaan Data Pembayaran & Ulasan**: Tabel pembayaran (*installments*, metode bayar) dan ulasan kepuasan pelanggan (*review_score*) belum masuk ke cakupan dataset 4 CSV saat ini, padahal keduanya penting untuk menganalisis penyebab keterlambatan berdampak pada *churn*.

### Rekomendasi

1. **Bisnis — Program Retensi pada Segmen *Recent High-Spender***: Fokuskan kampanye *voucher* pembelian kedua atau bundling kategori `beleza_saude` dan `relogios_presentes` kepada 11.512 pelanggan di segmen *Recent High-Spender* untuk mendongkrak *repeat rate* di atas 3,05%.
2. **Bisnis — Optimasi Logistik Luar Pulau/Tenggara**: Evaluasi mitra logistik atau skema subsidi ongkir bersyarat untuk wilayah dengan rasio ongkir > 45% (seperti `PE`, `PA`, `PB`, `MA`, `RO`, `RR`), serta tetapkan *minimum order threshold* untuk menghindari pesanan dengan `freight_value > price` (4.124 kasus).
3. **Teknis — Ekspansi Star Schema & Model Prediktif**: Tambahkan tabel `olist_sellers_dataset.csv` dan `olist_geolocation_dataset.csv` ke pipeline agar fitur jarak (*haversine distance*) dapat dimasukkan ke model prediksi ongkos kirim dan keterlambatan pengiriman.
