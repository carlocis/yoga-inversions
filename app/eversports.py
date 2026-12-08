"""Fetch classes from studios that use Eversports.

Studios embed an Eversports schedule widget on their planning page:
    <div data-eversports-widget-id="e30f68c6-b3e0-40bd-9a59-2cb7db24bc2e"></div>
That widget reads a public GraphQL API (no login needed); we ask it the same
question the widget does. (The eversports.fr studio pages themselves are behind
a bot check, so we don't use them.)
"""

from datetime import date, datetime, time, timedelta

import requests

from app.bsport import HEADERS, MAX_PAGES, PARIS, TIMEOUT

API = "https://graphql-widget-master.production.eversports.cloud/api/graphql"

# GraphQL = you list exactly the fields you want back.
QUERY = """
query Schedule($widgetId: ID!, $timeRange: TimeRangeInput, $after: Cursor) {
  widget(id: $widgetId) {
    __typename
    ... on WidgetActivitySchedule {
      activities(
        activityGroupPublicationStates: [ACTIVE, VIEW_ONLY]
        timeRange: $timeRange
        first: 100
        after: $after
        isArchived: false
      ) {
        nodes {
          name
          start
          end
          isCancelled
          limited { freeSpots totalSpots }
          activityGroup {
            name
            description { plainText }
            limited { freeSpots totalSpots }
          }
          teacher { name }
        }
        pageInfo { hasNextPage endCursor }
      }
    }
  }
}
"""


def _get_activities(widget_id: str, start: date, end: date) -> list[dict]:
    """All classes from start to end (inclusive), following the pages."""
    # The API's end is exclusive: ask up to midnight after the last day, Paris time.
    time_range = {
        "start": datetime.combine(start, time(), PARIS).isoformat(),
        "end": datetime.combine(end + timedelta(days=1), time(), PARIS).isoformat(),
    }
    variables = {"widgetId": widget_id, "timeRange": time_range}
    nodes = []
    for _ in range(MAX_PAGES):
        resp = requests.post(
            API, json={"query": QUERY, "variables": variables},
            headers=HEADERS, timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("errors"):
            raise ValueError(data["errors"][0].get("message", "GraphQL error"))
        widget = (data.get("data") or {}).get("widget")
        if not widget or widget.get("__typename") != "WidgetActivitySchedule":
            raise ValueError(f"widget {widget_id} is not a class schedule widget")
        page = widget["activities"]
        nodes.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            break
        variables["after"] = page["pageInfo"]["endCursor"]
    return nodes


def fetch_classes(studio: dict, start: date, end: date) -> list[dict]:
    """Return the studio's classes between start and end (inclusive), normalized."""
    classes = []
    for a in _get_activities(studio["widget_id"], start, end):
        if a.get("isCancelled"):
            continue
        group = a.get("activityGroup") or {}
        begins = datetime.fromisoformat(a["start"]).astimezone(PARIS)
        ends = datetime.fromisoformat(a["end"]).astimezone(PARIS)
        if not start <= begins.date() <= end:
            continue
        # Spots: set on the class itself, or else on its group (course).
        limited = a.get("limited") or group.get("limited")
        spots_left = limited.get("freeSpots") if limited else None
        if spots_left is not None:
            spots_left = max(spots_left, 0)
        classes.append(
            {
                "studio": studio["name"],
                # a class can have its own name; otherwise its group's name
                "class_name": " ".join((a.get("name") or group.get("name") or "").split()),
                "description": ((group.get("description") or {}).get("plainText") or "").strip(),
                "teacher": ((a.get("teacher") or {}).get("name") or "").strip(),
                "is_substitute": False,  # Eversports doesn't say
                "start": begins,
                "duration_min": round((ends - begins).total_seconds() / 60),
                "is_full": spots_left == 0,
                "booking_url": studio.get("booking_url", ""),
                "spots_left": spots_left,
                "not_on": [],  # no partner-app information
                "partner_caps": [],
            }
        )
    return classes
