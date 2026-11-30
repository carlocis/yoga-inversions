"""Decide whether a class is an inversion class, based on keywords.yaml."""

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
    """Read keywords.yaml and return a function is_inversion(class_dict) -> bool."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    name_re = _compile(config["class_name"])
    desc_re = _compile(config["description"])

    def is_inversion(cls: dict) -> bool:
        return bool(
            name_re.search(normalize(cls.get("class_name", "")))
            or desc_re.search(normalize(cls.get("description", "")))
        )

    return is_inversion
