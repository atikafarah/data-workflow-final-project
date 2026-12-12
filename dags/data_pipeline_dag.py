
import sys
from pathlib import Path
from datetime import datetime, timezone

from airflow.sdk import dag, task
import logging

logger = logging.getLogger(__name__)

# Menambahkan root project ke Python path
PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

def notify_failure(context):
    task_instance = context["task_instance"]

    logger.error(
        "PIPELINE TASK FAILED | DAG: %s | TASK: %s | RUN: %s",
        task_instance.dag_id,
        task_instance.task_id,
        context["run_id"],
    )
    
@dag(
    dag_id="olist_data_pipeline",
    description="Pipeline pengolahan data Olist menggunakan DuckDB",
    start_date=datetime(2026, 12, 12, tzinfo=timezone.utc),
    schedule="0 2 * * *",
    catchup=False,
    tags=["olist", "data-processing"],
    on_failure_callback=notify_failure,
)

def olist_data_pipeline():

    @task
    def ingestion():
        from src.ingestion.ingest import run_ingestion
        run_ingestion()

    @task
    def load_to_warehouse():
        from src.transformation.load_to_duckdb import load_to_duckdb
        load_to_duckdb()

    @task
    def validate_data():
        from src.validation.validate_data import run_validation
        run_validation()

    @task
    def build_star_schema():
        from src.modeling.build_star_schema import build_star_schema as build
        build()

    @task
    def quality_check():
        from src.validation.check_transformed_data import run_quality_check
        run_quality_check()

    # Dependensi antar-task
    task_ingestion = ingestion()
    task_load = load_to_warehouse()
    task_validation = validate_data()
    task_modeling = build_star_schema()
    task_quality = quality_check()

    (
        task_ingestion
        >> task_load
        >> task_validation
        >> task_modeling
        >> task_quality
    )


olist_data_pipeline()
