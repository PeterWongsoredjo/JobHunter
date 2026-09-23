import httpx
import yaml

URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{slug}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true",
}


def load_companies(path: str) -> list[dict]:
    with open(path) as f:
        return yaml.safe_load(f)


def fetch_board(company: dict) -> list[dict]:
    url = URLS[company["ats"]].format(slug=company["slug"])
    response = httpx.get(url, timeout=30, follow_redirects=True)
    response.raise_for_status()
    data = response.json()
    return data if company["ats"] == "lever" else data["jobs"]
