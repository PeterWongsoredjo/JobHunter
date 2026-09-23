import time
from datetime import date

import httpx

ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
JSEARCH_URL = "https://jsearch.p.rapidapi.com/search-v2"
JSEARCH_HOST = "jsearch.p.rapidapi.com"


def fetch_arbeitnow(pause_seconds: float = 3) -> list[dict]:
    jobs, page = [], 1
    while True:
        response = httpx.get(ARBEITNOW_URL, params={"page": page}, timeout=30)
        response.raise_for_status()
        data = response.json()
        jobs.extend(data["data"])
        if not data["links"]["next"]:
            return jobs
        page += 1
        time.sleep(pause_seconds)


def searches_for_day(searches: list[dict], day: date) -> list[dict]:
    return [s for i, s in enumerate(searches) if i % 7 == day.weekday()]


def fetch_jsearch(search: dict, api_key: str) -> list[dict]:
    params = {
        "query": search["query"],
        "country": search["country"],
        "date_posted": "week",
        "num_pages": 1,
    }
    if search.get("remote"):
        params["work_from_home"] = "true"
    headers = {"X-RapidAPI-Key": api_key, "X-RapidAPI-Host": JSEARCH_HOST}
    response = httpx.get(JSEARCH_URL, params=params, headers=headers, timeout=60)
    response.raise_for_status()
    return response.json()["data"]["jobs"]
