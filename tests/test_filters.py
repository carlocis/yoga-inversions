import pytest

from filters import load_matcher, normalize

is_inversion = load_matcher()


def cls(name, description=""):
    return {"class_name": name, "description": description}


def test_normalize_strips_accents_and_capitals():
    assert normalize("ÉQUILIBRES Débutants") == "equilibres debutants"


@pytest.mark.parametrize(
    "name",
    [
        "FLOW & INVERSIONS",                # capitals
        "INVERSIONS : Pincha Mayurasana",
        "Inversions",
        "Inversions Débutants",
        "Handstand",
        "handstand workshop",
        "Forearm Stand basics",
        "Atelier Poirier",
        "Équilibres sur les mains",         # accent
        "Equilibres sur les mains",         # no accent
        "EQUILIBRES SUR LES MAINS",         # capitals, no accent
        "ATR débutants",                    # ATR as a word
        "Yoga ATR",
        "Arm balance & inversion",
    ],
)
def test_class_names_that_match(name):
    assert is_inversion(cls(name))


@pytest.mark.parametrize(
    "name",
    [
        "Vinyasa II",
        "Yin",
        "Théâtre & yoga",      # contains "atr" inside a word -> must NOT match
        "Matrix flow",         # "atr" inside a word
        "Équilibre & ancrage",  # "équilibre" alone means balance
    ],
)
def test_class_names_that_do_not_match(name):
    assert not is_inversion(cls(name))


def test_known_false_positive_on_equilibre():
    """Kind Yoga's 'Vinyasa & Yin' description says 'on équilibre'."""
    c = cls("Vinyasa & Yin", "Un cours où on équilibre le dynamisme et la douceur.")
    assert not is_inversion(c)


def test_description_specific_terms_match():
    assert is_inversion(cls("Vinyasa III", "On termine par du travail de Pincha."))
    assert is_inversion(cls("Vinyasa III", "Travail des équilibres sur les mains."))


def test_description_ignores_generic_terms():
    # "inversion" and "ATR" are name-only keywords
    assert not is_inversion(cls("Vinyasa", "Quelques inversions douces"))
    assert not is_inversion(cls("Vinyasa", "Préparation ATR"))


# --- Backbends: class NAME only -------------------------------------------
@pytest.mark.parametrize(
    "name",
    [
        "ATELIER : Backbends - Strength, Space & Freedom",
        "Backbend workshop",
        "Atelier back bends",
        "Atelier Extensions arrière",
        "ATELIER EXTENSIONS ARRIERE",
    ],
)
def test_backbend_names(name):
    assert is_inversion(cls(name)) == "backbends"


def test_backbends_in_description_are_ignored():
    """Rasa's Vinyasa class mentions backbends in its description: not a backbend class."""
    c = cls("VINYASA LUNCHTIME SPIRITUAL WARRIOR (fr/eng)", "Flow with twists and backbends.")
    assert is_inversion(c) is None


def test_inversion_wins_over_backbends():
    assert is_inversion(cls("Inversions & Backbends")) == "inversion"


def test_plain_inversion_category():
    assert is_inversion(cls("Handstand")) == "inversion"
