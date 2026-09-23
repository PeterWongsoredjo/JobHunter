import httpx

URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{slug}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true",
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true",
}
SMARTRECRUITERS_URL = "https://api.smartrecruiters.com/v1/companies/{slug}/postings"
SMARTRECRUITERS_PAGE_SIZE = 100


def fetch_board(company: dict) -> list[dict]:
    if company["ats"] == "smartrecruiters":
        return fetch_smartrecruiters(company["slug"])
    url = URLS[company["ats"]].format(slug=company["slug"])
    with httpx.Client() as client:
        data = get_json(client, url)
    return data if company["ats"] == "lever" else data["jobs"]


def fetch_smartrecruiters(slug: str) -> list[dict]:
    url = SMARTRECRUITERS_URL.format(slug=slug)
    summaries, offset = [], 0
    with httpx.Client() as client:
        while True:
            page = get_json(client, url, params={"limit": SMARTRECRUITERS_PAGE_SIZE, "offset": offset})
            summaries.extend(page["content"])
            offset += SMARTRECRUITERS_PAGE_SIZE
            if offset >= page["totalFound"]:
                break
        return [get_json(client, summary["ref"]) for summary in summaries]


def get_json(client: httpx.Client, url: str, params: dict | None = None):
    response = client.get(url, params=params, timeout=30, follow_redirects=True)
    response.raise_for_status()
    return response.json()
