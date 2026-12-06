"""Fetch classes from studios that use the bsport booking platform.

bsport exposes public JSON endpoints (no login needed). No retries.
To keep the load on bsport low:
a company's classes and teachers are downloaded once per run, even if several
studios in studios.yaml share it (Yoga Village, Baba Yoga Club).
"""

import logging
from datetime import date, datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

import requests

log = logging.getLogger(__name__)

API = "https://api.production.bsport.io"
HEADERS = {"User-Agent": "yoga-inversions-personal-script/0.1 (weekly class list)"}
TIMEOUT = 15  # seconds per request
MAX_PAGES = 20  # safety net so a misbehaving API can't make us loop forever
PARIS = ZoneInfo("Europe/Paris")
# Partner apps you book with: bsport's id -> name shown on the page.
PARTNERS = {"wellpass": "Wellpass", "classpass": "ClassPass"}
GENERIC_PARTNERS = "partner apps"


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


@lru_cache(maxsize=None)
def fetch_teachers(company_id: int) -> dict[int, str]:
    """Return {coach_id: "First Last"} for a bsport company (downloaded once per run)."""
    coaches = _get_all_pages(
        f"{API}/api/v1/coach/", {"company": company_id, "page_size": 200}
    )
    return {c["id"]: _teacher_name(c.get("user") or {}) for c in coaches}


@lru_cache(maxsize=None)
def _fetch_offers(company_id: int, start: date, end: date) -> list[dict]:
    """All of a company's classes; remembered for the run (lru_cache), so studios
    sharing a company don't download them twice. Callers must not modify the list."""
    return _get_all_pages(
        f"{API}/book/v1/offer/",
        {
            "company": company_id,
            "min_date": start.isoformat(),
            "max_date": end.isoformat(),
            "page_size": 200,
        },
    )


def fetch_classes(studio: dict, start: date, end: date) -> list[dict]:
    """Return the studio's classes between start and end (inclusive), normalized."""
    company_id = studio["company_id"]
    offers = _fetch_offers(company_id, start, end)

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
                "spots_left": _spots_left(o),
                **_partner_info(o),
            }
        )
    return classes


def _spots_left(o: dict) -> int | None:
    """Total free spots (all booking channels). None if the class has no capacity set."""
    capacity = o.get("effectif")
    if not capacity:
        return None
    return max(capacity - (o.get("validated_booking_count") or 0), 0)


def _partner_info(o: dict) -> dict:
    """Which of your partner apps (PARTNERS) can book this class, and with what cap?

    Returns {"not_on": [...], "partner_caps": [(label, n), ...]}, e.g.
      {"not_on": ["ClassPass"], "partner_caps": [("Wellpass", 6)]}

    - available_on_partnership false -> closed to ALL partner apps: generic
      "partner apps".
    - "partnership_offers" lists each app the studio works with (classpass,
      usc, wellhub, wellpass...): status "LIVE" = published there,
      "TO_BE_PUBLISHED" = not (yet). An app missing from a non-empty list =
      the class isn't offered there. An empty list = no details: say nothing.
    - Caps: spot_limit (one app) and partner_max_booking_count (all partner
      apps together). bsport doesn't say how many current bookings came from
      partners, so we can only show the cap, not the exact spots left.
    """
    combined_cap = o.get("partner_max_booking_count") or None
    if o.get("available_on_partnership") is False:
        return {"not_on": [GENERIC_PARTNERS], "partner_caps": []}

    entries = {p.get("partnership_identifier"): p for p in o.get("partnership_offers") or []}
    not_on, caps = [], []
    if entries:
        for key, label in PARTNERS.items():
            e = entries.get(key)
            if not e or e.get("status") != "LIVE" or not e.get("allowed_on_partner", True):
                not_on.append(label)
                continue
            if e.get("spot_limit"):  # a limit set for this app specifically
                caps.append((label, min(c for c in (e["spot_limit"], combined_cap) if c)))
    # A cap for all partners together, with no app-specific limit: say it generically,
    # unless none of your apps can book the class anyway.
    if combined_cap and not caps and len(not_on) < len(PARTNERS):
        caps.append((GENERIC_PARTNERS.capitalize(), combined_cap))
    return {"not_on": not_on, "partner_caps": caps}
