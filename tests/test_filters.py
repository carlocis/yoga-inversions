import pytest

from app.filters import load_matcher, normalize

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


# --- Upcoming workshops that must be picked up ------------------------------
@pytest.mark.parametrize(
    "name, category",
    [
        # Mama Yoga Sentier, January/February 2027
        ("ARM BALANCE & TRANSITION", "inversion"),
        ("HANDSTAND x SOUPLESSE", "inversion"),
        ("ATELIER DÉBUTER LES INVERSIONS ENG/FR", "inversion"),
        ("WEEKEND INTENSIF SOUPLESSE", "flexibility"),
        # Kind Yoga, 20 December ("pincha" alone doesn't match the long word)
        ("Workshop : Pinchamayurasana, l'équilibre sur les avant bras & mobilité d’épaules", "inversion"),
        ("Atelier équilibre sur les avant-bras", "inversion"),  # hyphen
        # Centre Sivananda (December/January)
        ('Atelier "Posture sur la tête"', "inversion"),
        ('Atelier "Au-delà de la posture sur la tête – explorer les variations"', "inversion"),
        ("Sirsasana pas à pas", "inversion"),
        ('Atelier "Extensions – Ouvrir le corps et le cœur"', "backbends"),
        ("Masterclass Torsions et Backbends avec Charlotte Bentz - Guest Teacher", "backbends"),
        # Naya Studio (Eversports), weekly
        ("Arm Balances (Tous niveaux)", "inversion"),
        ("Equilibres & Inversions (Tous niveaux)", "inversion"),
        ("Inversions & Flow", "inversion"),
        # Baba Yoga Club
        ("Intensif 5h Backbends LEVEL UP avec Anaïs", "backbends"),
        ("Intensif flexibilité – Hanches & Backbends", "backbends"),
    ],
)
def test_upcoming_workshops(name, category):
    assert is_inversion(cls(name)) == category


@pytest.mark.parametrize(
    "name, category",
    [
        ("Atelier Hanumanasana", "flexibility"),
        ("Atelier Hanumansana", "flexibility"),  # common spelling
        ("Grand écart facile", "flexibility"),
        ("GRAND ECART", "flexibility"),
        ("Flexibility: Splits", "flexibility"),
        ("Padmasana & hanches", "flexibility"),
        ("Atelier Lotus", "flexibility"),
        ("Urdhva Dhanurasana pas à pas", "backbends"),
        ("Dhanurasana", "backbends"),
        ("Atelier du Pont", "backbends"),
        ("La posture de l'Arc", "backbends"),
        ("Week-end souplesse", "flexibility"),  # hyphenated workshop word
    ],
)
def test_postures(name, category):
    assert is_inversion(cls(name)) == category


@pytest.mark.parametrize(
    "name",
    [
        # regular classes that only mention flexibility: no workshop word
        "Vinyasa Souplesse",
        "SOUPLESSE FLOW",
        "Souplesse des jambes - 50'",
        "Flexibility Flow",
        "Flexibility: Full Body",
        "Souplesse et lâcher-prise en duo",
        # teacher training, not a workshop
        "Formation Souplesse Yoga & Mobilité 10h certifiée YACEP",
        # "extensions" without a workshop word
        "Extensions & twists",
        "Vinyasa extension",
        # look-alike words
        "Arcane flow",
        "Ponté yoga",
    ],
)
def test_regular_flexibility_classes_excluded(name):
    assert is_inversion(cls(name)) is None


def test_sirsasana_in_description_is_ignored():
    # Every regular Sivananda class includes the headstand: name only.
    c = cls("Cours intermédiaire", "Les 12 postures de base, dont Sirsasana, la posture sur la tête.")
    assert is_inversion(c) is None


def test_postures_in_description_are_ignored():
    c = cls("Vinyasa II", "On travaille Padmasana, Dhanurasana et le grand écart.")
    assert is_inversion(c) is None
