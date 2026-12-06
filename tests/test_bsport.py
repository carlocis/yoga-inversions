"""Tests for the bsport scraper, with fake API responses (no network)."""

from datetime import date

import pytest

from app import bsport


@pytest.fixture(autouse=True)
def isolated():
    """Each test starts with no remembered downloads."""
    bsport._fetch_offers.cache_clear()
    bsport.fetch_teachers.cache_clear()
    yield
    bsport._fetch_offers.cache_clear()
    bsport.fetch_teachers.cache_clear()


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


def fake_api(offers, calls=None):
    def get_all_pages(url, params):
        if calls is not None:
            calls.append("coach" if "/coach/" in url else "offer")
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


def app(partner="wellpass", status="LIVE", spot_limit=None):
    return {"partnership_identifier": partner, "status": status,
            "allowed_on_partner": True, "spot_limit": spot_limit}


BOTH = [app("wellpass"), app("classpass")]


def test_on_both_apps(monkeypatch):
    [c] = fetch(monkeypatch, [offer(partnership_offers=BOTH)])
    assert c["not_on"] == []
    assert c["partner_caps"] == []


def test_not_on_one_app(monkeypatch):
    offers = [
        offer(id=1, partnership_offers=[app("wellpass", status="TO_BE_PUBLISHED"), app("classpass")]),
        offer(id=2, partnership_offers=[app("wellpass"), app("usc")]),  # studio not on ClassPass
    ]
    assert [c["not_on"] for c in fetch(monkeypatch, offers)] == [["Wellpass"], ["ClassPass"]]


def test_closed_to_all_partners_is_generic(monkeypatch):
    [c] = fetch(monkeypatch, [offer(partnership_offers=BOTH, available_on_partnership=False,
                                    partner_max_booking_count=5)])
    assert c["not_on"] == ["partner apps"]
    assert c["partner_caps"] == []


def test_no_app_details_says_nothing(monkeypatch):
    [c] = fetch(monkeypatch, [offer(partnership_offers=[])])
    assert c["not_on"] == []


def test_caps_named_per_app(monkeypatch):
    offers = [
        offer(id=1, partnership_offers=[app("wellpass", spot_limit=6), app("classpass")]),
        offer(id=2, partnership_offers=[app("wellpass", spot_limit=6), app("classpass", spot_limit=2)],
              partner_max_booking_count=4),
    ]
    a, b = fetch(monkeypatch, offers)
    assert a["partner_caps"] == [("Wellpass", 6)]  # only Wellpass is limited
    assert b["partner_caps"] == [("Wellpass", 4), ("ClassPass", 2)]  # combined cap 4 applies too


def test_combined_cap_alone_is_generic(monkeypatch):
    offers = [
        offer(id=1, partnership_offers=BOTH, partner_max_booking_count=10),
        # none of your apps can book it: don't show a partner cap at all
        offer(id=2, partnership_offers=[app("usc")], partner_max_booking_count=10),
    ]
    a, b = fetch(monkeypatch, offers)
    assert a["partner_caps"] == [("Partner apps", 10)]
    assert b["partner_caps"] == [] and b["not_on"] == ["Wellpass", "ClassPass"]


def test_spots_left(monkeypatch):
    offers = [
        offer(id=1, effectif=24, validated_booking_count=11),
        offer(id=2, effectif=10, validated_booking_count=12),  # overbooked: never negative
        offer(id=3, effectif=None),                            # no capacity set
    ]
    assert [c["spots_left"] for c in fetch(monkeypatch, offers)] == [13, 0, None]


# --- fewer requests -----------------------------------------------------------

def test_two_studios_of_one_company_download_once(monkeypatch):
    calls = []
    monkeypatch.setattr(bsport, "_get_all_pages", fake_api([offer()], calls))
    for name in ("Baba Chabrol", "Baba Grand Cerf"):
        bsport.fetch_classes({"name": name, "company_id": 987}, date(2026, 12, 1), date(2026, 12, 7))
    assert calls == ["offer", "coach"]
