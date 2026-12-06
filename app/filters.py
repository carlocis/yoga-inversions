"""Decide whether a class is an inversion (or backbend) class, based on keywords.yaml."""

import re
import unicodedata
from pathlib import Path

import yaml

KEYWORDS_FILE = Path(__file__).parent.parent / "config" / "keywords.yaml"


def normalize(text: str) -> str:
    """Lowercase and strip accents: 'Équilibres' -> 'equilibres'."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return no_accents.lower()


def _compile(keywords: list[str]) -> re.Pattern:
    """One regex matching any keyword as a whole word/phrase.

    (?<!\\w) and (?!\\w) mean "no letter/digit right before/after", so "atr"
    won't match inside "theatre". Spaces in a phrase match spaces or hyphens,
    so "week end" also matches "week-end".
    """
    parts = [r"[\s-]+".join(map(re.escape, normalize(k).split())) for k in keywords]
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)")


def load_matcher(path: Path = KEYWORDS_FILE):
    """Read keywords.yaml and return a function match(class_dict).

    match() returns "inversion", "backbends", "flexibility" or None, so it can be
    used as a yes/no test too (None means no match). If several groups match,
    the first wins: inversion > backbends > flexibility.
    """
    config = yaml.safe_load(path.read_text(encoding="utf-8"))

    def regex(key):
        return _compile(config.get(key) or ["(none)"])

    name_re, desc_re = regex("class_name"), regex("description")
    backbend_re = regex("backbends_class_name")
    backbend_workshop_re = regex("backbends_workshop_class_name")
    flex_re = regex("flexibility_class_name")
    flex_workshop_re, workshop_re = regex("flexibility_workshop_class_name"), regex("workshop_words")

    def match(cls: dict) -> str | None:
        name = normalize(cls.get("class_name", ""))
        if name_re.search(name) or desc_re.search(normalize(cls.get("description", ""))):
            return "inversion"
        if backbend_re.search(name) or (backbend_workshop_re.search(name) and workshop_re.search(name)):
            return "backbends"
        if flex_re.search(name) or (flex_workshop_re.search(name) and workshop_re.search(name)):
            return "flexibility"
        return None

    return match
