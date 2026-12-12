
from pathlib import Path

from airflow.models import DagBag

PROJECT_DIR = Path(__file__).resolve().parents[2]
DAGS_FOLDER = str(PROJECT_DIR / "dags")


def get_dag():
    dagbag = DagBag(dag_folder=DAGS_FOLDER)

    assert dagbag.import_errors == {}, (
        f"Error saat memuat DAG: {dagbag.import_errors}"
    )

    return dagbag.dags.get("olist_data_pipeline")


def test_dag_loaded():
    dag = get_dag()

    assert dag is not None


def test_dag_tasks():
    dag = get_dag()

    expected_tasks = {
        "ingestion",
        "load_to_warehouse",
        "validate_data",
        "build_star_schema",
        "quality_check",
    }

    assert set(dag.task_ids) == expected_tasks


def test_dag_dependencies():
    dag = get_dag()

    assert dag.get_task("ingestion").downstream_task_ids == {
        "load_to_warehouse"
    }

    assert dag.get_task("load_to_warehouse").downstream_task_ids == {
        "validate_data"
    }

    assert dag.get_task("validate_data").downstream_task_ids == {
        "build_star_schema"
    }

    assert dag.get_task("build_star_schema").downstream_task_ids == {
        "quality_check"
    }
