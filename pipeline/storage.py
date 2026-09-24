import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

import zstandard
from psycopg import Connection

BRONZE_ROOT = Path("/opt/airflow/data/bronze")
ZSTD_LEVEL = 9
RAW_RETENTION_DAYS = 14

JOB_ID_FIELDS = {
    "greenhouse": "id",
    "lever": "id",
    "ashby": "id",
    "smartrecruiters": "id",
    "workable": "shortcode",
    "arbeitnow": "slug",
    "jsearch": "job_id",
}

CREATE_RAW_TABLES = """
CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.job_postings (
    source         text        NOT NULL,
    board          text        NOT NULL,
    source_job_id  text        NOT NULL,
    extracted_date date        NOT NULL,
    extracted_at   timestamptz NOT NULL,
    payload        jsonb       COMPRESSION lz4 NOT NULL
);

CREATE INDEX IF NOT EXISTS job_postings_extracted_date_idx ON raw.job_postings (extracted_date);

CREATE TABLE IF NOT EXISTS raw.companies (
    name          text    NOT NULL,
    ats           text    NOT NULL,
    slug          text    NOT NULL,
    country       text    NOT NULL,
    known_sponsor boolean NOT NULL,
    PRIMARY KEY (ats, slug)
);
"""


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def write_bronze(source: str, board: str, day: date, jobs: list[dict]) -> Path:
    board = slugify(board)
    path = BRONZE_ROOT / source / day.isoformat() / f"{board}.json.zst"
    path.parent.mkdir(parents=True, exist_ok=True)
    envelope = {
        "source": source,
        "board": board,
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "jobs": jobs,
    }
    compressed = zstandard.ZstdCompressor(level=ZSTD_LEVEL).compress(json.dumps(envelope).encode())
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_bytes(compressed)
    tmp_path.replace(path)
    return path


def read_bronze(path: Path) -> dict:
    return json.loads(zstandard.ZstdDecompressor().decompress(path.read_bytes()))


def load_day(conn: Connection, day: date) -> int:
    paths = sorted(BRONZE_ROOT.glob(f"*/{day.isoformat()}/*.json.zst"))
    loaded = 0
    with conn.cursor() as cur:
        cur.execute(CREATE_RAW_TABLES)
        cur.execute("DELETE FROM raw.job_postings WHERE extracted_date = %s", (day,))
        with cur.copy("COPY raw.job_postings FROM STDIN") as copy:
            for path in paths:
                envelope = read_bronze(path)
                id_field = JOB_ID_FIELDS[envelope["source"]]
                for job in envelope["jobs"]:
                    copy.write_row((
                        envelope["source"],
                        envelope["board"],
                        str(job[id_field]),
                        day,
                        envelope["extracted_at"],
                        json.dumps(job),
                    ))
                    loaded += 1
        cur.execute(
            "DELETE FROM raw.job_postings WHERE extracted_date < %s::date - %s",
            (day, RAW_RETENTION_DAYS),
        )
    conn.commit()
    return loaded


def load_companies(conn: Connection, companies: list[dict]) -> int:
    rows = [(c["name"], c["ats"], c["slug"], c["country"], c["known_sponsor"]) for c in companies]
    with conn.cursor() as cur:
        cur.execute(CREATE_RAW_TABLES)
        cur.execute("DELETE FROM raw.companies")
        cur.executemany("INSERT INTO raw.companies VALUES (%s, %s, %s, %s, %s)", rows)
    conn.commit()
    return len(rows)
