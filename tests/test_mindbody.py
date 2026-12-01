"""Tests for the Mindbody widget parser, using a small fake page (no network)."""

import json
from datetime import date

from scraper import mindbody

# A text row ("T" + byte length in hex) is followed directly by the next row,
# with no newline: that's the case that broke the first version of the parser.
DESC = "<div>Travail du&nbsp;handstand, équilibre</div>"
ROWS = (
    '2d:{"id":"loc_1","name":"Sputnik Yoga Space"}\n'
    f"31:T{len(DESC.encode()):x},{DESC}"
    '39:{"id":"sspec_1","displayLabel":"Isabel Huenul"}\n'
    '5:[{"id":"cinst_A","name":"Handstand & Breath","description":"$31",'
    '"startDateTime":"2026-12-03T18:00:00.0000000Z","duration":60,"staff":["$39"],'
    '"location":"$2d","capacity":10,"numberRegistered":10,"availableOnlineBookings":0,'
    '"cancelled":false},'
    '{"id":"cinst_B","name":"Yin","description":"","startDateTime":"2026-12-20T09:00:00Z",'
    '"duration":60,"staff":[],"location":"$2d","cancelled":false},'
    '{"id":"cinst_C","name":"Cancelled flow","description":"",'
    '"startDateTime":"2026-12-03T09:00:00Z","duration":60,"staff":[],"cancelled":true}]\n'
)
PAGE = f"<script>self.__next_f.push([1,{json.dumps(ROWS)}])</script>"


class FakeResponse:
    text = PAGE

    def raise_for_status(self):
        pass


def test_parse_rows_handles_text_rows_without_newline():
    rows = mindbody._parse_rows(ROWS)
    assert rows["31"] == DESC
    assert json.loads(rows["39"])["displayLabel"] == "Isabel Huenul"


def test_fetch_classes(monkeypatch):
    monkeypatch.setattr(mindbody.requests, "get", lambda *a, **k: FakeResponse())
    studio = {"name": "Sputnik", "widget_id": "x", "booking_url": "https://b"}
    classes = mindbody.fetch_classes(studio, date(2026, 12, 1), date(2026, 12, 7))

    # B is outside the date range, C is cancelled
    assert [c["class_name"] for c in classes] == ["Handstand & Breath"]
    c = classes[0]
    assert c["teacher"] == "Isabel Huenul"
    assert c["description"] == "Travail du handstand, équilibre"
    assert c["start"].hour == 19  # 18:00 UTC = 19:00 in Paris in winter
    assert c["is_full"] is True
    assert c["booking_url"] == "https://b"
    assert c["spots_left"] == 0  # capacity 10, 10 registered
    assert c["not_on"] == [] and c["partner_caps"] == []  # Mindbody: unknown


def test_location_filter(monkeypatch):
    monkeypatch.setattr(mindbody.requests, "get", lambda *a, **k: FakeResponse())
    studio = {"name": "S", "widget_id": "x", "location": "Another studio"}
    assert mindbody.fetch_classes(studio, date(2026, 12, 1), date(2026, 12, 7)) == []


# --- Older "healcode" widget: the schedule comes as HTML inside JSON ---------
def _session(time_start, time_end, name, staff, button="S&#39;inscrire"):
    return f"""
<div class="bw-session" id="1">
  <time class="hc_starttime" datetime="{time_start}"> 8:00</time>
  <time class="hc_endtime" datetime="{time_end}"> 9:00</time>
  <div class="bw-session__name">
    <span class="bw-session__type" style="display: none;">Cours Collectif - </span>{name}
  </div>
  <div class="bw-session__staff" style="">
    {staff}
  </div>
  <button class="bw-widget__signup-now">{button}</button>
  <div class="bw-session__canceled">Annulé</div>
</div>"""


HEALCODE_HTML = (
    _session("2026-12-03T18:00", "2026-12-03T19:15", "HANDSTAND Tous Niveaux", "Pema AGLOSSI")
    + _session("2026-12-04T08:00", "2026-12-04T09:00", "VINYASA", "Ana", button="Join Waitlist")
    + _session("2026-12-20T08:00", "2026-12-20T09:00", "Too late", "Ana")
)


class FakeJsonResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"class_sessions": HEALCODE_HTML}


def test_fetch_healcode(monkeypatch):
    monkeypatch.setattr(mindbody.requests, "get", lambda *a, **k: FakeJsonResponse())
    studio = {"name": "Bandha", "widget_kind": "healcode", "widget_id": "x"}
    classes = mindbody.fetch_classes(studio, date(2026, 12, 1), date(2026, 12, 7))

    # The hidden "Annulé" label must not drop classes; the 20th is out of range.
    assert [c["class_name"] for c in classes] == ["HANDSTAND Tous Niveaux", "VINYASA"]
    hs, vin = classes
    assert hs["teacher"] == "Pema AGLOSSI"
    assert hs["duration_min"] == 75
    assert (hs["start"].hour, hs["start"].tzname()) == (18, "CET")
    assert hs["is_full"] is False
    assert vin["is_full"] is True  # "Join Waitlist" means full
    assert hs["spots_left"] is None  # not shown by this widget
