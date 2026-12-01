"""Fetch classes from studios that use a Mindbody schedule widget.

Mindbody's official API needs a paid developer key, but many studios embed a
public schedule widget on their website. There are two kinds:
- "Branded Web" (default): <div class="mindbody-widget" data-widget-id="...">.
  The widget is a web page whose HTML already contains ~7 days of classes as JSON.
- "healcode" (older): <healcode-widget data-widget-id="...">. Set
  widget_kind: healcode in studios.yaml. Returns the schedule as HTML.

This is not a documented API, so it may break if Mindbody changes its site;
if so, main.py lists the studio under "Check these studios".
One request per studio, no retries.
"""

import html
import json
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import requests

from scraper.bsport import HEADERS, TIMEOUT  # same User-Agent and timeout

WIDGET_URL = "https://go.mindbodyonline.com/book/widgets/schedules/view/{widget_id}/schedule"
HEALCODE_URL = "https://widgets.mindbodyonline.com/widgets/schedules/{widget_id}/load_markup"
PARIS = ZoneInfo("Europe/Paris")


def _page_data(page: str) -> str:
    """The page's data is split in chunks: self.__next_f.push([1,"..."]). Join them."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', page)
    return "".join(json.loads(f'"{c}"') for c in chunks)


def _parse_rows(data: str) -> dict[str, str]:
    """Split the page data into its rows: {"31": "<text or json>", ...}.

    Rows are either  key:T<hex byte length>,<text>   (no newline after the text)
    or               key:<json>\\n
    We work on bytes because the text lengths are given in bytes.
    """
    b = data.encode("utf-8")
    rows, pos = {}, 0
    row_start = re.compile(rb"([0-9a-f]+):")
    while pos < len(b):
        m = row_start.match(b, pos)
        if not m:  # not a row (shouldn't happen): skip to the next line
            nl = b.find(b"\n", pos)
            pos = len(b) if nl < 0 else nl + 1
            continue
        key, pos = m.group(1).decode(), m.end()
        text_len = re.match(rb"T([0-9a-f]+),", b[pos:pos + 20])
        if text_len:
            pos += text_len.end()
            size = int(text_len.group(1), 16)
            rows[key] = b[pos:pos + size].decode("utf-8", errors="ignore")
            pos += size
        else:
            nl = b.find(b"\n", pos)
            nl = len(b) if nl < 0 else nl
            rows[key] = b[pos:nl].decode("utf-8", errors="ignore")
            pos = nl + 1
    return rows


def _resolve(value, rows: dict[str, str]):
    """Long values are stored in another row and referenced as "$31". Look them up."""
    if not (isinstance(value, str) and re.fullmatch(r"\$[0-9a-f]+", value)):
        return value
    row = rows.get(value[1:])
    if row is None:
        return None
    try:
        return json.loads(row)  # an object/list row
    except ValueError:
        return row  # a text row


def _clean_html(text: str) -> str:
    """'<div>Travail du&nbsp;handstand</div>' -> 'Travail du handstand'."""
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _parse_start(s: str) -> datetime:
    """'2026-12-01T10:00:00.0000000Z' -> Paris time. (7-digit fractions confuse Python.)"""
    s = re.sub(r"\.\d+", "", s).replace("Z", "+00:00")
    return datetime.fromisoformat(s).astimezone(PARIS)


def _spots_left(c: dict) -> int | None:
    capacity = c.get("capacity")
    if not capacity:
        return None
    return max(capacity - (c.get("numberRegistered") or 0), 0)


def _is_full(c: dict) -> bool:
    capacity = c.get("capacity") or 0
    if capacity and (c.get("numberRegistered") or 0) >= capacity:
        return True
    return c.get("availableOnlineBookings") == 0


def fetch_classes(studio: dict, start: date, end: date) -> list[dict]:
    """Return the studio's classes between start and end (inclusive), normalized."""
    if studio.get("widget_kind") == "healcode":
        return _fetch_healcode(studio, start, end)
    return _fetch_branded_web(studio, start, end)




def _fetch_healcode(studio: dict, start: date, end: date) -> list[dict]:
    """Older widgets (<healcode-widget data-widget-id="...">) return ready-made HTML.

    widgets.mindbodyonline.com/widgets/schedules/<id>/load_markup gives JSON whose
    "class_sessions" is the schedule HTML (~7 days from start_date), one
    <div class="bw-session"> per class. No descriptions; canceled classes can't be
    told apart (the "Annulé" label is always present, hidden by CSS).
    """
    url = HEALCODE_URL.format(widget_id=studio["widget_id"])
    resp = requests.get(
        url, params={"options[start_date]": start.isoformat()}, headers=HEADERS, timeout=TIMEOUT
    )
    resp.raise_for_status()
    page = resp.json().get("class_sessions") or ""

    classes = []
    for block in re.split(r'(?=<div class="bw-session" id=)', page)[1:]:
        times = re.findall(r'<time class="hc_(start|end)time" datetime="([^"]+)"', block)
        times = dict(times)
        if "start" not in times:
            continue
        # Times are the studio's local time without a timezone: we assume Paris.
        when = datetime.fromisoformat(times["start"]).replace(tzinfo=PARIS)
        if not (start <= when.date() <= end):
            continue
        duration = None
        if "end" in times:
            ends = datetime.fromisoformat(times["end"]).replace(tzinfo=PARIS)
            duration = int((ends - when).total_seconds() // 60)
        name = re.search(r'class="bw-session__name">(.*?)</div>', block, re.S)
        name = re.sub(r'<span class="bw-session__type".*?</span>', "", name.group(1) if name else "", flags=re.S)
        staff = re.search(r'class="bw-session__staff"[^>]*>(.*?)</div>', block, re.S)
        classes.append(
            {
                "studio": studio["name"],
                "class_name": _clean_html(name),
                "description": "",
                "teacher": _clean_html(staff.group(1)) if staff else "",
                "start": when,
                "duration_min": duration,
                # A full class offers "Join Waitlist" / "Liste d'attente" instead of "S'inscrire".
                "is_full": bool(re.search(r"waitlist|liste d.attente", block, re.I)),
                "is_substitute": False,  # the widget doesn't say
                "booking_url": studio.get("booking_url", ""),
                "spots_left": None,  # not shown by this widget
                "not_on": [],  # unknown: Mindbody widgets have no partner-app info
                "partner_caps": [],
            }
        )
    return classes


def _fetch_branded_web(studio: dict, start: date, end: date) -> list[dict]:
    url = WIDGET_URL.format(widget_id=studio["widget_id"])
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    data = _page_data(resp.text)
    rows = _parse_rows(data)

    # Every class is a JSON object starting with {"id":"cinst_...  Decode each one.
    decoder = json.JSONDecoder()
    raw = {}
    for m in re.finditer(r'\{"id":"cinst_', data):
        obj, _ = decoder.raw_decode(data, m.start())
        raw[obj["id"]] = obj  # the same class can appear twice in the page

    wanted_location = studio.get("location")  # optional: for widgets covering several studios
    classes = []
    for c in raw.values():
        if c.get("cancelled"):
            continue
        if wanted_location:
            loc = _resolve(c.get("location"), rows) or {}
            if loc.get("name") != wanted_location:
                continue
        when = _parse_start(c["startDateTime"])
        if not (start <= when.date() <= end):
            continue
        # staff can be a list, a "$ref" to a list, or a list of "$ref"s.
        staff = _resolve(c.get("staff"), rows) or []
        staff = [_resolve(s, rows) for s in staff]
        staff = [s for s in staff if isinstance(s, dict)]
        classes.append(
            {
                "studio": studio["name"],
                "class_name": (c.get("name") or "").strip(),
                "description": _clean_html(_resolve(c.get("description"), rows) or ""),
                "teacher": ", ".join(s.get("displayLabel", "").strip() for s in staff),
                "start": when,
                "duration_min": c.get("duration"),
                "is_full": _is_full(c),
                "is_substitute": False,  # the widget doesn't say
                "booking_url": studio.get("booking_url", ""),
                "spots_left": _spots_left(c),
                "not_on": [],  # unknown: Mindbody widgets have no partner-app info
                "partner_caps": [],
            }
        )
    return classes
