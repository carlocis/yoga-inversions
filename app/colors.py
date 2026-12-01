"""Give each studio/teacher its own color, kept the same from week to week.

Colors are stored as hues (0-359 on the color wheel) in colors.yaml, in two
separate groups: studios and teachers. Within a group, a name seen for the
first time gets the hue farthest from the group's existing hues, then it is
saved so it never changes. A teacher may share a color with a studio; that's
fine, they look different on the page anyway. Edit colors.yaml by hand to
choose a color yourself.
"""

from pathlib import Path

import yaml

COLORS_FILE = Path(__file__).parent.parent / "config" / "colors.yaml"
GROUPS = ("studios", "teachers")
HEADER = (
    "# Color of each studio/teacher, as a hue on the color wheel (0-359):\n"
    "# 0 red, 30 orange, 60 yellow, 120 green, 180 teal, 220 blue, 280 purple, 330 pink.\n"
    "# Colors are kept different within each group. New names are added\n"
    "# automatically; edit freely.\n"
)


def _distance(a: int, b: int) -> int:
    """Distance between two hues on the wheel (359 and 1 are 2 apart)."""
    d = abs(a - b) % 360
    return min(d, 360 - d)


def pick_hue(used: list[int]) -> int:
    """The hue farthest from every hue in `used`."""
    if not used:
        return 210  # first color: a calm blue
    return max(range(360), key=lambda h: min(_distance(h, u) for u in used))


def load(path: Path = COLORS_FILE) -> dict[str, dict[str, int]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
    data = data or {}
    return {g: dict(data.get(g) or {}) for g in GROUPS}


def assign(groups: dict[str, list[str]], path: Path = COLORS_FILE) -> dict[str, dict[str, int]]:
    """Return {"studios": {name: hue}, "teachers": {name: hue}}.

    `groups` maps a group name to its names, in a fixed order (earlier names
    get the most distinct colors). New names are saved to colors.yaml.
    """
    colors = load(path)
    changed = False
    for group, names in groups.items():
        hues = colors[group]
        for name in dict.fromkeys(names):  # dict.fromkeys = remove duplicates, keep order
            if name and name not in hues:
                hues[name] = pick_hue(list(hues.values()))
                changed = True
    if changed:
        body = yaml.safe_dump(colors, allow_unicode=True, sort_keys=True)
        path.write_text(HEADER + body, encoding="utf-8")
    return colors
