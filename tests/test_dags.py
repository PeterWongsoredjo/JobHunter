import pytest
from airflow.models import DagBag

DAG_ID = "job_market_daily"
EXPECTED_TASKS = {
    "fetch_job_arbeitnow",
    "list_companies",
    "fetch_company",
    "pick_searches",
    "fetch_search",
    "load_raw",
    "load_companies_to_raw",
    "dbt_build",
}
RETRIES = {"fetch_search": 1, "dbt_build": 0}


@pytest.fixture(scope="session")
def dag():
    dagbag = DagBag(dag_folder="/opt/airflow/dags")
    assert dagbag.import_errors == {}
    return dagbag.get_dag(DAG_ID)


def test_dag_is_loaded(dag):
    assert dag is not None


def test_runs_daily_at_nine_jakarta_time(dag):
    assert dag.timetable.expression == "0 9 * * *"
    assert str(dag.timetable.timezone) == "Asia/Jakarta"


def test_no_catchup_and_one_run_at_a_time(dag):
    assert dag.catchup is False
    assert dag.max_active_runs == 1


def test_has_expected_tasks(dag):
    assert set(dag.task_ids) == EXPECTED_TASKS


def test_load_waits_for_every_fetch(dag):
    upstream = dag.get_task("load_raw").upstream_task_ids
    assert {"fetch_job_arbeitnow", "fetch_company", "fetch_search"} <= upstream


def test_dbt_runs_after_both_loads(dag):
    upstream = dag.get_task("dbt_build").upstream_task_ids
    assert upstream == {"load_raw", "load_companies_to_raw"}


def test_retries(dag):
    for task in dag.tasks:
        assert task.retries == RETRIES.get(task.task_id, 3), task.task_id
