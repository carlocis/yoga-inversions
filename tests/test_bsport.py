"""Tests for the bsport scraper, with fake API responses (no network)."""

from datetime import date

from scraper import bsport


def offer(**changes):
    base = {
        "id": 1,
        "activity_name": "Inversions",
        "name_override": "",
        "description_override": "",
        "date_start": "2026-12-02T18:00:00+01:00",
        "duration_minute": 60,
        "coach": 1,
        "coach_override": None,
        "establishment": 3494,
        "establishment_override": None,
        "available": True,
        "full": False,
    }
    return {**base, **changes}


COACHES = [
    {"id": 1, "user": {"first_name": "Cécé", "last_name": "Schwag"}},
    {"id": 2, "user": {"first_name": "Stéphanie", "last_name": "Guillemette"}},
    {"id": 3, "user": {"first_name": "Axel", "last_name": "."}},
]


def fake_api(offers):
    def get_all_pages(url, params):
        return COACHES if "/coach/" in url else offers
    return get_all_pages


def fetch(monkeypatch, offers, **studio):
    monkeypatch.setattr(bsport, "_get_all_pages", fake_api(offers))
    studio = {"name": "Kind Yoga", "company_id": 987, "establishment_id": 3494,
              "booking_url": "https://b", **studio}
    return bsport.fetch_classes(studio, date(2026, 12, 1), date(2026, 12, 7))


def test_normal_class(monkeypatch):
    [c] = fetch(monkeypatch, [offer()])
    assert c["teacher"] == "Cécé Schwag"
    assert c["class_name"] == "Inversions"
    assert c["start"].hour == 18


def test_substitute_teacher_replaces_regular_one(monkeypatch):
    [c] = fetch(monkeypatch, [offer(coach_override=2)])
    assert c["teacher"] == "Stéphanie Guillemette"


def test_unknown_substitute(monkeypatch):
    [c] = fetch(monkeypatch, [offer(coach_override=999)])
    assert c["teacher"] == "Substitute"  # never show the regular teacher by mistake


def test_last_name_dot_is_hidden(monkeypatch):
    [c] = fetch(monkeypatch, [offer(coach=3)])
    assert c["teacher"] == "Axel"


def test_unavailable_classes_are_skipped(monkeypatch):
    classes = fetch(monkeypatch, [offer(id=1, available=False), offer(id=2, full=True)])
    assert len(classes) == 1  # the withdrawn one is gone...
    assert classes[0]["is_full"] is True  # ...but a full class stays


def test_establishment_filter_and_override(monkeypatch):
    offers = [
        offer(id=1, establishment=9999),                               # other location
        offer(id=2, establishment=9999, establishment_override=3494),  # moved here
        offer(id=3, establishment=3494, establishment_override=9999),  # moved away
    ]
    assert len(fetch(monkeypatch, offers)) == 1
    assert len(fetch(monkeypatch, offers, establishment_id=[3494, 9999])) == 3
    assert len(fetch(monkeypatch, offers, establishment_id=None)) == 3


def test_name_override(monkeypatch):
    [c] = fetch(monkeypatch, [offer(name_override="Inversions spécial Noël")])
    assert c["class_name"] == "Inversions spécial Noël"


def test_substitute_flag(monkeypatch):
    regular, replaced = fetch(monkeypatch, [offer(id=1), offer(id=2, coach_override=2)])
    assert regular["is_substitute"] is False
    assert replaced["is_substitute"] is True
