from datetime import timedelta

from airflow.sdk import Variable, dag, task, get_current_context
from airflow.providers.postgres.hooks.postgres import PostgresHook
import pendulum

from pipeline.feeds import fetch_arbeitnow, fetch_jsearch, searches_for_day
from pipeline.storage import write_bronze, load_day, load_companies
from pipeline.config import load_yaml
from pipeline.boards import fetch_board

def alert_on_failure(context):
    ti = context["ti"]
    print(f"ALERT: {ti.dag_id}.{ti.task_id} failed after {ti.try_number} tries: {context.get('exception')}")

@dag(
    dag_id="job_market_daily",
    schedule="0 9 * * *",
    start_date=pendulum.datetime(2026, 9, 1, tz="Asia/Jakarta"),
    catchup=False,
    max_active_runs=1,
    tags=["bronze_fetch"],
    default_args={
        "retries": 3,
        "retry_delay": timedelta(seconds=60),
        "retry_exponential_backoff": True,
        "max_retry_delay": timedelta(minutes=10),
        "on_failure_callback": alert_on_failure,
    },
    doc_md="Daily 09:00 WIB: fetch job postings from 53 company boards, Arbeitnow and JSearch into bronze files, then load them into `raw`.",
)

def fetch_job_daily():
    # Arbeitnow
    @task(doc_md="Fetch all Arbeitnow pages into one bronze file.")
    def fetch_job_arbeitnow(logical_date=None):
        day = logical_date.in_timezone("Asia/Jakarta").date()
        jobs = fetch_arbeitnow()
        path = write_bronze("arbeitnow", "all", day, jobs)
        return str(path)

    # 53 Tailored Fetch
    companies_str = "/opt/airflow/config/companies.yaml"
    @task(doc_md="Read the company list from companies.yaml.")
    def list_companies():
        return load_yaml(companies_str)

    @task(
        map_index_template="{{ company_name }}",
        max_active_tis_per_dagrun=8,
        doc_md="Fetch one company's job board into a bronze file. Mapped per company.",
    )
    def fetch_company(company: dict, logical_date=None):
        get_current_context()["company_name"] = company["name"]
        day = logical_date.in_timezone("Asia/Jakarta").date()
        jobs = fetch_board(company)
        path = write_bronze(company["ats"], company["slug"], day, jobs)
        return str(path)

    # Searches using JSearch
    searches_str = "/opt/airflow/config/searches.yaml"
    @task(doc_md="Pick today's JSearch queries (each runs once a week to fit the free quota).")
    def pick_searches(logical_date=None):
        searches = load_yaml(searches_str)
        day = logical_date.in_timezone("Asia/Jakarta").date()
        return searches_for_day(searches, day)

    @task(
        map_index_template="{{ search_query }}",
        retries=1,
        doc_md="Run one JSearch query into a bronze file. One retry only: each request uses quota.",
    )
    def fetch_search(search, logical_date=None):
        day = logical_date.in_timezone("Asia/Jakarta").date()
        get_current_context()["search_query"] = search["query"]
        api_key = Variable.get("RAPIDAPI_KEY")
        jobs = fetch_jsearch(search, api_key)
        path = write_bronze("jsearch", search["query"], day, jobs)
        return str(path)

    @task(doc_md="Load today's bronze files into raw.job_postings (idempotent, keeps 14 days).")
    def load_raw(logical_date=None):
        day = logical_date.in_timezone("Asia/Jakarta").date()
        with PostgresHook(postgres_conn_id="warehouse").get_conn() as conn:
            row = load_day(conn, day)
        return row

    @task(doc_md="Replace raw.companies with the current company list.")
    def load_companies_to_raw(companies):
        with PostgresHook(postgres_conn_id="warehouse").get_conn() as conn:
            row = load_companies(conn, companies)
        return row

    @task.bash(retries=0, doc_md="Build and test all dbt models (staging → intermediate → marts) for this run date.")
    def dbt_build(logical_date=None):
        day = logical_date.in_timezone("Asia/Jakarta").date()
        return f"cd /opt/airflow/dbt && dbt build --vars '{{run_date: {day}}}'"

    company_list = list_companies()
    arbeitnow = fetch_job_arbeitnow()
    companies = fetch_company.expand(company=company_list)
    searches = fetch_search.expand(search=pick_searches())
    raw_loaded = load_raw()
    [arbeitnow, companies, searches] >> raw_loaded
    [raw_loaded, load_companies_to_raw(company_list)] >> dbt_build()

fetch_job_daily()