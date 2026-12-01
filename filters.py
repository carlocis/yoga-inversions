"""Decide whether a class is an inversion (or backbend) class, based on keywords.yaml."""

import re
import unicodedata
from pathlib import Path

import yaml

KEYWORDS_FILE = Path(__file__).parent / "keywords.yaml"


def normalize(text: str) -> str:
    """Lowercase and strip accents: 'Équilibres' -> 'equilibres'."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    no_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return no_accents.lower()


def _compile(keywords: list[str]) -> re.Pattern:
    """One regex matching any keyword as a whole word/phrase.

    (?<!\\w) and (?!\\w) mean "no letter/digit right before/after", so "atr"
    won't match inside "theatre". Spaces in a phrase match any whitespace.
    """
    parts = [r"\s+".join(map(re.escape, normalize(k).split())) for k in keywords]
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)")


def load_matcher(path: Path = KEYWORDS_FILE):
    """Read keywords.yaml and return a function match(class_dict).

    match() returns "inversion", "backbends" or None, so it can be used as a
    yes/no test too (None means no match). A class matching both counts as
    "inversion".
    """
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    name_re = _compile(config["class_name"])
    desc_re = _compile(config["description"])
    backbend_re = _compile(config.get("backbends_class_name") or ["(none)"])

    def match(cls: dict) -> str | None:
        name = normalize(cls.get("class_name", ""))
        if name_re.search(name) or desc_re.search(normalize(cls.get("description", ""))):
            return "inversion"
        if backbend_re.search(name):
            return "backbends"
        return None

    return match
