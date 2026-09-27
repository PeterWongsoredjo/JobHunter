import json
import os
import time
import urllib.error
import urllib.request
import uuid

BASE_URL = os.environ.get("METABASE_URL", "http://localhost:3000")
API_KEY = os.environ["METABASE_API_KEY"]
DATABASE_NAME = "Job Market Warehouse"
COLLECTION_NAME = "Job Market"
DASHBOARD_NAME = "Job Market"

FILTERS = {
    "role": ("Role", "role_category", "string/="),
    "seniority": ("Seniority", "seniority", "string/="),
    "country": ("Country", "country", "string/="),
    "first_seen": ("First seen", "first_seen", "date/all-options"),
}

JOB_COLUMNS = [
    "title", "company", "location", "country", "role_category",
    "seniority", "sponsorship", "first_seen", "url",
]

JOB_LIST_SQL = f"""
select {", ".join(JOB_COLUMNS)}
from marts.{{table}}
where {{condition}}
{{filters}}
order by first_seen desc, company, title
"""

CARDS = [
    {
        "name": "New today",
        "table": "relevant_jobs",
        "condition": "first_seen = (select max(last_seen) from marts.fct_jobs)",
        "filters": ["role", "seniority", "country"],
        "layout": (0, 0, 24, 7),
    },
    {
        "name": "Internships",
        "table": "relevant_jobs",
        "condition": "seniority = 'intern'",
        "filters": ["role", "country", "first_seen"],
        "layout": (7, 0, 12, 9),
    },
    {
        "name": "Entry-level",
        "table": "relevant_jobs",
        "condition": "seniority = 'entry'",
        "filters": ["role", "country", "first_seen"],
        "layout": (7, 12, 12, 9),
    },
    {
        "name": "Sponsored abroad by country",
        "table": "relevant_jobs",
        "display": "bar",
        "sql": """
select country, count(*) as jobs
from marts.relevant_jobs
where location_group = 'abroad'
{filters}
group by country
order by jobs desc
""",
        "filters": ["role", "seniority", "country", "first_seen"],
        "layout": (16, 0, 10, 9),
    },
    {
        "name": "Review: abroad, sponsorship unknown",
        "table": "review_jobs",
        "condition": "true",
        "filters": ["role", "seniority", "country", "first_seen"],
        "layout": (16, 10, 14, 9),
    },
]

TABLE_SETTINGS = {
    "table.columns": [{"name": column, "enabled": column != "url"} for column in JOB_COLUMNS],
    "column_settings": {
        json.dumps(["name", "title"]): {"view_as": "link", "link_text": "{{title}}", "link_url": "{{url}}"},
    },
}


def api(method, path, body=None):
    request = urllib.request.Request(
        BASE_URL + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"x-api-key": API_KEY, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as response:
            content = response.read()
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path} failed ({error.code}): {error.read().decode()[:500]}")
    return json.loads(content) if content else None


def get_or_create_database():
    for database in api("GET", "/api/database")["data"]:
        if database["name"] == DATABASE_NAME:
            return database["id"]
    database = api("POST", "/api/database", {
        "name": DATABASE_NAME,
        "engine": "postgres",
        "details": {
            "host": "postgres",
            "port": 5432,
            "dbname": "warehouse",
            "user": "metabase",
            "password": os.environ["METABASE_DB_PASSWORD"],
            "ssl": False,
            "schema-filters-type": "inclusion",
            "schema-filters-patterns": "marts",
        },
    })
    return database["id"]


def sync_fields(database_id):
    api("POST", f"/api/database/{database_id}/sync_schema")
    api("POST", f"/api/database/{database_id}/rescan_values")
    for _ in range(60):
        metadata = api("GET", f"/api/database/{database_id}/metadata")
        fields = {
            (table["name"], field["name"]): field["id"]
            for table in metadata["tables"]
            if table["schema"] == "marts"
            for field in table["fields"]
        }
        if ("relevant_jobs", "url") in fields and ("review_jobs", "url") in fields:
            return fields
        time.sleep(2)
    raise SystemExit("Metabase did not finish syncing the marts schema")


def get_or_create_collection():
    for collection in api("GET", "/api/collection"):
        if collection.get("name") == COLLECTION_NAME and not collection.get("archived"):
            return collection["id"]
    return api("POST", "/api/collection", {"name": COLLECTION_NAME})["id"]


def archive_collection_items(collection_id):
    for item in api("GET", f"/api/collection/{collection_id}/items")["data"]:
        if item["model"] in ("card", "dashboard"):
            api("PUT", f"/api/{item['model']}/{item['id']}", {"archived": True})


def template_tags(fields, table, filter_names):
    tags = {}
    for name in filter_names:
        label, column, widget = FILTERS[name]
        tags[name] = {
            "id": str(uuid.uuid4()),
            "name": name,
            "display-name": label,
            "type": "dimension",
            "dimension": ["field", fields[(table, column)], None],
            "widget-type": widget,
        }
    return tags


def create_card(database_id, collection_id, fields, card):
    filter_clauses = "\n".join("[[and {{" + name + "}}]]" for name in card["filters"])
    template = card.get("sql") or JOB_LIST_SQL.format(table=card["table"], condition=card["condition"], filters="{filters}")
    display = card.get("display", "table")
    settings = TABLE_SETTINGS if display == "table" else {"graph.dimensions": ["country"], "graph.metrics": ["jobs"]}
    created = api("POST", "/api/card", {
        "name": card["name"],
        "collection_id": collection_id,
        "display": display,
        "visualization_settings": settings,
        "dataset_query": {
            "type": "native",
            "database": database_id,
            "native": {
                "query": template.replace("{filters}", filter_clauses).strip(),
                "template-tags": template_tags(fields, card["table"], card["filters"]),
            },
        },
    })
    return created["id"]


def create_dashboard(collection_id, cards):
    parameters = [
        {"id": name, "name": label, "slug": name, "type": widget, "sectionId": widget.split("/")[0]}
        for name, (label, _, widget) in FILTERS.items()
    ]
    dashboard = api("POST", "/api/dashboard", {
        "name": DASHBOARD_NAME,
        "collection_id": collection_id,
        "parameters": parameters,
    })
    dashcards = []
    for index, (card_id, card) in enumerate(cards):
        row, col, size_x, size_y = card["layout"]
        dashcards.append({
            "id": -(index + 1),
            "card_id": card_id,
            "row": row,
            "col": col,
            "size_x": size_x,
            "size_y": size_y,
            "parameter_mappings": [
                {"parameter_id": name, "card_id": card_id, "target": ["dimension", ["template-tag", name]]}
                for name in card["filters"]
            ],
        })
    api("PUT", f"/api/dashboard/{dashboard['id']}", {"dashcards": dashcards, "parameters": parameters})
    return dashboard["id"]


def main():
    database_id = get_or_create_database()
    fields = sync_fields(database_id)
    collection_id = get_or_create_collection()
    archive_collection_items(collection_id)
    cards = [(create_card(database_id, collection_id, fields, card), card) for card in CARDS]
    dashboard_id = create_dashboard(collection_id, cards)
    print(f"Dashboard ready: {BASE_URL}/dashboard/{dashboard_id}")


if __name__ == "__main__":
    main()
