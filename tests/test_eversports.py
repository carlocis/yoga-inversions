"""Tests for the Eversports scraper, with fake API answers (no network)."""

from datetime import date

import pytest

from app import eversports


def activity(**changes):
    base = {
        "name": None,
        "start": "2026-12-09T19:00:00+01:00",
        "end": "2026-12-09T20:15:00+01:00",
        "isCancelled": False,
        "limited": {"freeSpots": 4, "totalSpots": 20},
        "activityGroup": {
            "name": "Equilibres & Inversions  (Tous niveaux)",
            "description": {"plainText": "Travail du poirier et des équilibres."},
            "limited": None,
        },
        "teacher": {"name": "Rachid"},
    }
    return {**base, **changes}


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def page(nodes, next_cursor=None, typename="WidgetActivitySchedule"):
    return {"data": {"widget": {"__typename": typename, "activities": {
        "nodes": nodes,
        "pageInfo": {"hasNextPage": bool(next_cursor), "endCursor": next_cursor},
    }}}}


def fetch(monkeypatch, *pages):
    sent = []

    def fake_post(url, json, headers, timeout):
        sent.append(json["variables"])
        return FakeResponse(pages[len(sent) - 1])
    monkeypatch.setattr(eversports.requests, "post", fake_post)
    studio = {"name": "Naya Studio", "widget_id": "w1", "booking_url": "https://b"}
    return eversports.fetch_classes(studio, date(2026, 12, 7), date(2026, 12, 13)), sent


def test_normal_class(monkeypatch):
    [c], _ = fetch(monkeypatch, page([activity()]))
    assert c["class_name"] == "Equilibres & Inversions (Tous niveaux)"  # extra spaces removed
    assert c["teacher"] == "Rachid"
    assert c["duration_min"] == 75
    assert c["spots_left"] == 4 and not c["is_full"]
    assert c["description"].startswith("Travail du poirier")
    assert c["start"].hour == 19 and str(c["start"].tzinfo) == "Europe/Paris"


def test_full_cancelled_and_outside_week(monkeypatch):
    classes, _ = fetch(monkeypatch, page([
        activity(limited={"freeSpots": 0, "totalSpots": 20}),
        activity(isCancelled=True),
        activity(start="2026-12-14T10:00:00+01:00", end="2026-12-14T11:00:00+01:00"),
    ]))
    assert [c["is_full"] for c in classes] == [True]


def test_class_name_and_group_spots(monkeypatch):
    group = {"name": "Vinyasa", "description": None, "limited": {"freeSpots": 2, "totalSpots": 8}}
    [c], _ = fetch(monkeypatch, page([activity(name="Atelier ATR", limited=None, activityGroup=group)]))
    assert c["class_name"] == "Atelier ATR"
    assert c["spots_left"] == 2
    assert c["description"] == ""


def test_pages_and_week_sent_in_paris_time(monkeypatch):
    classes, sent = fetch(monkeypatch, page([activity()], next_cursor="abc"), page([activity()]))
    assert len(classes) == 2
    assert sent[0]["timeRange"] == {"start": "2026-12-07T00:00:00+01:00",
                                    "end": "2026-12-14T00:00:00+01:00"}  # end is exclusive
    assert sent[1]["after"] == "abc"


def test_wrong_widget_kind_is_an_error(monkeypatch):
    with pytest.raises(ValueError):
        fetch(monkeypatch, page([], typename="WidgetPrices"))
