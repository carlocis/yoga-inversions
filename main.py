"""List this week's inversion classes at your favourite studios.

Run:  python main.py                  Monday-Sunday of the current week
      python main.py --week next      Monday-Sunday of the coming week
                                      (used by the Sunday-evening online run)
Prints a summary and writes output/index.html.
"""

import argparse
import logging
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from itertools import groupby
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app import bsport, colors, eversports, mindbody
from app.filters import load_matcher

# platform name in studios.yaml -> the module that knows how to fetch it
SCRAPERS = {"bsport": bsport, "mindbody": mindbody, "eversports": eversports}

ROOT = Path(__file__).parent
OUTPUT = ROOT / "output" / "index.html"

PARIS = ZoneInfo("Europe/Paris")  # always Paris time, even on GitHub's (UTC) computers

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("main")


def day_label(d: date) -> str:
    return d.strftime("%A %d %B")  # e.g. "Monday 30 November"


def apply_studio_settings(studio: dict, classes: list[dict]) -> None:
    """Settings from studios.yaml that override what the platform says.

    not_on_partner_apps: true -> none of the studio's classes are on Wellpass,
    ClassPass... (for studios whose platform gives no partner-app information).
    """
    if studio.get("not_on_partner_apps"):
        for c in classes:
            c["not_on"] = [bsport.GENERIC_PARTNERS]
            c["partner_caps"] = []


def date_range(week: str = "this") -> tuple[date, date]:
    """The 7 days to show (see RULES.md, "Which dates").

    week="this" -> Monday-Sunday of the current week (days already past are empty for
                   Mindbody studios: their widgets don't show past days)
    week="next" -> Monday-Sunday of the coming week; on a Monday (late Sunday run,
                   or summer time) -> that same week
    """
    today = datetime.now(PARIS).date()
    if week == "next":
        start = today + timedelta(days=(7 - today.weekday()) % 7)
    else:
        start = today - timedelta(days=today.weekday())
    return start, start + timedelta(days=6)


def main() -> None:
    parser = argparse.ArgumentParser(description="List the week's inversion classes.")
    parser.add_argument("--week", choices=["this", "next"], default="this",
                        help="Monday-Sunday of this week (default) or next week")
    args = parser.parse_args()

    studios = yaml.safe_load((ROOT / "config" / "studios.yaml").read_text(encoding="utf-8"))["studios"]
    start, end = date_range(args.week)

    # 1. Fetch every studio; one failure must not stop the others.
    all_classes, problems = [], []
    for studio in studios:
        name = studio["name"]
        scraper = SCRAPERS.get(studio.get("platform"))
        if scraper is None:
            log.warning("%s: platform %r not supported, skipping", name, studio.get("platform"))
            problems.append({"studio": name, "reason": "unsupported platform"})
            continue
        try:
            classes = scraper.fetch_classes(studio, start, end)
        except Exception as e:  # network error, bad JSON, missing field...
            log.warning("%s: failed to fetch classes (%s)", name, e)
            problems.append({"studio": name, "reason": f"error: {e}"})
            continue
        if not classes:
            log.warning("%s: returned 0 classes", name)
            problems.append({"studio": name, "reason": "returned 0 classes"})
            continue
        log.info("%s: %d classes fetched", name, len(classes))
        apply_studio_settings(studio, classes)
        all_classes.extend(classes)

    # 2. Keep inversion (and backbend) classes, sorted by start time.
    match = load_matcher()
    for c in all_classes:
        c["category"] = match(c)  # "inversion", "backbends", "flexibility" or None
    matches = sorted((c for c in all_classes if c["category"]), key=lambda c: c["start"])

    # 3. Group by day: [("Monday 30 November", [class, ...]), ...]
    days = [
        (day_label(d), list(group))
        for d, group in groupby(matches, key=lambda c: c["start"].date())
    ]

    # 4. Print the summary.
    print(f"\nInversion classes {start:%d %b} – {end:%d %b}: {len(matches)} found\n")
    for label, classes in days:
        print(label)
        for c in classes:
            full = "  [FULL]" if c["is_full"] else ""
            for app in c.get("not_on") or []:
                full += f"  [not on {app}]"
            if c.get("spots_left") is not None:
                full += f"  {c['spots_left']} left"
            for label, n in c.get("partner_caps") or []:
                full += f" ({label} max {n})"
            sub = "substitute: " if c.get("is_substitute") else ""
            teacher = f" ({sub}{c['teacher']})" if c["teacher"] else ""
            print(f"  {c['start']:%H:%M}  {c['class_name']} — {c['studio']}{teacher}{full}")
        print()
    if not matches:
        print("No inversion classes found this week.\n")
    for p in problems:
        print(f"⚠️  Check {p['studio']}: {p['reason']}")

    # 5. Write the HTML page.
    env = Environment(
        loader=FileSystemLoader(ROOT / "app"),
        autoescape=select_autoescape(["html", "j2"]),
    )
    # Studios and teachers each get colors that differ within their own group.
    hues = colors.assign({
        "studios": [s["name"] for s in studios],
        "teachers": sorted({c["teacher"] for c in matches if c["teacher"]}),
    })
    # In the template: {{ name | studio_hue }} and {{ name | teacher_hue }}
    env.filters["studio_hue"] = lambda name: hues["studios"].get(name, 0)
    env.filters["teacher_hue"] = lambda name: hues["teachers"].get(name, 0)
    html = env.get_template("page.html.j2").render(
        title=f"Inversion classes — week of {start:%d %B %Y}",
        start_label=f"{start:%a %d %b}",
        end_label=f"{end:%a %d %b}",
        total=len(matches),
        generated=datetime.now(PARIS).strftime("%d %b %Y %H:%M"),
        days=days,
        problems=problems,
    )
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"\nWrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
