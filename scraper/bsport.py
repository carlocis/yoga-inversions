"""Fetch classes from studios that use the bsport booking platform.

bsport exposes public JSON endpoints (no login needed). We make one pass per
studio: a few paginated requests for classes, a few for teachers. No retries.
"""

import logging
from datetime import date, datetime
from zoneinfo import ZoneInfo

import requests

log = logging.getLogger(__name__)

API = "https://api.production.bsport.io"
HEADERS = {"User-Agent": "yoga-inversions-personal-script/0.1 (weekly class list)"}
TIMEOUT = 15  # seconds per request
MAX_PAGES = 20  # safety net so a misbehaving API can't make us loop forever
PARIS = ZoneInfo("Europe/Paris")


def _get_all_pages(url: str, params: dict) -> list[dict]:
    """GET a paginated bsport endpoint and return all 'results' from every page."""
    results = []
    for _ in range(MAX_PAGES):
        resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()  # turn HTTP errors (404, 500...) into exceptions
        data = resp.json()
        results.extend(data.get("results", []))
        next_url = (data.get("links") or {}).get("next")
        if not next_url:
            break
        url, params = next_url, None  # the next URL already contains the params
    return results


def _teacher_name(user: dict) -> str:
    first = (user.get("first_name") or "").strip()
    last = (user.get("last_name") or "").strip()
    if last in ("", "."):
        return first
    return f"{first} {last}"


def fetch_teachers(company_id: int) -> dict[int, str]:
    """Return {coach_id: "First Last"} for a bsport company."""
    coaches = _get_all_pages(
        f"{API}/api/v1/coach/", {"company": company_id, "page_size": 200}
    )
    return {c["id"]: _teacher_name(c.get("user") or {}) for c in coaches}


def fetch_classes(studio: dict, start: date, end: date) -> list[dict]:
    """Return the studio's classes between start and end (inclusive), normalized."""
    company_id = studio["company_id"]
    offers = _get_all_pages(
        f"{API}/book/v1/offer/",
        {
            "company": company_id,
            "min_date": start.isoformat(),
            "max_date": end.isoformat(),
            "page_size": 200,
        },
    )

    # Classes the studio withdrew (canceled or hidden) stay in the data with
    # "available": false and don't appear on the public schedule: skip them.
    # (Full classes are still "available": true, with "full": true.)
    offers = [o for o in offers if o.get("available", True)]

    # A company can have several locations (rooms, online, outdoor...): keep only
    # the studio's. establishment_id can be one number or a list of numbers.
    wanted = studio.get("establishment_id")
    if wanted is not None:
        wanted = set(wanted) if isinstance(wanted, list) else {wanted}
        # establishment_override = the class was moved to another room/location
        offers = [
            o for o in offers
            if (o.get("establishment_override") or o.get("establishment")) in wanted
        ]

    # Teacher names are "nice to have": if that request fails, keep the classes.
    try:
        teachers = fetch_teachers(company_id)
    except requests.RequestException as e:
        log.warning("%s: could not load teachers (%s)", studio["name"], e)
        teachers = {}

    classes = []
    for o in offers:
        # coach_override = a substitute teacher for this one class.
        substitute = o.get("coach_override")
        if substitute:
            teacher = teachers.get(substitute, "Substitute")
        else:
            teacher = teachers.get(o.get("coach"), "")
        classes.append(
            {
                "studio": studio["name"],
                # name_override = the studio renamed this one class
                "class_name": (o.get("name_override") or o.get("activity_name") or "").strip(),
                "description": o.get("description_override") or "",
                "teacher": teacher,
                "is_substitute": bool(substitute),
                "start": datetime.fromisoformat(o["date_start"]).astimezone(PARIS),
                "duration_min": o.get("duration_minute"),
                "is_full": bool(o.get("full")),
                "booking_url": studio.get("booking_url", ""),
            }
        )
    return classes
