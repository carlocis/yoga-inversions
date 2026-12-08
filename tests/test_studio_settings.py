"""Tests for settings in studios.yaml that override platform data."""

import main


def cls(**changes):
    return {"not_on": [], "partner_caps": [], **changes}


def test_not_on_partner_apps_tags_every_class():
    classes = [cls(), cls(not_on=["Wellpass"], partner_caps=[("ClassPass", 3)])]
    main.apply_studio_settings({"name": "Naya Studio", "not_on_partner_apps": True}, classes)
    assert [c["not_on"] for c in classes] == [["partner apps"], ["partner apps"]]
    assert all(c["partner_caps"] == [] for c in classes)


def test_without_the_setting_nothing_changes():
    classes = [cls(not_on=["Wellpass"])]
    main.apply_studio_settings({"name": "Kind Yoga"}, classes)
    assert classes[0]["not_on"] == ["Wellpass"]
