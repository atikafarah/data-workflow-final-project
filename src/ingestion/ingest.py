
import hashlib
import json
import logging
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd


# Lokasi direktori project
PROJECT_DIR = Path(__file__).resolve().parents[2]

RAW_DIR = PROJECT_DIR / "data" / "raw"
BRONZE_DIR = PROJECT_DIR / "data" / "bronze"

# File yang akan diproses
DATASETS = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)


def calculate_checksum(file_path):
    """Menghitung SHA256 file sumber."""
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(8192), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def ingest_dataset(filename):
    """Membaca CSV dan menyimpannya sebagai Parquet."""

    source_path = RAW_DIR / filename

    if not source_path.exists():
        raise FileNotFoundError(
            f"File sumber tidak ditemukan: {source_path}"
        )

    logger.info("Memulai ingestion: %s", filename)

    checksum = calculate_checksum(source_path)

    df = pd.read_csv(source_path)

    if df.empty:
        raise ValueError(f"Dataset kosong: {filename}")

    output_name = source_path.stem + ".parquet"
    output_path = BRONZE_DIR / output_name
    temp_path = BRONZE_DIR / (output_name + ".tmp")

    # Simpan ke file sementara terlebih dahulu
    df.to_parquet(temp_path, index=False, engine="pyarrow")

    # Ganti file tujuan secara atomik setelah berhasil
    temp_path.replace(output_path)

    result = {
        "source_file": filename,
        "output_file": output_name,
        "row_count": len(df),
        "column_count": len(df.columns),
        "source_size_bytes": source_path.stat().st_size,
        "source_sha256": checksum,
        "ingested_at": datetime.now(timezone.utc).isoformat(),
    }

    logger.info(
        "Berhasil: %s | %s baris",
        filename,
        len(df),
    )

    return result


def run_ingestion():
    """Menjalankan ingestion seluruh dataset."""

    BRONZE_DIR.mkdir(parents=True, exist_ok=True)

    results = []

    for filename in DATASETS:
        result = ingest_dataset(filename)
        results.append(result)

    manifest = {
        "ingestion_time": datetime.now(timezone.utc).isoformat(),
        "total_datasets": len(results),
        "datasets": results,
    }

    manifest_path = BRONZE_DIR / "ingestion_manifest.json"

    manifest_path.write_text(
        json.dumps(manifest, indent=4),
        encoding="utf-8",
    )

    logger.info("Seluruh proses ingestion berhasil.")

    return manifest


if __name__ == "__main__":
    run_ingestion()
